"""Test real DeepSeek independently of the dashboard."""

import getpass
import json
import sqlite3
import sys
from contextlib import closing

from .model import BadRequest, DeepSeek, facts_for, parse_content, validation_reason
from .source import SECRET, GitHub, assemble, utc
from .store import settings, state


def save_example(model, data):
    """Local diagnostic data for the public PR only. Never used to populate reports."""
    if (
        data is None
        or data["repo"] != "Alfred768/WhatShipped"
        or not isinstance(model.last_content, str)
    ):
        return
    capture = {"at": utc(), "source": data, "response": model.last_content}
    serialized = json.dumps(capture, ensure_ascii=False)
    if model.key and model.key in serialized:
        return
    path = state() / "pr12-replay.json"
    path.write_text(SECRET.sub("[redacted]", serialized))
    path.chmod(0o600)


def replay():
    """Only exercise parsing and reference validation. No credentials or network."""
    path = state() / "pr12-replay.json"
    if not path.exists():
        print(
            "No saved PR #12 response. This check cannot reconstruct earlier API outputs."
        )
        return 2
    capture = json.loads(path.read_text())

    class Recorded:
        def infer(self, db, prompt, source, validate):
            return validate(parse_content(capture["response"]))

    print("Local validation of a previous response from", capture["at"])
    try:
        facts = facts_for(Recorded(), None, capture["source"])
    except (ValueError, KeyError, AttributeError, IndexError, TypeError) as exc:
        print("Validation stopped:", validation_reason(exc))
        return 1
    print("Cited observations:", len(facts))
    return 0


def run():
    model = DeepSeek(attempts=1)
    if not model.key and sys.stdin.isatty():
        model.key = getpass.getpass(
            "DeepSeek API key (hidden, this run only): "
        ).strip()
    if not model.key:
        print("No key supplied. No authenticated request was sent.")
        return 2
    if model.key.startswith(("KEY=", "DEEPSEEK_API_KEY=")):
        model.key = model.key.split("=", 1)[1].strip().strip("\"'")
    if not model.key or not model.key.isascii() or any(c.isspace() for c in model.key):
        print("Enter the API key only. No request was sent.")
        return 2
    receipt = {"at": utc(), "requested": model.name, "stage": "connection check"}
    data = None
    try:
        print("Calling api.deepseek.com/chat/completions with", model.name, flush=True)
        ping = model.request(
            'Return exactly this JSON object without Markdown: {"check":"ok"}',
            {"check": "ok"},
            minimal=True,
        )
        receipt["ping"] = model.receipt
        if ping.get("check") != "ok":
            raise ValueError("Invalid test response")
        print("DeepSeek returned", model.receipt, flush=True)
        receipt["stage"] = "GitHub PR retrieval"
        cfg = settings()
        github = GitHub(cfg)
        pr = github.get("/pulls/12")
        data = assemble(cfg, pr, list(github.pages("/pulls/12/files")), [])
        print("Analyzing merged PR #12", data["sha"][:10], flush=True)
        receipt["stage"] = "PR analysis and citation validation"
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("CREATE TABLE inference(id TEXT PRIMARY KEY,response TEXT)")
            facts = facts_for(model, db, data)
        receipt["pr"] = {
            "number": 12,
            "sha": data["sha"],
            "facts": len(facts),
            "response": model.receipt,
        }
        receipt["observations"] = [
            {
                "effect": fact["effect"],
                "references": [
                    {"id": ref["id"], "path": ref["path"], "url": ref["url"]}
                    for ref in fact["refs"]
                ],
            }
            for fact in facts
        ]
        for fact in facts:
            print(fact["effect"])
            for ref in fact["refs"]:
                print(" ", ref["url"])
        receipt["stage"] = "complete"
        print(
            "Success. The DeepSeek response contains citations verified against PR #12."
        )
        return 0
    except Exception as exc:
        receipt["error"] = model.last_error or (
            str(exc)
            if isinstance(exc, BadRequest)
            or (type(exc) is RuntimeError and str(exc).startswith("GitHub "))
            else validation_reason(exc)
            if isinstance(exc, ValueError)
            else type(exc).__name__
        )
        print("Stopped during", receipt["stage"], "·", receipt["error"])
        return 1
    finally:
        receipt["calls"] = model.calls
        receipt["last_response"] = model.receipt
        receipt["diagnostics"] = model.failures
        receipt["validation_notes"] = model.validation_notes
        if model.validation_notes:
            print("Validation details:", " · ".join(model.validation_notes))
        if model.models is not None:
            receipt["available_models"] = model.models
            print(
                "Model IDs returned by DeepSeek:",
                ", ".join(model.models) or "unavailable",
            )
        for event in model.failures:
            print("Request diagnostic:", event)
        state().mkdir(parents=True, exist_ok=True, mode=0o700)
        (state() / "deepseek-check.json").write_text(json.dumps(receipt, indent=2))
        save_example(model, data)


if __name__ == "__main__":
    raise SystemExit(replay() if sys.argv[1:] == ["--replay"] else run())
