"""Exercise the actual repository and keep fault injections in memory."""
import json
from contextlib import closing
from copy import deepcopy
import pytest
from fastapi.testclient import TestClient
from backend import analysis, app, history, report
from backend.export import embed

PERIOD = ("2026-12-07", "2026-12-12")


@pytest.fixture(autouse=True)
def isolate(tmp_path, monkeypatch):
    monkeypatch.delenv("WHATSHIPPED_MODEL", raising=False)
    monkeypatch.setattr(history, "REPO", "")
    monkeypatch.setattr(report, "STATE", tmp_path)
    monkeypatch.setattr(app, "database", lambda: history.database(tmp_path/"state.db"))


@pytest.fixture(scope="module")
def collected():
    with closing(history.database(":memory:")) as db:
        repo = history.REPO
        try:
            history.REPO = ""
            return history.collect(db, *PERIOD)
        finally:
            history.REPO = repo


@pytest.fixture
def db(collected, monkeypatch):
    monkeypatch.setattr(report, "collect", lambda *args: deepcopy(collected))
    with closing(app.database()) as connection:
        yield connection


def test_pinned_evidence(db):
    """Open each cited range at its original revision, including both sides of the first capability."""
    result = report.build(db, *PERIOD)
    card = next(c for c in result["cards"] if len(c["changes"]) >= 2)
    changes = [c for c in result["changes"] if c["id"] in card["changes"]]
    assert {c["item"] for c in changes} >= {"WS-1", "WS-4"}
    assert {link["number"] for c in changes for link in c["links"]
            if link["kind"] == "Pull request"} >= {2, 8}
    for obs in result["observations"]:
        c = next(c for c in result["changes"] if c["id"] == obs["change"])
        clip = c["clips"][obs["clip"]]
        actual = history.at(c["sha"], clip["path"]).splitlines()
        assert clip["text"] == "\n".join(actual[clip["start"]-1:clip["end"]])[:2600]
        assert obs["quote"] in clip["text"]
        if c.get("origin"):
            assert "/blob/"+c["origin"]+"/" in clip["url"]
            assert clip["url"].endswith("#L%d-L%d" % (clip["start"], clip["end"]))


def test_pending_needs_reason(db):
    result = report.build(db, *PERIOD)
    card = next(c for c in result["cards"] if c["candidate"])
    assert card["why"] and card["candidate"] == "M1"
    assert not card["goal"] and not result["decisions"]


def test_rejection_survives_regeneration(db):
    """Reject the portable report link, reconnect, and verify that its code survives."""
    first = report.build(db, *PERIOD)
    card = next(c for c in first["cards"] if c["candidate"])
    for _ in range(2):
        report.review(db, first["id"], card["key"], "reject")
    assert db.execute("SELECT count(*) FROM reviews").fetchone()[0] == 1
    with closing(app.database()) as second:
        updated = report.build(second, *PERIOD)
        assert first["id"] != updated["id"]
        assert updated["decisions"][card["key"]] == "reject"
        assert card in updated["cards"]
        assert all(any(x["id"] == i and x["clips"] for x in updated["changes"]) for i in card["changes"])
        assert not report.review(second, updated["id"], card["key"], "undo")["decisions"]


def test_unplanned_work(db, collected):
    snap = deepcopy(collected)
    fix = snap["changes"][0]
    fix.update(id="urgent", sha="synthetic", goal="", subject="Emergency fix")
    snap.update(changes=[fix], goals=[])
    result = analysis.analyze(db, snap, draft={})
    card, = result["cards"]
    assert card["changes"] == ["urgent"] and not card["goal"] and not card["candidate"]


def test_merge_without_current_run(db, collected):
    result = report.build(db, *PERIOD)
    assert any(x["links"] for x in result["changes"])
    assert all(g["status"] == "Needs attention" for g in result["goals"])
    g = collected["goals"][0]
    checks = {"sha": "different", "results": {g["check"]: "passed"}}
    assert report.assessment(g, g, collected["changes"], checks, collected["head"])["result"] is None


def test_invalid_citation_withheld(db, collected):
    snap = deepcopy(collected)
    change = snap["changes"][0]
    snap["changes"] = [change]
    bad = {"quote": "missing exact text", "clip": 0, "summary": "Invented claim"}
    out = analysis.analyze(db, snap, {"observations": {change["sha"]: [bad]}})
    assert out["warnings"] and "Invented" not in str(out["cards"])
    with pytest.raises(ValueError):
        analysis.validate_observations(change, [{**bad, "clip": 99}])


def test_goal_version_invalidates_review(db, collected):
    original = report.build(db, *PERIOD)
    card = next(c for c in original["cards"] if c["candidate"])
    report.review(db, original["id"], card["key"], "confirm")
    snap = deepcopy(collected)
    g = snap["goals"][0]
    before = g.copy()
    g["criterion"] += " Include release evidence."
    assert report.assessment(g, before, [], {}, "new")["delta"] == "Scope changed"
    assert not report.attach(db, analysis.analyze(db, snap))["decisions"]


