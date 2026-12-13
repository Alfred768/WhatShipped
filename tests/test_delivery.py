"""Exercise GitHub → report → local decisions with deterministic, isolated inputs."""

import sqlite3
import time
from contextlib import closing
from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from whatshipped import collector, contributions, delivery, reports, server, store
from whatshipped.auth import Account
from whatshipped.repository import identify, repo_name

URL = "http://127.0.0.1:8787"
HEADERS = {"Origin": URL, "X-WhatShipped": "1"}
NAME = store.settings()["project"]
START = "2026-12-12T01:00:00Z"
END = "2026-12-12T01:00:09Z"
NOW = "2026-12-12T15:30:00Z"


class GitHub:
    """Two commits are PR-associated, one is direct. A draft is still open."""

    def __init__(self):
        self.include_second = True
        self.owner = NAME
        self.public = True

    def get(self, route, **kw):
        if route == "":
            return dict(
                full_name=self.owner,
                visibility="public",
                private=not self.public,
                default_branch="main",
                description="Show evidence",
            )
        if route == "/user":
            return {"login": "alice"}
        if route.startswith("/contents/"):
            raise RuntimeError("GitHub HTTP 404")
        raise AssertionError(route)

    def pages(self, route, **kw):
        if route == "/branches":
            return [
                {"name": k, "commit": {"sha": "3" if self.include_second else "2"}}
                for k in ["main", "old", "dev", "docs"]
            ]
        if route == "/milestones":
            return [
                dict(
                    number=1,
                    title="Review a report",
                    state="open",
                    description="Check links",
                    html_url="https://example.com/m1",
                )
            ]
        if route == "/issues":
            return [
                dict(
                    number=n,
                    title=f"Task {n}",
                    html_url=f"https://example.com/issues/{n}",
                    state="open",
                    created_at=START,
                    closed_at=None,
                    updated_at=END,
                    assignees=[{"login": "alice"}],
                    milestone={"number": 1} if n == 1 else None,
                )
                for n in (1, 3)
            ]
        if route == "/pulls":
            return [
                dict(
                    number=n,
                    user={"login": "bob" if n == 4 else "alice"},
                    title=f"Change {n}",
                    head={"ref": "work", "sha": f"a{n}"},
                    base={"ref": "main"},
                    body="Fixes #1" if n == 2 else "",
                    html_url=f"https://example.com/pull/{n}",
                    draft=n == 6,
                    state="open" if n == 6 else "closed",
                    created_at=START,
                    updated_at=END,
                    closed_at=END if n != 6 else None,
                    merged_at=END if n != 6 else None,
                    merge_commit_sha={2: "2", 4: "3", 6: None}[n],
                )
                for n in (2, 4, 6)
                if (self.include_second or n != 4) and (kw["state"] != "open" or n == 6)
            ]
        if route.endswith("/reviews"):
            if route == "/pulls/4/reviews":
                return [
                    dict(
                        id=8,
                        user={"login": "alice"},
                        submitted_at=START,
                        state="APPROVED",
                        html_url="https://example.com/review",
                    )
                ]
            return []
        if route == "/commits/1/pulls":
            return []
        if route.endswith("/commits"):
            return [
                dict(
                    sha=str(n),
                    html_url=f"https://example.com/commit/{n}",
                    author={"login": "bob" if n == 3 else "alice"},
                    commit={"message": f"Commit {n}", "committer": {"date": END}},
                    parents=[{"sha": str(n - 1)}],
                )
                for n in ([3, 2, 1] if self.include_second else [2, 1])
                if route == "/commits"
            ]
        raise AssertionError(route)


class Model:
    key = "test"
    last_error = None
    selected = "mock"
    calls = hits = tokens = 0
    latest = {"mode": "test"}
    invalid = False

    def infer(self, db, prompt, source, validate):
        self.calls += 1
        assert "lines" not in source and "patch" not in str(source)
        groups = []
        suggestions = []
        for item in source["changes"]:
            groups.append(
                dict(
                    title=item["title"],
                    detail="Added a report.",
                    category="Feature",
                    ids=[item["id"]],
                )
            )
            if item["title"] == "Change 4":
                suggestions.append(
                    {"id": item["id"], "target": "GH-1", "reason": "Check links."}
                )
        if self.invalid:
            groups[0]["ids"] = [999]
        return validate(
            dict(
                summary="The team added a report.",
                groups=groups,
                suggestions=suggestions,
            )
        )


@pytest.fixture
def source(tmp_path, monkeypatch):
    monkeypatch.setenv("WS_HOME", str(tmp_path))
    monkeypatch.setenv("DEEPSEEK_API_KEY", "")
    fake = GitHub()
    monkeypatch.setattr(collector, "GitHub", lambda cfg: fake)
    monkeypatch.setattr(collector, "utc", lambda: NOW)
    with closing(store.database(tmp_path / "accounts" / "1")) as db:
        yield fake, db


@pytest.fixture
def client(source):
    delivery.sync(source[1], model=Model())
    app = server.create(False)
    app.state.auth.sessions["alice-test"] = Account(
        1, "alice", "test-token", time.monotonic() + 60
    )
    with TestClient(app, base_url=URL) as c:
        c.cookies.set(app.state.auth.cookie, "alice-test")
        yield c


def test_refresh_finds_new_pr_without_double_counting(source):
    fake, db = source
    fake.include_second = False
    before = delivery.sync(db, model=Model())
    assert reports.project(before)["stats"]["merged"] == 1
    fake.include_second = True
    after = delivery.sync(db, model=Model())
    assert after["updated"] == [4]
    x = reports.project(after)
    assert x["stats"] == dict(
        imported=6,
        created=3,
        commits=3,
        changes=3,
        merged=2,
        direct=1,
        open=1,
        seconds=9,
        reviews=1,
    )
    assert x["openIds"] == ["p6"]
    assert x["milestones"][0]["merged"] == ["p2"]
    assert x["series"][4]["merged"] == 2 and x["series"][0]["merged"] == 0
    assert x["issues"][0]["status"] == "Merged · issue open"
    assert reports.project(after, "daily-2026-12-07")["stats"]["imported"] == 0
    assert reports.project(after, "daily-2026-12-11")["stats"] == x["stats"]
    assert reports.project(after, "daily-2026-12-12")["stats"]["open"] == 1
    assert (
        reports.project(store.snapshot(db, NAME, before["version"]))["stats"]["merged"]
        == 1
    )


