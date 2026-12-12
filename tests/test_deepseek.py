"""Model contract tests. Responses here are test doubles, never production data."""
import io
import json
import os
import socket
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from whatshipped import check, store
from whatshipped.model import DeepSeek, facts_for
from whatshipped.source import assemble

PR = dict(number=12, merge_commit_sha="f"*40, merged_at="2026-12-11T23:12:00Z",
          title="Persist reviewer decisions", base={"ref":"main"},user={"login":"sample"})
FILES = [{"filename":"review.py","patch":"@@ -8 +8 @@\n-return None\n+save_decision(vote)"}]


class ModelContract(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.db = store.database(self.home)
        self.addCleanup(self.db.close)
        env = patch.dict(os.environ, WS_HOME=str(self.home), DEEPSEEK_API_KEY="unit-test-placeholder",
                         MODEL_ID="deepseek-flash")
        env.start()
        self.addCleanup(env.stop)
        self.pr = assemble(store.settings(), PR, FILES, [])
        self.model = DeepSeek(attempts=1)

    def reply(self, req, timeout):
        self.assertEqual(req.full_url,"https://api.deepseek.com/chat/completions")
        self.assertEqual(req.get_method(),"POST")
        self.assertEqual(req.get_header("Authorization"),"Bearer unit-test-placeholder")
        self.assertNotIn(b"unit-test-placeholder",req.data)
        body = json.loads(req.data)
        self.assertEqual(body["model"],"deepseek-flash")
        if "response_format" in body:
            self.assertEqual(body["response_format"],{"type":"json_object"})
            self.assertEqual(body["thinking"],{"type":"disabled"})
        else:
            self.assertEqual(set(body), {"model", "messages"})
        data = json.loads(body["messages"][1]["content"])
        if "lines" in data:
            line = data["lines"][-1]
            result = {"facts":[{"effect":"Reviewer decisions are stored.",
                                "refs":[{"id":line["id"],"quote":"save_decision"}]}]}
        else:
            result = {"check":"ok"}
        resp = io.BytesIO(json.dumps({"id":"fixture","model":"deepseek-flash",
              "choices":[{"message":{"content":json.dumps(result)}}],"usage":{"total_tokens":42}}).encode())
        resp.status = 200
        return resp

    def test_live_request_shape_and_cache(self):
        with patch("whatshipped.model.urlopen",side_effect=self.reply) as mock:
            facts = facts_for(self.model,self.db,self.pr)
            self.assertEqual(facts,facts_for(self.model,self.db,self.pr))
            self.assertEqual(mock.call_count,1)
            self.assertEqual(self.model.tokens,42)
            self.assertEqual(facts[0]["refs"][0]["line"],8)
            self.assertTrue(facts[0]["refs"][0]["url"].endswith("R8"))

    def test_network_and_auth_are_distinct(self):
        for exc, label in [(URLError(socket.gaierror()),"gaierror"),
                           (HTTPError("url",401,"unauthorized",{},None),"HTTP 401"),
                           (HTTPError("url",402,"payment",{},None),"HTTP 402")]:
            with patch("whatshipped.model.urlopen",side_effect=exc):
                with self.assertRaisesRegex(RuntimeError,label):
                    facts_for(DeepSeek(attempts=1),self.db,self.pr)
        self.assertFalse(self.db.execute("SELECT * FROM inference").fetchall())

    def test_cli_receipt_excludes_credentials(self):
        with patch("whatshipped.model.urlopen",side_effect=self.reply), \
                patch("whatshipped.check.GitHub.get",return_value=PR), \
                patch("whatshipped.check.GitHub.pages",return_value=FILES), \
                redirect_stdout(io.StringIO()) as stdout:
            self.assertEqual(check.run(),0)
        raw = (self.home/"deepseek-check.json").read_text()
        self.assertNotIn("unit-test-placeholder",raw+stdout.getvalue())
        self.assertEqual(json.loads(raw)["pr"]["facts"],1)
        self.assertEqual(json.loads(raw)["calls"],2)
        self.assertEqual(json.loads(raw)["ping"]["mode"],"minimal")
        self.assertEqual(json.loads(raw)["last_response"]["mode"],"structured")
        capture = (self.home/"pr12-replay.json").read_text()
        self.assertNotIn("unit-test-placeholder",capture)
        with patch("whatshipped.model.urlopen",side_effect=AssertionError("network forbidden")), \
                patch("whatshipped.check.GitHub.get",side_effect=AssertionError("network forbidden")), \
                redirect_stdout(io.StringIO()):
            self.assertEqual(check.replay(),0)

    @staticmethod
    def response(obj):
        reply = io.BytesIO(json.dumps(obj).encode())
        reply.status = 200
        return reply

    def bad_request(self, message):
        return HTTPError("url",400,"bad request",{},
                         self.response({"error":{"message":message,"type":"invalid_request_error",
                                                 "code":"invalid_request"}}))

    def test_rejected_model_reports_sanitized_detail(self):
        with patch("whatshipped.model.urlopen", side_effect=[
                self.bad_request("Model Not Exist. Bearer unit-test-placeholder"),
                self.response({"data":[{"id":"deepseek-v4-pro"}]})]) as mock, \
                redirect_stdout(io.StringIO()) as out:
            self.assertEqual(check.run(), 1)
        raw = (self.home/"deepseek-check.json").read_text()
        self.assertNotIn("unit-test-placeholder", raw+out.getvalue())
        self.assertIn("Model Not Exist", raw)
        self.assertEqual(json.loads(raw)["available_models"], ["deepseek-v4-pro"])
        self.assertEqual(json.loads(raw)["error"], "DeepSeek HTTP 400")
        self.assertEqual(mock.call_count, 2)
        self.assertEqual(mock.call_args_list[1].args[0].full_url,"https://api.deepseek.com/models")

    def test_only_advertised_flash_alias_used_on_rejection(self):
        with patch("whatshipped.model.urlopen", side_effect=[
                self.bad_request("Model Not Exist"),
                self.response({"data":[{"id":"deepseek-v4-flash"}]}),
                self.response({"choices":[{"message":{"content":'{"check":"ok"}'}}]})]) as mock:
            result = self.model.request("Test",{},minimal=True)
        self.assertEqual(result,{"check":"ok"})
        self.assertEqual(json.loads(mock.call_args_list[2].args[0].data)["model"],"deepseek-v4-flash")
        self.assertEqual(self.model.receipt["sent_model"],"deepseek-v4-flash")

    def test_bad_optional_parameter_retries_minimal_then_validates(self):
        def handle(req,timeout):
            if req.full_url.endswith("/models"):
                return self.response({"data":[{"id":"deepseek-flash"}]})
            if "thinking" in json.loads(req.data):
                raise self.bad_request("Unsupported parameter thinking")
            return self.reply(req, timeout)
        with patch("whatshipped.model.urlopen",side_effect=handle):
            facts = facts_for(self.model,self.db,self.pr)
        self.assertEqual(self.model.calls,2)
        self.assertEqual(self.model.receipt["mode"],"minimal")
        self.assertEqual(facts[0]["refs"][0]["quote"],"save_decision")

    def test_no_invented_quote_or_unknown_id(self):
        for key,q in [(2,"not in patch"),("not-a-line","save_decision"),(True,"return None")]:
            result = {"facts":[{"effect":"Records a vote","refs":[{"id":key,"quote":q}]}]}
            with patch.object(self.model,"request",return_value=result):
                with self.assertRaises((ValueError,KeyError)):
                    facts_for(self.model,self.db,self.pr)
        self.assertFalse(self.db.execute("SELECT * FROM inference").fetchall())

    def test_citation_repair_uses_only_real_changed_lines(self):
        invalid = {"facts":[{"effect":"Stores a decision.", "refs":[{"id":992}]}]}
        corrected = {"facts":[{"effect":"Stores a decision.", "refs":[{"id":2}]}]}
        with patch.object(self.model,"request",side_effect=[invalid,corrected]) as mock:
            facts = facts_for(self.model,self.db,self.pr)
            self.assertEqual(facts, facts_for(self.model,self.db,self.pr))
        self.assertEqual(mock.call_count,2)
        self.assertEqual(self.model.validation_notes,["Invalid evidence ID"])
        ref = facts[0]["refs"][0]
        self.assertEqual(ref["quote"],"save_decision(vote)")
        self.assertEqual(ref["id"],self.pr["clips"][1]["id"])
        self.assertTrue(ref["url"].endswith("R8"))

    def test_no_assumed_test_success(self):
        bad = {"facts":[{"effect":"All tests passed.", "refs":[{"id":2}]}]}
        with patch.object(self.model,"request",return_value=bad) as mock:
            with self.assertRaisesRegex(ValueError,"Unsupported model claim"):
                facts_for(self.model,self.db,self.pr)
        self.assertEqual(mock.call_count, 2)
        self.assertFalse(self.db.execute("SELECT * FROM inference").fetchall())
