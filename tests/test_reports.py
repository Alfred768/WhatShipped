"""Incremental ingestion, period grouping, evidence and human decisions."""
import json
import tempfile
import unittest
from unittest.mock import patch

from whatshipped import brief, store
from whatshipped.source import GitHub, assemble
from whatshipped.model import DeepSeek
from whatshipped.grounding import qualify


class Changes(GitHub):
    numbers = (2,)

    def get(self, route, **params):
        if route == "/pulls":
            return [self.get(f"/pulls/{i}") for i in self.numbers]
        if route.endswith("/files"):
            return [{"filename":"data.py","patch":"@@ -0,0 +1,2 @@\n+# Only intent\n+save_decision(vote)"}]
        n = int(route.split("/")[-1])
        return dict(number=n,title="Reviewer actions",body="",user={"login":"sample"},
                    merge_commit_sha=str(n)*40,base={"ref":"main"},
                    merged_at="2026-12-12T01:08:00Z" if n!=5 else None,
                    updated_at="2026-12-12T01:10:00Z")


class TestReports(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.db = store.database(home.name)
        self.addCleanup(self.db.close)
        self.cfg = store.settings()
        self.source = Changes(self.cfg)
        self.model = DeepSeek()
        self.key = "weekly-2026-12-07"

    def sync(self):
        with patch("whatshipped.source.cutoff",return_value="2026-12-01T00:00:00Z"):
            return store.ingest(self.db, self.source)

    def test_incremental_and_cross_period_feedback(self):
        def respond(prompt, payload):
            if "lines" in payload:
                self.assertEqual([v["text"] for v in payload["lines"]], ["save_decision(vote)"])
                return {"facts":[{"effect":"Records a vote.","refs":[{"id":1}]}]}
            return {"capabilities":[{"title":"Retain votes","outcome":"The review recurs on refresh.",
                    "facts":[f["id"] for f in payload["facts"]],"milestone":"M2","reason":"Stores a decision."}]}
        with patch.object(self.model,"request",side_effect=respond) as calls:
            self.assertEqual(self.sync(),1)
            brief.periods(self.db,self.cfg,self.model)
            self.source.numbers = (5,4,2)
            self.assertEqual(self.sync(),1)
            brief.periods(self.db,self.cfg,self.model)
            report = brief.view(self.db,self.key)
            self.assertEqual(report["cards"][0]["prs"],[2,4])
            self.assertEqual(calls.call_count,6)
            groups = [args[0] for args, _ in calls.call_args_list if "facts" in args[1]]
            self.assertEqual(sum("gitreflect" in text and "≤4 hours" in text for text in groups),2)
            self.assertEqual(sum("gitday" in text and "One line per item" in text for text in groups),2)
            self.assertIn("Dec 7–13, 2026", brief.title(report))
            self.assertIn("2026-12-11 · 2 merged", brief.markdown(report))
            self.assertNotIn("2026-12-07 · 2 merged", brief.markdown(report))
            key = report["cards"][0]["key"]
            self.assertEqual(report["cards"][0]["section"],"review")
            store.record_vote(self.db,self.key,key,"reject","reader")
            self.assertEqual(self.sync(),0)
            brief.periods(self.db,self.cfg,self.model)
            self.assertEqual(calls.call_count,6)
            day = brief.view(self.db,"daily-2026-12-11")
            self.assertEqual(day["cards"][0]["section"],"other")
            self.assertEqual(len(day["changes"]),2)
            self.assertIn("Other contributions",brief.markdown(day))
            store.record_vote(self.db,self.key,key,"confirm","reader")
            self.assertEqual(brief.view(self.db,self.key)["cards"][0]["section"],"M2")
            store.record_vote(self.db,self.key,key,"undo","reader")
            self.assertEqual(brief.view(self.db,self.key)["cards"][0]["section"],"review")
            self.assertEqual(self.db.execute("SELECT count(*) FROM versions").fetchone()[0],4)

    def test_partial_fetch_does_not_advance_cursor(self):
        def interrupted(*args):
            yield assemble(self.cfg,self.source.get("/pulls/2"),self.source.get("/pulls/2/files"),[])
            raise RuntimeError("interrupted")
        with patch.object(self.source,"changes",side_effect=interrupted):
            with self.assertRaises(RuntimeError):
                self.sync()
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM metadata").fetchone()[0],0)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM contributions").fetchone()[0],0)

    def test_legacy_comment_is_not_behavior(self):
        data={"cards":[{"key":"old","proposal":"M1","outcome":"Always safe","facts":[
              {"pr":2,"refs":[{"text":'"""Never execute this"""'}]}]}],"pending":[],"alerts":[]}
        result=qualify(data)
        self.assertNotIn("Always safe",json.dumps(result))
        self.assertEqual(result["pending"],[2])
        self.assertFalse(result["cards"][0]["proposal"])
        self.assertEqual(qualify(result)["alerts"],result["alerts"])