def test_personal_report_counts_reviews_separately(client):
    x = client.get("/api/report?scope=mine").json()
    assert x["stats"]["merged"] == 1 and x["stats"]["reviews"] == 1
    assert "p4" not in x["planIds"]
    md = client.get("/api/export?scope=mine").text
    assert "alice" in md and "APPROVED" in md and "https://example.com/pull/4" not in md
    assert client.get("/api/report?period=weekly-2026-12-09").status_code == 422
    assert client.get("/api/report?period=daily-2026-12-13").status_code == 422
    assert client.get("/api/report?repo=Other/Example").status_code == 404


def test_review_persists_and_recomputes_both_views(client, source):
    _, db = source
    orig = client.get("/api/report").json()
    key = next(p for p in orig["prs"] if p["id"] == "p4")["links"][0]["key"]

    def vote(v, action):
        return client.post(
            "/api/review",
            json={"version": v, "key": key, "action": action},
            headers=HEADERS,
        )

    assert vote(orig["version"], "confirm").status_code == 200
    assert vote(orig["version"], "reject").status_code == 409
    merged = client.get("/api/report?period=daily-2026-12-11").json()
    assert set(merged["outcomes"][0]["ids"]) == {"p2", "p4"}
    assert "2 merged PRs" in client.get("/api/export").text
    bob = client.get("/api/report?scope=contributor&contributor=bob").json()
    assert bob["milestones"][0]["merged"] == ["p4"]
    assert bob["outcomes"][0]["ids"] == ["p4"]
    assert bob["outcomes"][0]["milestone"] == "GH-1"
    assert vote(merged["version"], "reject").status_code == 200
    replay = reports.project(delivery.sync(db, model=Model()))
    assert replay["stats"] == orig["stats"]
    assert replay["milestones"][0]["merged"] == ["p2"]
    assert (
        next(p for p in replay["prs"] if p["id"] == "p4")["links"][0]["decision"]
        == "reject"
    )
    assert vote(replay["version"], "undo").status_code == 200
    again = client.get("/api/report").json()
    assert (
        next(p for p in again["prs"] if p["id"] == "p4")["links"][0]["decision"]
        == "suggested"
    )


def test_manual_link_undo_and_isolation(client, source):
    _, db = source
    v = client.get("/api/status").json()["version"]
    payload = {"pr": 6, "target": "#3", "version": v}
    assert client.post("/api/match", json=payload).status_code == 403
    assert (
        client.post(
            "/api/match", json=dict(payload, target="#999"), headers=HEADERS
        ).status_code
        == 409
    )
    assert client.post("/api/match", json=payload, headers=HEADERS).status_code == 200
    new = delivery.sync(db, model=Model())
    assert reports.project(new)["issues"][1]["status"] == "In progress"
    key = new["prs"][0]["links"][0]["key"]
    assert (
        client.post(
            "/api/review",
            headers=HEADERS,
            json={"key": key, "version": new["version"], "action": "undo"},
        ).status_code
        == 200
    )
    assert client.get("/api/report").json()["issues"][1]["status"] == "Planned"
    other = deepcopy(new)
    other["repo"] = "Another/repo"
    with db:
        store.publish(db, other, "test")
    assert not store.snapshot(db, "Another/repo")["prs"][0]["links"]


def test_invalid_model_never_hides_work(source):
    _, db = source
    model = Model()
    model.invalid = True
    result = reports.project(delivery.sync(db, model=model))
    assert result["alerts"] and not result["summary"]
    assert result["stats"]["changes"] == len(result["groups"]) == 3
    assert all(g["raw"] for g in result["groups"])


def test_repository_and_reference_rules():
    assert repo_name("https://github.com/a/b.git") == "a/b"
    for s in ["https://example.com/a/b", "a/..", "a/b?ref=foo", "a/b/c", "--help"]:
        with pytest.raises(ValueError):
            repo_name(s)
    fake = GitHub()
    fake.public = False
    with pytest.raises(ValueError):
        identify(NAME, fake)
    assert collector.references(
        "Closes #1. acme/other#21 and acme/demo#33 https://github.com/acme/demo/issues/99",
        "acme/demo",
    ) == {1, 33, 99}


def test_unlinking_an_issue_removes_only_its_inherited_goal(client):
    view = client.get("/api/report").json()
    pr = next(p for p in view["prs"] if p["number"] == 2)
    key = next(link["key"] for link in pr["links"] if link["target"] == "#1")
    res = client.post(
        "/api/review",
        headers=HEADERS,
        json=dict(version=view["version"], key=key, action="reject"),
    )
    assert res.status_code == 200
    updated = client.get("/api/report").json()
    assert updated["milestones"][0]["merged"] == []
    assert updated["stats"]["merged"] == 2
    assert updated["issues"][0]["prs"] == []


def test_public_repository_switch(client, monkeypatch):
    monkeypatch.setattr(server, "identify", lambda name, api: {"full_name": name})
    starts = []
    monkeypatch.setattr(
        server.Worker, "start", lambda self, account: starts.append(self.cfg["project"])
    )
    assert (
        client.post(
            "/api/repositories",
            json=dict(name="https://github.com/sample/demo.git"),
            headers=HEADERS,
        ).status_code
        == 200
    )
    assert starts == ["sample/demo"]
    assert [row["repo"] for row in client.get("/api/repositories").json()] == [
        NAME,
        "sample/demo",
    ]
    assert client.get("/api/report?repo=sample/demo").status_code == 404
    assert client.get("/api/status?repo=sample/demo").json()["version"] == 0
    assert client.get("/api/report").json()["repo"] == NAME