def test_repeated_collection():
    with closing(history.database(":memory:")) as db:
        a = history.collect(db, *PERIOD)
        b = history.collect(db, *PERIOD)
        assert a == b and len({x["sha"] for x in a["changes"]}) == len(a["changes"])
        assert history.collect(db, "1999-01-01", "1999-01-02")["changes"] == []


def test_group_contract():
    for members in (["a", "a"], ["a", "ghost"], []):
        with pytest.raises(ValueError):
            analysis.validate_groups([{"title":"Title","body":"Body","members":members}], [{"id":"a"}], [])
    with pytest.raises(ValueError):
        analysis.checked_text("Released in production", 80)


def test_model_failure_preserves_draft(db, monkeypatch):
    monkeypatch.setenv("WHATSHIPPED_MODEL", "unavailable-test")
    def fail(*args, **kwargs):
        raise OSError("offline")
    monkeypatch.setattr(analysis, "urlopen", fail)
    result = report.build(db, *PERIOD)
    assert result["warnings"] and "Saved AI draft" in result["mode"]
    assert result["usage"]["calls"] == 1


def test_api_review_and_errors(db):
    with TestClient(app.app) as client:
        data = {"start": PERIOD[0], "end": PERIOD[1]}
        current = client.post("/api/reports", json=data).json()
        route = "/api/reports/" + current["id"]
        assert client.get(route).json() == current
        key = next(c["key"] for c in current["cards"] if c["candidate"])
        response = client.post(route+"/review", json={"key":key, "action":"confirm"})
        assert response.json()["decisions"][key] == "confirm"
        assert client.get("/api/latest").json()["decisions"][key] == "confirm"
        assert client.post(route+"/review", json={"key":"unknown", "action":"reject"}).status_code == 404
        assert client.post("/api/reports", json={**data,"end":"1999-01-01"}).status_code == 422


def test_offline_file_escapes_sources_and_removes_decisions():
    marker = '<script id="snapshots" type="application/json">[]</script>'
    payload = "</script><script>alert(1)</script>"
    html = embed(marker, [{"decisions":{"secret":"reject"}, "text":payload}])
    assert html.count("</script>") == 1 and "secret" not in html
    assert json.loads(html.split(">",1)[1].split("<")[0])[0]["text"] == payload


def test_live_adapter_two_pass_contract_and_cache(db, collected, monkeypatch):
    """Simulate the local model transport. This is a contract test, not a quality score."""
    from io import BytesIO
    monkeypatch.setenv("WHATSHIPPED_MODEL", "contract-double")
    snapshot = deepcopy(collected)
    first = snapshot["changes"][0]
    snapshot["changes"] = [first]
    replies = [
        {"observations":[{"summary":"Read Git evidence", "clip":0,
                          "quote":first["clips"][0]["text"].splitlines()[0]}]},
        {"cards":[{"title":"Read source changes", "body":"Collect excerpts from Git.",
                   "members":[first["id"]+".0"], "suggestion":""}]}
    ]
    def respond(request, timeout):
        assert request.full_url == "http://127.0.0.1:11434/api/chat"
        value = {"message":{"content":json.dumps(replies.pop(0))}, "eval_count":3}
        return BytesIO(json.dumps(value).encode())
    monkeypatch.setattr(analysis, "urlopen", respond)
    a = analysis.analyze(db, snapshot)
    b = analysis.analyze(db, snapshot)
    assert a["usage"]["calls"] == 2 and a["usage"]["eval_count"] == 6
    assert b["usage"]["calls"] == 0 and b["usage"]["cache_hits"] == 2
    assert a["cards"] == b["cards"]


def test_failed_run_does_not_invent_regression(collected):
    g = collected["goals"][0]
    checks = {"sha":collected["head"], "results":{g["check"]:"failed"}}
    result = report.assessment(g, g, collected["changes"], checks, collected["head"])
    assert result["status"] == "Needs attention" and result["delta"] == "No measured change"


def test_portable_export_keeps_latest_report(db, tmp_path, monkeypatch):
    from backend import export
    import sys
    original = report.build(db, *PERIOD)
    (tmp_path/"dist").mkdir()
    (tmp_path/"dist"/"index.html").write_text('<script id="snapshots" type="application/json">[]</script>')
    monkeypatch.setattr(export, "ROOT", tmp_path)
    monkeypatch.setattr(export, "database", lambda path=None: history.database(path or tmp_path/"state.db"))
    monkeypatch.setattr(sys, "argv", ["export", "--start", PERIOD[0], "--end", PERIOD[1], "--include-prior-week"])
    export.main()
    assert report.get(db)["id"] == original["id"]
    assert db.execute("SELECT COUNT(*) FROM reports").fetchone()[0] == 1
