"""Trace integrity, incremental sync failures and upgrade compatibility."""
import copy
import json
import os
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tests.test_reports import Changes
from whatshipped import brief, store
from whatshipped.model import DeepSeek, EXTRACT, facts_for, indexed_input, migrate_line_ids
from whatshipped.source import GitHub, assemble, digest
from whatshipped.trace import trace_pr


class TraceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = store.database(tmp.name)
        self.addCleanup(self.db.close)
        self.cfg = store.settings()
        self.source = Changes(self.cfg)
        self.model = DeepSeek()
        self.model.key = ""
        self.period = "weekly-2026-12-07"
        self.pr = assemble(self.cfg, self.source.get("/pulls/2"), self.source.get("/pulls/2/files"), [])

    def ingest(self):
        with patch("whatshipped.source.cutoff", return_value="2026-12-01T00:00:00Z"):
            return store.ingest(self.db, self.source)

    def prior(self, ref=2):
        prior = copy.deepcopy(self.pr)
        comment = {**prior["clips"][0], "text":"# Only intent", "id":"old-comment", "line":1}
        prior["clips"].insert(0,comment)
        _, before = indexed_input(prior)
        key = digest([self.model.name, EXTRACT, before])
        payload = {"facts":[{"effect":"Records a decision.", "refs":[{"id":ref}]}]}
        self.db.execute("INSERT INTO inference VALUES(?,?)", (key,json.dumps(payload)))
        return prior

    def test_reindex_maps_line_identity_without_changing_saved_response(self):
        prior = self.prior()
        migrate_line_ids(self.db, prior, self.pr)
        with patch.object(self.model,"request") as request:
            facts = facts_for(self.model,self.db,self.pr)
            request.assert_not_called()
        ref = facts[0]["refs"][0]
        self.assertEqual(ref["text"],"save_decision(vote)")
        self.assertEqual(ref["line"],2)
        self.assertEqual(self.model.trace["pr:2"]["mode"],"revalidated")
        old = json.loads(self.db.execute("SELECT response FROM inference").fetchone()[0])
        self.assertEqual(old["facts"][0]["refs"][0]["id"],2)

    def test_changed_input_never_reuses_alias(self):
        prior = self.prior()
        for key, value in [("sha","a"*40),("title","other"),("tickets",[{"number":5}])]:
            migrate_line_ids(self.db, prior, {**self.pr,key:value})
        for key, value in [("text","delete(vote)"),("side","L"),("path","other.py"),("line",89)]:
            pr = copy.deepcopy(self.pr)
            pr["clips"][0][key] = value
            migrate_line_ids(self.db, prior, pr)
        self.assertFalse(self.db.execute("SELECT * FROM metadata").fetchall())

    def test_comment_citation_cannot_be_reassigned(self):
        migrate_line_ids(self.db, self.prior(ref=1), self.pr)
        with self.assertRaises((KeyError,ValueError)):
            facts_for(self.model,self.db,self.pr)

    def test_rate_limit_preserves_checkpoint_and_issue_context(self):
        self.ingest()
        before = self.db.execute("SELECT * FROM contributions").fetchall()
        cursor = store.get(self.db,"checkpoint:"+self.cfg["project"]+":main")
        original = self.source.get

        def fail(route,**kw):
            if route == "/issues/1":
                raise RuntimeError("GitHub HTTP 403 on /issues/1")
            value = original(route,**kw)
            if route == "/pulls/2":
                value.update(body="Closes #1",updated_at="2026-12-12T01:11:00Z")
            return value
        with patch.object(self.source,"get",side_effect=fail), self.assertRaises(RuntimeError):
            self.ingest()
        self.assertEqual(before,self.db.execute("SELECT * FROM contributions").fetchall())
        self.assertEqual(cursor,store.get(self.db,"checkpoint:"+self.cfg["project"]+":main"))

    def test_cli_transport_is_read_only_and_excludes_the_model_key(self):
        with patch.dict(os.environ, WHATSHIPPED_USE_GH="1", WHATSHIPPED_GITHUB_TOKEN="",
                        DEEPSEEK_API_KEY="unit-test-placeholder"), patch(
                "whatshipped.source.subprocess.run",
                return_value=subprocess.CompletedProcess([],0,stdout=b'{"number":2}')) as run:
            gh = GitHub(self.cfg)
            self.assertEqual(gh.get("/pulls/2")["number"],2)
            self.assertEqual(run.call_args.args[0], ["gh","api","--hostname","github.com",
                             "--method","GET","/repos/"+self.cfg["project"]+"/pulls/2"])
            self.assertNotIn("DEEPSEEK_API_KEY",run.call_args.kwargs["env"])
            self.assertNotIn("unit-test-placeholder",str(run.call_args.args))

    def test_new_merge_without_key_keeps_existing_group_and_reviews(self):
        def respond(prompt,payload):
            self.model.calls += 1
            self.model.receipt = {"status":200,"tokens":42,"model":"test-model"}
            if "lines" in payload:
                return {"facts":[{"effect":"Records a decision.","refs":[{"id":1}]}]}
            return {"capabilities":[{"title":"Persist decisions","outcome":"Stores votes.",
                    "facts":[f["id"] for f in payload["facts"]],"milestone":"M2","reason":"Reuses votes."}]}

        self.ingest()
        with patch.object(self.model,"request",side_effect=respond):
            brief.periods(self.db,self.cfg,self.model)
        t = trace_pr(self.db,self.period,2)
        self.assertEqual(t["analysis"]["mode"],"generated")
        self.assertEqual(t["analysis"]["tokens"],42)
        self.assertEqual(t["grouping"]["profile"],"gitreflect")
        self.assertEqual(trace_pr(self.db,"daily-2026-12-11",2)["grouping"]["profile"],"gitday")
        self.assertEqual((t["cited"],t["matched"]),(1,1))
        store.record_vote(self.db,self.period,t["capabilities"][0],"reject","reader")
        self.source.numbers = (2,4)
        self.assertEqual(self.ingest(),1)
        brief.periods(self.db,self.cfg,self.model)
        result = brief.view(self.db,self.period)
        self.assertEqual(result["pending"],[4])
        self.assertEqual(len(result["cards"]),1)
        self.assertEqual(result["cards"][0]["section"],"other")
        self.assertEqual(trace_pr(self.db,self.period,4)["analysis"]["mode"],"pending")
        self.assertEqual(trace_pr(self.db,self.period,2)["analysis"]["mode"],"cached")
        with self.assertRaises(LookupError):
            trace_pr(self.db,self.period,42)
        self.pr["clips"][0]["text"] = "changed after generation"
        self.db.execute("UPDATE contributions SET payload=? WHERE n=2", (json.dumps(self.pr),))
        self.assertEqual(trace_pr(self.db,self.period,2)["matched"],0)