def test_failed_brief_does_not_mark_other_dates_or_scopes(source):
    _, db = source

    class FirstBriefFails(Model):
        def infer(self, *args):
            self.invalid = not hasattr(self, "seen")
            self.seen = True
            return super().infer(*args)

    snapshot = delivery.sync(db, model=FirstBriefFails())
    # The all-contributor weekly brief is generated first.
    for legacy in (False, True):
        if legacy:
            for brief in snapshot["briefs"].values():
                brief.pop("alerts", None)
        assert reports.project(snapshot)["alerts"]
        assert not reports.project(snapshot, scope="mine")["alerts"]
        assert not reports.project(snapshot, "daily-2026-12-11")["alerts"]
        assert not reports.project(snapshot, "daily-2026-12-12")["alerts"]
        assert reports.project(snapshot)["stats"]["merged"] == 2


def test_participation_does_not_transfer_ownership(source):
    fake, db = source
    pages = fake.pages

    def shared_work(route, **kw):
        if route in ("/pulls/4/commits", "/pulls/6/commits"):
            return [
                {
                    "sha": "shared",
                    "author": {"login": "alice"},
                    "parents": [],
                    "html_url": "https://example.com/shared",
                    "commit": {
                        "message": "Added a regression test",
                        "committer": {"date": "2026-12-11T04:10:00Z"},
                    },
                }
            ]
        return pages(route, **kw)

    fake.pages = shared_work
    snapshot = delivery.sync(db, model=Model())
    mine = reports.project(snapshot, scope="mine")
    assert mine["teamChanges"] == 3 and mine["stats"]["changes"] == 2
    assert mine["stats"]["reviews"] == 1
    assert [e["kind"] for e in mine["events"]].count("prCommit") == 1
    assert mine["stats"]["prCommits"] == 1
    assert "1 commit and 1 review" in mine["activitySummary"]
    assert all("p4" not in g["ids"] for g in mine["groups"])
    assert "Added a regression test" in reports.markdown(mine)
    thu = reports.project(snapshot, "daily-2026-12-10", "mine")
    assert thu["stats"]["changes"] == 0
    assert [e["kind"] for e in thu["events"]] == ["prCommit"]
    assert thu["series"][3]["other"] == 1
    assert "https://example.com/shared" not in reports.markdown(
        reports.project(snapshot, "daily-2026-12-11", "mine")
    )


def test_unlinked_display_name_cannot_impersonate_github_login(source):
    fake, db = source
    pages = fake.pages

    def unlinked(route, **kw):
        rows = pages(route, **kw)
        if route == "/commits":
            rows[-1]["author"] = None
            rows[-1]["commit"]["author"] = {"name": "alice"}
        return rows

    fake.pages = unlinked
    snapshot = delivery.sync(db, model=Model())
    assert reports.project(snapshot)["stats"]["direct"] == 1
    assert reports.project(snapshot, scope="mine")["stats"]["direct"] == 0
    assert all(
        "c1" not in g["ids"] for g in reports.project(snapshot, scope="mine")["groups"]
    )


def test_local_plan_scope_evidence_refresh_and_history(client, source):
    _, db = source
    before = client.get("/api/report").json()
    draft = {
        "version": before["version"],
        "name": "Activity refresh",
        "criterion": "A new PR appears after the next sync.",
        "evidence": ["p4", "c1"],
    }
    create = "/api/milestones"

    def save(**changes):
        return client.post(create, json=draft | changes, headers=HEADERS)

    assert client.post(create, json=draft).status_code == 403
    assert save(evidence=["p6"]).status_code == 422  # still a draft PR
    assert save(evidence=["cUnknown"]).status_code == 422
    assert save(criterion="  ").status_code == 422
    saved = save()
    assert saved.status_code == 200
    assert save().status_code == 409
    plan = client.get("/api/report").json()
    goal = plan["milestones"][-1]
    assert (
        goal["state"] == "local"
        and goal["merged"] == ["p4"]
        and goal["direct"] == ["c1"]
    )
    assert plan["stats"] == before["stats"]
    assert len(before["milestones"]) == 1
    assert save(version=plan["version"]).status_code == 422
    assert "Activity refresh (local)" in client.get("/api/export").text
    assert client.get("/api/report?scope=mine").json()["milestones"][-1]["merged"] == []
    quiet = client.get("/api/report?period=daily-2026-12-12").json()
    assert quiet["milestones"][-1]["direct"] == []
    assert "Activity refresh" not in str(plan["goal"])
    local_id = goal["id"]
    assert (
        client.post(
            "/api/match",
            json={"pr": 6, "target": local_id, "version": plan["version"]},
            headers=HEADERS,
        ).status_code
        == 200
    )

    class Inspect(Model):
        def infer(self, db, prompt, source, validate):
            assert "Activity refresh" not in str(source)
            return super().infer(db, prompt, source, validate)

    synced = delivery.sync(db, model=Inspect())
    refreshed = reports.project(synced)["milestones"][-1]
    assert refreshed["merged"] == ["p4"] and refreshed["pending"] == ["p6"]
    assert refreshed["direct"] == ["c1"]
    other = deepcopy(synced)
    other["repo"] = "Another/repo"
    with db:
        store.publish(db, other, "test")
    assert not store.snapshot(db, "Another/repo")["localMilestones"]

    def remove(target):
        return client.post(
            f"/api/milestones/{target}/remove",
            json={"version": synced["version"]},
            headers=HEADERS,
        )

    assert remove("GH-1").status_code == 409
    assert remove(local_id).status_code == 200
    assert len(client.get("/api/report").json()["milestones"]) == 1
    assert len(store.snapshot(db, NAME, plan["version"])["localMilestones"]) == 1
    assert not delivery.sync(db, model=Inspect())["localMilestones"]


def test_repo_with_no_plan_keeps_optional_local_goals_unlinked(source):
    fake, db = source
    pages = fake.pages
    fake.pages = lambda route, **kw: (
        [] if route in ("/milestones", "/issues") else pages(route, **kw)
    )
    snapshot = delivery.sync(db, model=Model())
    assert not snapshot["goal"]["milestones"]
    store.local_milestone(
        db,
        NAME,
        snapshot["version"],
        name="Check imports",
        criterion="An empty repository shows an empty report.",
    )
    report = reports.project(store.snapshot(db, NAME))
    assert len(report["milestones"]) == 1
    assert not report["milestones"][0]["merged"]
    assert all(not g["milestone"] for g in report["outcomes"])


def test_contributor_report_uses_only_selected_evidence_and_caches(client, monkeypatch):
    class ScopedModel(Model):
        def infer(self, db, prompt, source, validate):
            assert [x["title"] for x in source["changes"]] == ["Change 4"]
            result = super().infer(db, prompt, source, validate)
            result["summary"] = "One scoped update."
            return result

    model = ScopedModel()
    monkeypatch.setattr(server, "DeepSeek", lambda: model)
    team = client.get("/api/report").json()
    assert [(m["login"], m["changes"]) for m in team["contributors"]] == [
        ("alice", 2),
        ("bob", 1),
    ]
    args = dict(
        scope="contributor",
        contributor="bob",
        period=team["period"],
        version=team["version"],
    )
    row = client.get("/api/report", params=args).json()
    assert row["viewer"] == "alice" and row["contributor"] == "bob"
    assert row["stats"]["changes"] == 1 and row["teamChanges"] == 3
    assert row["stats"]["open"] == row["stats"]["reviews"] == 0
    assert row["issues"] == [] and row["milestones"][0]["merged"] == []
    assert row["planIds"] == ["p4"] and row["openIds"] == []
    assert sum(d["merged"] for d in row["series"]) == 1
    assert {e["author"] for e in row["events"]} == {"bob"}
    assert row["needsBrief"] and not row["summary"] and not row["receipts"]
    assert row["groups"][0]["raw"] and row["groups"][0]["ids"] == ["p4"]
    assert "The team" not in client.get("/api/export", params=args).text
    assert model.calls == 0
    assert client.post("/api/report", params=args).status_code == 403
    for _ in range(2):
        report = client.post("/api/report", params=args, headers=HEADERS).json()
        assert not report["needsBrief"] and report["summary"] == "One scoped update."
        assert report["receipts"][0]["scope"] == "contributor"
        assert report["outcomes"][0]["ids"] == ["p4"]
    md = client.get("/api/export", params=args).text
    assert "@bob" in md and "One scoped update." in md
    assert "Change 2" not in md and "alice" not in md and "/pull/4" in md
    assert model.calls == 1 and client.get("/api/report").json() == team
    mine = client.get("/api/report?scope=mine").json()
    assert mine["viewer"] == "alice" and mine["stats"]["changes"] == 2
    assert mine["contributors"] == row["contributors"]
    assert client.get(
        "/api/report", params={**args, "period": "daily-2026-12-11"}
    ).json()["needsBrief"]
    quiet = client.get(
        "/api/report", params={**args, "period": "daily-2026-12-12"}
    ).json()
    assert quiet["contributor"] == "bob" and quiet["stats"]["changes"] == 0
    assert not quiet["needsBrief"] and not quiet["groups"]
    assert all(not x["changes"] for x in quiet["contributors"])


@pytest.mark.parametrize(
    "query",
    [
        "scope=mine&contributor=bob",
        "scope=all&contributor=bob",
        "scope=contributor",
        "scope=contributor&contributor=nobody",
        "scope=contributor&contributor=%5Bunlinked%5D",
    ],
)
def test_contributor_filter_rejects_mixed_or_unknown_scopes(client, query):
    for endpoint in ("report", "export"):
        assert client.get("/api/" + endpoint + "?" + query).status_code == 422


class CommitModel(Model):
    def __init__(self):
        self.inputs = []
        self.latest = {"mode": "generated", "receipt": {"model": "mock", "status": 200}}

    def infer(self, db, prompt, source, validate):
        self.calls += 1
        self.inputs.append(source)
        assert "changes" not in source and "milestones" not in source
        return validate(
            dict(
                groups=[
                    dict(
                        ids=([999] if self.invalid else group["ids"]),
                        detail=f"Worked on {group['subjects'][0]}.",
                    )
                    for group in source["groups"]
                ]
            )
        )


def test_review_only_member_and_commit_author_cannot_inherit_delivery(source):
    fake, db = source
    pages = fake.pages

    def participants(route, **kw):
        if route == "/pulls/4/reviews":
            return [{**pages(route, **kw)[0], "user": {"login": "casey"}}]
        if route == "/pulls/4/commits":
            return [
                dict(
                    sha="other",
                    author={"login": "helper[bot]"},
                    parents=[],
                    html_url="https://example.com/other",
                    commit={
                        "message": "Update dependencies",
                        "committer": {"date": END},
                    },
                )
            ]
        return pages(route, **kw)

    fake.pages = participants
    snapshot = delivery.sync(db, model=Model())
    model = CommitModel()
    for login, kind in [("casey", "review"), ("helper[bot]", "prCommit")]:
        row = reports.project(
            snapshot, scope="contributor", contributor=login, db=db, model=model
        )
        assert [e["kind"] for e in row["events"]] == [kind]
        assert row["stats"]["participatingPrs"] == 1
        assert ("1 review" if kind == "review" else "1 commit") in row[
            "activitySummary"
        ]
        assert row["prs"][0]["number"] == 4 and row["planIds"] == []
        assert not row["stats"]["changes"] and not row["needsBrief"]
        assert not row["outcomes"] and not row["groups"]
        if kind == "review":
            assert model.calls == 0 and not row["summary"] and not row["receipts"]
        else:
            assert "Update dependencies" in row["summary"] and row["receipts"]
            assert row["technicalContributions"][0]["shas"] == ["other"]
    assert model.calls == 1


def test_contributor_commits_match_daily_weekly_picker_chart_and_export(
    source, monkeypatch
):
    fake, db = source
    pages = fake.pages

    def commit(n):
        return dict(
            sha=f"feature{n}",
            author={"login": "helper" if n < 9 else "someone-else"},
            html_url=f"https://example.com/commit/feature{n}",
            commit={
                "message": f"Improvement {n}",
                # First two commits are on Friday in New York.
                "committer": {"date": END if n < 3 else NOW},
            },
        )

    def shared_work(route, **kw):
        if route == "/pulls/4/commits":
            return [commit(n) for n in range(1, 6)]
        if route == "/pulls/6/commits":
            return [commit(n) for n in (6, 7, 8, 9)]
        if route == "/pulls":
            rows = pages(route, **kw)
            for row in rows:
                if row["number"] == 4:
                    row["merged_at"] = row["closed_at"] = NOW
            return rows
        return pages(route, **kw)

    fake.pages = shared_work
    snapshot = delivery.sync(db, model=Model())
    model = CommitModel()
    monkeypatch.setattr(server, "DeepSeek", lambda: model)
    app = server.create(False)
    app.state.auth.sessions["alice-test"] = Account(
        1, "alice", "test-token", time.monotonic() + 60
    )
    with TestClient(app, base_url=URL) as client:
        client.cookies.set(app.state.auth.cookie, "alice-test")
        for period, expected in [
            ("daily-2026-12-11", 2),
            ("daily-2026-12-12", 6),
            ("weekly-2026-12-07", 8),
        ]:
            args = dict(
                scope="contributor",
                contributor="helper",
                period=period,
                version=snapshot["version"],
            )
            row = client.get("/api/report", params=args).json()
            author = next(c for c in row["contributors"] if c["login"] == "helper")
            assert author["commits"] == row["stats"]["prCommits"] == expected
            assert [d["prCommits"] for d in row["series"]][4:6] == [2, 6]
            assert not row["stats"]["changes"] and not row["outcomes"]
            assert not row["openIds"] and not row["planIds"]
            assert (
                row["needsBrief"] is True and not row["receipts"] and not row["summary"]
            )
            assert row["viewer"] == "alice"
            assert len(row["events"]) == expected
            assert {e["author"] for e in row["events"]} == {"helper"}
            assert row["stats"]["participatingPrs"] == (1 if expected == 2 else 2)
            assert f"@helper contributed {expected} commits" in row["activitySummary"]
            md = client.get("/api/export", params=args).text
            assert row["activitySummary"] in md and "## Contributions by PR" in md
            assert md.count("https://example.com/commit/feature") == expected
            assert "Improvement 9" not in md and "0 imported" not in md
            before = model.calls
            assert client.post("/api/report", params=args).status_code == 403
            result = client.post("/api/report", params=args, headers=HEADERS).json()
            assert model.calls == before + 1 and not result["needsBrief"]
            assert result["summary"].startswith("Worked on Improvement")
            assert not result["outcomes"] and not result["stats"]["changes"]
            assert result["receipts"][0]["purpose"] == "PR commits"
            assert "Improvement 9" not in str(model.inputs)
            refs = {s for g in result["technicalContributions"] for s in g["shas"]}
            assert refs == {e["sha"] for e in row["events"]}
            cached = client.get("/api/report", params=args).json()
            assert cached["receipts"][0]["mode"] == "cached"
            assert cached["summary"] == result["summary"] and not cached["needsBrief"]
            md = client.get("/api/export", params=args).text
            assert (
                result["summary"] in md
                and md.count("https://example.com/commit/feature") == expected
            )
            assert model.calls == before + 1
            if expected == 8:
                assert "merged · opened by @bob · 5 commits" in md
                assert "draft · opened by @alice · 3 commits" in md
                assert "No mainline changes" not in md
    assert model.calls == 3
    mine = reports.project(dict(snapshot, viewer="helper"), scope="mine", db=db)
    assert mine["technicalContributions"] == result["technicalContributions"]
    assert mine["stats"] == row["stats"] and mine["events"] == row["events"]


def test_contributor_ai_failure_keeps_sources_and_can_retry(source):
    _, db = source
    snapshot = delivery.sync(db, model=Model())
    model = Model()
    model.invalid = True

    def load():
        return reports.project(
            snapshot, scope="contributor", contributor="bob", db=db, model=model
        )

    row = load()
    assert not row["summary"] and row["alerts"] and row["groups"][0]["raw"]
    model.invalid = False
    assert load()["summary"] and model.calls == 2


def test_my_work_summarizes_own_commits_and_recovers_from_invalid_citations(
    source, monkeypatch
):
    fake, db = source
    pages = fake.pages

    def shared_work(route, **kw):
        if route in ("/pulls/4/commits", "/pulls/6/commits"):
            return [
                dict(
                    sha="unique-sha",
                    author={"login": "alice"},
                    html_url="https://example.com/unique",
                    commit={
                        "message": "Add a search filter",
                        "committer": {"date": END},
                    },
                )
            ]
        return pages(route, **kw)

    fake.pages = shared_work
    r = delivery.sync(db, model=Model())
    model = CommitModel()
    model.invalid = True
    monkeypatch.setattr(server, "DeepSeek", lambda: model)
    app = server.create(False)
    app.state.auth.sessions["alice-test"] = Account(
        1, "alice", "test-token", time.monotonic() + 60
    )
    with TestClient(app, base_url=URL) as c:
        c.cookies.set(app.state.auth.cookie, "alice-test")
        args = dict(scope="mine", period="weekly-2026-12-07", version=r["version"])
        base = c.get("/api/report", params=args).json()
        assert base["needsBrief"] is True and base["stats"]["prCommits"] == 1
        assert model.calls == 0
        for invalid in [
            dict(args, scope="all"),
            dict(args, contributor="bob"),
            dict(scope="mine"),
        ]:
            assert (
                c.post("/api/report", params=invalid, headers=HEADERS).status_code
                == 422
            )
        failed = c.post("/api/report", params=args, headers=HEADERS).json()
        assert failed["alerts"] and not failed["technicalContributions"]
        assert (
            failed["events"] == base["events"] and failed["summary"] == base["summary"]
        )
        assert c.get("/api/report", params=args).json()["needsBrief"] is True
        model.invalid = False
        result = c.post("/api/report", params=args, headers=HEADERS).json()
        assert result["technicalContributions"][0]["shas"] == ["unique-sha"]
        assert (
            result["stats"] == base["stats"] and result["outcomes"] == base["outcomes"]
        )
        assert result["milestones"] == base["milestones"]
        assert model.calls == 2 and not result["alerts"]
        assert c.get("/api/report").json()["technicalContributions"] == []
        assert "Add a search filter" in c.get("/api/export", params=args).text
        assert model.calls == 2


@pytest.mark.parametrize(
    "ids",
    [
        [[1, 3], [2]],
        [[1, 1], [3]],
        [[1], [3]],
        [[True, 2], [3]],
        [[1, 2], [4]],
        [[1, 2, 3]],
    ],
)
def test_technical_groups_reject_cross_pr_duplicate_missing_or_invented_ids(ids):
    batch = [dict(id="p1", sha="a"), dict(id="p1", sha="b"), dict(id="p2", sha="c")]
    with pytest.raises(ValueError):
        contributions.validate_groups(
            batch,
            {"groups": [dict(ids=refs, detail="Changed filtering.") for refs in ids]},
        )


@pytest.mark.parametrize(
    "text",
    [
        "Merged the entire PR.",
        "Deployed changes.",
        "Tests passed.",
        "See https://example.org",
    ],
)
def test_technical_groups_reject_unsupported_claims(text):
    with pytest.raises(ValueError):
        contributions.validate_groups(
            [dict(id="p1", sha="only")], {"groups": [dict(ids=[1], detail=text)]}
        )


def test_personal_cache_tracks_commit_evidence_across_syncs(source):
    _, db = source
    model = CommitModel()
    report = dict(repo="sample/app", model="mock", version=1)
    entries = [
        dict(
            id="p1",
            sha=f"s{i}",
            title=f"Feature {i}",
            author="alice",
            kind="prCommit",
            at=NOW,
        )
        for i in range(15)
    ]
    entries.append(dict(entries[0], author="bob", title="Excluded"))

    def load():
        return contributions.technical_brief(
            db, model, report, "weekly-2026-12-07", "alice", entries
        )

    groups, receipts, errors, needs = load()
    assert sum(len(g["shas"]) for g in groups) == 15
    assert len(receipts) == 2 and not errors and not needs
    assert "Excluded" not in str(model.inputs)
    report["version"] = 2
    assert load()[1][0]["mode"] == "cached" and model.calls == 2
    entries[0]["sha"] = "newsha"
    assert "newsha" in {sha for g in load()[0] for sha in g["shas"]}
    assert model.calls == 4


def test_report_activity_timeline_is_local_and_counts_commits_once(source):
    _, db = source
    data = delivery.sync(db, model=Model())
    commit = dict(
        sha="unique",
        author="helper",
        at=START,
        title="Add charts",
        url="https://example.com/commit/unique",
    )
    for p in data["prs"]:
        p["commits"] = [commit]
    data["events"] = delivery.timeline(data)
    daily = reports.project(data, "daily-2026-12-11")
    day = daily["edition"]
    assert len(day["bins"]) == 24
    assert day["peak"] == 20 and day["focus"] == "Evening"
    assert day["commits"] == 2
    assert day["people"] == ["alice", "bob", "helper"]
    assert day["bins"][20] == len(daily["events"]) == day["events"] == 8
    assert day["prs"] == 3
    assert sum(item["percent"] for item in day["distribution"]) == 100
    assert len(day["items"]) == 4
    assert any(
        ref["elapsed"] == "9s" for item in day["items"] for ref in item["sources"]
    )
    week = reports.project(data)["edition"]
    assert week["bins"] == [0, 0, 0, 0, 8, 0, 0]
    assert week["peak"] == 4
    personal = reports.project(data, scope="contributor", contributor="helper")
    assert personal["edition"]["commits"] == 1
    assert personal["edition"]["people"] == ["helper"]
    assert personal["stats"]["merged"] == 0
    assert personal["edition"]["items"][0]["stage"] != "landed"
    quiet = reports.project(data, "daily-2026-12-12")["edition"]
    assert quiet["peak"] is None and quiet["focus"] is None
    assert not quiet["pending"] and not quiet["items"] and not quiet["distribution"]


def test_deepseek_edition_is_cached_and_shared_with_export(client, monkeypatch):
    class Editor(Model):
        def infer(self, db, prompt, source, validate):
            self.calls += 1
            assert len(source["items"]) == 4
            return validate(
                dict(
                    overview="Adds a report and a fix.",
                    closing="One draft remains open.",
                    items=[
                        dict(
                            id=e["id"],
                            category="Fix" if e["title"] == "Change 2" else "Feature",
                            detail="Scopes data to each verified account.",
                        )
                        for e in source["items"]
                    ],
                )
            )

    model = Editor()
    monkeypatch.setattr(server, "DeepSeek", lambda: model)
    before = client.get("/api/report").json()
    assert before["edition"]["pending"] and not before["edition"]["ai"]
    args = dict(
        repo=NAME, period=before["period"], scope="all", version=before["version"]
    )
    endpoint = "/api/report?editorial=true"
    assert client.post(endpoint, headers=HEADERS).status_code == 422
    for _ in range(2):
        resp = client.post(
            "/api/report", params={**args, "editorial": True}, headers=HEADERS
        )
        assert resp.status_code == 200
        doc = resp.json()["edition"]
        assert doc["ai"] and not doc["pending"]
        assert {i["section"] for i in doc["items"]} == {"fixed", "built", "progress"}
        assert all(i["detail"] == "Scopes data to each account." for i in doc["items"])
    assert client.get("/api/report", params=args).json()["edition"] == doc
    assert not client.get("/api/report?period=daily-2026-12-11").json()["edition"]["ai"]
    md = client.get("/api/export", params=args).text
    for token in [
        doc["overview"],
        doc["closing"],
        "Peak day",
        "7 days",
        "Work distribution",
        "New things we built",
        "Problems we solved",
        "In progress",
        "open to merge 9s",
        "Contributors",
        "75%",
        "25%",
    ]:
        assert token in md
    assert model.calls == 1


def test_report_rating_is_private_scoped_reversible_and_pinned(client):
    report = client.get("/api/report").json()
    args = dict(
        repo=NAME, scope="all", period=report["period"], version=report["version"]
    )
    path = "/api/report/feedback"
    assert client.post(path, params=args, json={"useful": True}).status_code == 403
    assert (
        client.post(
            path,
            params={**args, "period": "invalid"},
            headers=HEADERS,
            json={"useful": True},
        ).status_code
        == 422
    )
    assert (
        client.post(
            path,
            params={**args, "version": 9999},
            headers=HEADERS,
            json={"useful": True},
        ).status_code
        == 404
    )
    exported = client.get("/api/export", params=args).text
    for useful in (True, False, None):
        response = client.post(
            path, params=args, headers=HEADERS, json=dict(useful=useful)
        )
        assert response.status_code == 200
        assert (
            client.get("/api/report", params=args).json()["edition"]["feedback"]
            is useful
        )
        for other in [
            dict(scope="contributor", contributor="bob"),
            dict(scope="mine"),
            dict(period="daily-2026-12-11"),
        ]:
            assert (
                client.get("/api/report", params={**args, **other}).json()["edition"][
                    "feedback"
                ]
                is None
            )
        assert client.get("/api/export", params=args).text == exported


def test_report_rejects_unknown_or_missing_items_and_unsupported_claims():
    source = [dict(id=1, stage="progress")]
    valid = dict(id=1, category="Fix", detail="Adjusts the activity count.")
    for items in (
        [],
        [valid, valid],
        [dict(valid, id=2)],
        [dict(valid, category="Made up")],
        [dict(valid, detail="Merged the draft.")],
        [dict(valid, detail="Verified release.")],
        [dict(valid, detail="Saved 90% of costs.")],
    ):
        with pytest.raises(ValueError):
            reports.edition.validate(
                source, dict(items=items, overview="Open task.", closing="Draft only.")
            )


def test_invalid_editor_keeps_github_evidence_and_never_labels_fallback_ai(
    client, monkeypatch
):
    class BrokenEditor(Model):
        def infer(self, db, prompt, source, validate):
            self.calls += 1
            return validate(
                {"overview": "Deployed!", "closing": "All set.", "items": []}
            )

    editor = BrokenEditor()
    monkeypatch.setattr(server, "DeepSeek", lambda: editor)
    before = client.get("/api/report").json()
    row = client.post(
        "/api/report",
        params=dict(version=before["version"], period=before["period"], editorial=True),
        headers=HEADERS,
    ).json()
    assert editor.calls == 2
    assert row["alerts"] and not row["edition"]["ai"]
    assert row["edition"]["items"] == before["edition"]["items"]
    assert row["edition"]["overview"] == before["edition"]["overview"]
    assert client.get("/api/report").json() == before


def test_equal_shares_have_the_same_precision():
    items = [{"category": name} for name in ["Docs", "Tests", "Fix"] + ["Feature"] * 5]
    rows = reports.edition.distribution(items)
    assert [row["percent"] for row in rows] == [62.5, 12.5, 12.5, 12.5]


def test_remote_branches_count_unique_shas_and_follow_the_pr_lifecycle(source):
    fake, db = source
    original = fake.pages
    phase = "branch"
    reads = []
    work = dict(
        sha="new",
        author={"login": "helper"},
        parents=[{"sha": "3"}],
        html_url="https://example.com/commit/new",
        commit={"message": "Build an activity chart", "committer": {"date": END}},
    )

    def pages(route, **kw):
        if route == "/branches":
            return original(route, **kw) + [
                dict(name=name, commit={"sha": "new"})
                for name in ("feature/chart", "dev/chart")
            ]
        if route == "/commits" and kw.get("sha") == "new":
            reads.append(kw["sha"])
            return [work, *original(route, **kw)]
        if route == "/pulls/6/commits" and phase != "branch":
            return [work]
        if route == "/pulls" and phase == "merged":
            rows = original(route, **kw)
            if kw["state"] == "open":
                return []
            for row in rows:
                if row["number"] == 6:
                    row.update(
                        state="closed",
                        draft=False,
                        merged_at=END,
                        closed_at=END,
                        merge_commit_sha="merge6",
                    )
            return rows
        return original(route, **kw)

    fake.pages = pages
    first = delivery.sync(db, model=Model())
    assert len(first["branchCommits"]) == 1
    v = reports.project(first, scope="contributor", contributor="helper")
    assert v["stats"]["merged"] == v["stats"]["changes"] == 0
    assert v["edition"]["commits"] == 1 and v["edition"]["prs"] == 0
    assert v["branchWork"] == [
        dict(
            branches=["dev/chart", "feature/chart"],
            pr=None,
            state="No PR",
            shas=["new"],
        )
    ]
    assert v["edition"]["items"][0]["section"] == "progress"
    assert v["edition"]["items"][0]["commitAuthors"] == ["helper"]
    assert "Build an activity chart" in reports.markdown(v)
    assert "https://example.com/commit/new" in reports.markdown(v)
    assert v["series"][4]["other"] == 1
    phase = "draft"
    draft = delivery.sync(db, model=Model())
    assert not draft["branchCommits"]
    v = reports.project(draft, scope="contributor", contributor="helper")
    assert v["branchWork"][0]["pr"] == "p6" and v["edition"]["commits"] == 1
    phase = "merged"
    merged = delivery.sync(db, model=Model())
    v = reports.project(merged, scope="contributor", contributor="helper")
    assert (
        v["edition"]["commits"] == 1
        and not v["branchWork"]
        and not v["stats"]["merged"]
    )
    assert reads == ["new"]
    assert (
        store.snapshot(db, NAME, first["version"])["branchCommits"]
        == first["branchCommits"]
    )


def test_partial_branch_coverage_is_disclosed(source):
    fake, db = source
    original = fake.pages

    def pages(route, **kw):
        if route == "/branches":
            return original(route, **kw) + [
                dict(name="dev/missing", commit={"sha": "lost"})
            ]
        if route == "/commits" and kw.get("sha") == "lost":
            raise RuntimeError("Branch disappeared")
        return original(route, **kw)

    fake.pages = pages
    report = reports.project(delivery.sync(db, model=Model()))
    assert report["sync"]["branchGaps"] == ["dev/missing"]
    assert report["stats"]["merged"] == 2
    assert "Incomplete branch coverage" in reports.markdown(report)


def test_calendar_and_versions_do_not_reset_scope_or_count_unchanged_syncs(
    client, source
):
    _, db = source
    args = dict(repo=NAME, scope="contributor", contributor="bob")
    first = client.get("/api/report", params=args).json()
    query = {**args, "period": first["period"]}
    history = "/api/report-history"
    rows = client.get(history, params=args).json()
    assert len({r["period"] for r in rows}) == len(rows)
    assert {row["period"]: row["events"] for row in rows} == {
        "weekly-2026-12-07": 2,
        "daily-2026-12-11": 2,
        "daily-2026-12-12": 0,
    }
    for _ in range(3):
        delivery.sync(db, model=Model())
    versions = client.get(history, params=query).json()
    assert len(versions) == 1 and versions[0]["merged"] == 1
    source[0].include_second = False
    delivery.sync(db, model=Model())
    assert (
        client.get(
            history, params={**query, "scope": "all", "contributor": ""}
        ).status_code
        == 422
    )
    team = client.get(history, params=dict(repo=NAME, period=first["period"])).json()
    assert [v["merged"] for v in team] == [1, 2]


def test_frozen_daily_report_and_export_survive_later_changes(client, monkeypatch):
    args = dict(
        repo=NAME,
        period="daily-2026-12-12",
        scope="mine",
        version=client.get("/api/status").json()["version"],
    )
    original = client.post(
        "/api/report", params={**args, "save": True}, headers=HEADERS
    ).json()
    assert original["edition"]["events"] == 0
    export = client.get("/api/export", params=args).text
    assert client.get("/api/report", params=args).json()["saved"]
    assert (
        not client.get("/api/report", params={**args, "scope": "all"})
        .json()
        .get("saved")
    )
    monkeypatch.setattr(server, "markdown", lambda view: "updated exporter")
    monkeypatch.setattr(server, "project", lambda *args, **kw: {"unfrozen": True})
    assert client.get("/api/export", params=args).text == export
    assert (
        client.get("/api/report", params=args).json()["edition"] == original["edition"]
    )


def test_read_only_sharing_is_pinned_explicit_and_reversible(client, monkeypatch):
    from whatshipped import sharing

    monkeypatch.setattr(
        sharing.auth, "github", lambda *a, **kw: dict(id=2, login="bob")
    )
    args = dict(
        repo=NAME,
        period="weekly-2026-12-07",
        scope="all",
        version=client.get("/api/status").json()["version"],
    )
    text = client.get("/api/export", params=args).text
    path = "/api/shared"
    assert client.get(path).json() == []
    payload = dict(login="bob", preview=text)
    assert client.post(path, params=args, json=payload).status_code == 403
    assert (
        client.post(
            path,
            params=args,
            json=dict(payload, preview="edited report"),
            headers=HEADERS,
        ).status_code
        == 409
    )
    for _ in range(2):
        assert (
            client.post(path, params=args, json=payload, headers=HEADERS).status_code
            == 200
        )
    (record,) = client.get(path).json()
    assert record["sent"] and record["recipient"] == "bob"
    uri = path + "/" + record["id"]
    auth = client.app.state.auth
    for uid, login in ((2, "bob"), (3, "charlie")):
        auth.sessions[login] = Account(uid, login, "test", time.monotonic() + 60)
        client.cookies.set(auth.cookie, login)
        assert client.get("/api/report", params=args).status_code == 404
        if uid == 2:
            assert not client.get(path).json()[0]["sent"]
            assert client.get(uri).text == text
        else:
            assert client.get(path).json() == []
            assert client.get(uri).status_code == 404
        assert client.post(uri + "/revoke", headers=HEADERS).status_code == 404
    client.cookies.set(auth.cookie, "alice-test")
    assert client.post(uri + "/revoke", headers=HEADERS).status_code == 200
    client.cookies.set(auth.cookie, "bob")
    assert client.get(uri).status_code == 404


def test_old_worker_cannot_replace_branch_coverage_after_upgrade(source):
    _, db = source
    modern = delivery.sync(db, model=Model())
    old = deepcopy(modern)
    old.pop("branchCommits")
    old.pop("branchGaps")
    with pytest.raises(sqlite3.IntegrityError, match="branch coverage"), db:
        store.publish(db, old, "GitHub sync")
    assert store.snapshot(db, NAME)["version"] == modern["version"]
    old["repo"] = "legacy/project"
    with db:
        store.publish(db, old, "GitHub sync")
    assert "branchCommits" not in store.snapshot(db, old["repo"])
    assert delivery.sync(db, model=Model())["version"] > modern["version"]
