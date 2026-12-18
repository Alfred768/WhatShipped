"""Report research runs only over selected facts. All model and source I/O here is local."""

import json

import pytest
from pydantic_ai import ModelRetry

from whatshipped import context, delivery, edition, evidence, reports, server, store
from whatshipped.report_agent import Draft, Investigation

from .agent_fixture import ResearchModel
from .test_delivery import END, HEADERS, NAME, START, Model
from .test_delivery import client as client, source as source


def generate(client, selection):
    r = client.post(
        "/api/report",
        params=dict(selection, editorial=True, save=True),
        json={},
        headers=HEADERS,
    )
    assert r.status_code == 200, r.text[:220]
    return r.json()


def test_role_switch_is_a_separate_cached_investigation_not_a_permission_change(
    client, source, monkeypatch
):
    model = ResearchModel()
    monkeypatch.setattr(server, "DeepSeek", lambda: model.model)
    first = client.get("/api/report").json()
    args = dict(
        repo=NAME, period=first["period"], scope="all", version=first["version"]
    )
    assert first["audience"] == "engineering-manager"
    assert (
        client.get("/api/report", params=dict(args, audience="admin")).status_code
        == 422
    )
    for audience in ("engineering-manager", "product-manager", "engineer"):
        selection = dict(args, audience=audience)
        assert not client.get("/api/report", params=selection).json()["edition"]["ai"]
        view = generate(client, selection)
        assert view["stats"] == first["stats"]
        assert view["edition"]["ai"] and not view["needsBrief"]
        agent = view["edition"]["agent"]
        assert agent["skills"] == [
            audience + "-report",
            "milestone-analysis",
            "evidence-verification",
        ]
        manifest, ins = model.runs[-1]
        assert manifest["audience"] == audience and manifest["scope"] == "all"
        assert evidence.ROLES[audience] + " report" in ins
        assert "# Milestone analysis" in ins and "# Evidence contract" in ins
        assert agent["trace"][0]["tool"] == "read_activity"
        assert "A1" in agent["trace"][0]["refs"]
        assert generate(client, selection)["saved"]
        md = client.get("/api/export", params=selection).text
        assert evidence.ROLES[audience] + " perspective" in md
        assert view["edition"]["overviewCitations"][0]["url"] in md
        assert client.post(
            "/api/report/feedback",
            params=selection,
            json={"useful": False},
            headers=HEADERS,
        ).is_success
        assert (
            client.get("/api/report", params=selection).json()["edition"]["feedback"]
            is False
        )
    assert model.calls == 6
    mine = dict(args, scope="mine", audience="product-manager")
    view = generate(client, mine)
    assert view["stats"]["merged"] == 1 and view["edition"]["feedback"] is None
    assert model.runs[-1][0]["contributor"] == "alice"
    assert all(e["author"] == "alice" for e in view["events"])
    # A contributor with no PR ownership is still reportable through authored commits.
    db = source[1]
    snapshot = store.snapshot(db, NAME)
    snapshot["prs"][0]["commits"] = [
        dict(
            sha="separate",
            author="helper",
            at=START,
            title="Add a price filter",
            url="https://example.com/commit/separate",
        )
    ]
    snapshot["events"] = delivery.timeline(snapshot)
    with db:
        args["version"] = store.publish(db, snapshot, "GitHub sync")
    other = generate(client, dict(args, scope="contributor", contributor="helper"))
    assert other["audience"] == "engineer" and other["edition"]["ai"]
    assert not other["needsBrief"] and other["stats"]["merged"] == 0
    assert model.runs[-1][0]["contributor"] == "helper"


@pytest.mark.parametrize("reason", ["period", "attribution", "unsupported"])
def test_rebuild_excludes_only_the_disputed_item_and_retains_version(
    client, source, monkeypatch, reason
):
    model = ResearchModel()
    monkeypatch.setattr(server, "DeepSeek", lambda: model.model)
    first = client.get("/api/report").json()
    args = dict(
        repo=NAME,
        period=first["period"],
        scope="all",
        version=first["version"],
        audience="product-manager",
    )
    before = generate(client, args)
    item = before["edition"]["items"][0]
    change = dict(
        fingerprint=item["fingerprint"],
        reason=reason,
        note="private correction - never send",
    )

    def correct(args, change):
        return client.post(
            "/api/report/correction", headers=HEADERS, params=args, json=change
        )

    assert correct(args, dict(change, fingerprint="0" * 64)).status_code == 422
    response = correct(args, change)
    assert response.status_code == 200
    latest = dict(args, version=response.json()["version"])
    assert latest["version"] > args["version"]
    assert correct(args, change).status_code == 409
    updated = generate(client, latest)
    assert updated["stats"] == before["stats"]
    assert updated["edition"]["agent"]["excluded"] == 1
    assert updated["edition"]["items"][0]["dispute"] == reason
    assert not updated["edition"]["items"][0].get("citations")
    assert model.runs[-1][0]["required_output_ids"] == [2, 3, 4]
    assert "private correction" not in json.dumps([updated, model.runs])
    assert "private correction" not in client.get("/api/export", params=latest).text
    assert (
        store.get(source[1], f"correction-log/{first['version']}")["note"]
        == change["note"]
    )
    assert generate(client, args)["edition"] == before["edition"]
    other = client.get("/api/report", params=dict(latest, audience="engineer")).json()
    assert other["edition"]["agent"]["excluded"] == 0
    # A later identical sync reuses the correction, an undo reuses the original analysis.
    again = delivery.sync(source[1], model=Model())
    latest.update(version=again["version"])
    assert generate(client, latest)["edition"]["agent"]["excluded"] == 1
    undo = correct(latest, dict(change, reason="undo", note=""))
    assert undo.status_code == 200
    result = generate(client, dict(latest, version=undo.json()["version"]))
    assert result["edition"] == before["edition"]
    assert model.calls == 4


def test_agent_rejects_unseen_cross_item_status_and_review_claims(source):
    report = delivery.sync(source[1], model=Model())
    view = reports.project(report, scope="mine")
    rows = edition.items_for(view)
    facts = evidence.catalog(view, rows, {})
    deps = Investigation(facts, {})
    ids = list(facts)
    review = next(i["number"] for i in rows if i["ids"] == ["p4"])
    with pytest.raises(ModelRetry):
        deps.read("activity", [ids[0], 9999])
    assert not deps.seen
    with pytest.raises(ValueError):
        deps.citations([f"A{ids[0]}"])
    result = deps.read("activity", ids)
    assert "https://" not in json.dumps(result)
    assert "bob" not in json.dumps(result)
    assert not any("url" in row or "related" in row for row in result)
    with pytest.raises(ValueError):
        deps.citations([f"A{ids[0]}"], ids[1])
    with pytest.raises(ValueError):
        deps.citations(["D1.99"])
    a = f"A{review}"
    valid = Draft(
        overview="Review activity.",
        overview_refs=[a],
        closing="Review notes.",
        closing_refs=[a],
        items=[
            dict(id=i, category="Other", detail="Reviewed the change.", refs=[f"A{i}"])
            for i in ids
        ],
    )
    assert (
        deps.checked(valid)["overviewCitations"][0]["url"]
        == "https://example.com/review"
    )
    for text in [
        "Shipped the change.",
        "Added the fix.",
        "Deployed to every market.",
        "Merged the PR.",
        "Improved conversions by 20%.",
        "See #901.",
        "https://example.com",
    ]:
        altered = valid.model_copy(deep=True)
        altered.overview = text
        with pytest.raises(ValueError):
            deps.checked(altered)
    valid.items.append(valid.items[0])
    with pytest.raises(ValueError):
        deps.checked(valid)


def test_tickets_require_primary_actions_and_disputed_plans_are_not_sent(source):
    r = delivery.sync(source[1], model=Model())
    view = reports.project(r)
    rows = edition.items_for(view)
    selected = next(i for i in rows if i["ids"] == ["p2"])
    other = next(i for i in rows if i["ids"] == ["p4"])
    view["milestones"].append(dict(id="private", state="local", name="Confidential"))
    selected["milestones"].append("private")
    facts = evidence.catalog(view, rows, {})
    n = selected["number"]
    assert "Confidential" not in json.dumps(facts)
    assert facts[n]["plan"][0]["label"] == "GH-1"
    assert "plan" not in facts[other["number"]]
    deps = Investigation(facts, {})
    ref = deps.read("tickets", [n])[0]["ref"]
    with pytest.raises(ValueError):
        deps.citations([ref], n)
    deps.read("activity", [n])
    assert [i["ref"] for i in deps.citations([ref], n)] == [f"A{n}", ref]


class Feeds:
    def get(self, path, **query):
        record = dict(
            updated_at=END,
            user={"login": "alice"},
            html_url="https://github.com/example",
            body="Look at this ghp_" + "x" * 20,
        )
        if path == "/issues/comments":
            return [dict(record, issue_url="https://api.github.com/issues/1")]
        if path == "/pulls/comments":
            return [
                dict(
                    record,
                    pull_request_url="https://api.github.com/pulls/2",
                    user={"login": "bob"},
                )
            ]
        if path == "/issues/events":
            return [
                dict(record, created_at=END, event="reopened", issue=dict(number=1))
            ]
        if path == "/actions/runs":
            return dict(
                workflow_runs=[
                    dict(record, name="CI", head_sha=sha, conclusion="success")
                    for sha in ("2", "wrong-sha")
                ]
            )
        if path == "/deployments":
            return [dict(id=7, created_at=START, environment="production", sha="2")]
        if path == "/deployments/7/statuses":
            return [
                dict(
                    url="https://api.github.com/status", created_at=END, state="failure"
                )
            ]
        raise AssertionError(path)


def test_supplemental_feeds_filter_dates_people_and_exact_commit(source):
    extra = context.collect_context(Feeds(), START)
    assert set(extra["coverage"].values()) == {"available"}
    assert "ghp_" not in json.dumps(extra) and "[redacted]" in json.dumps(extra)
    extra["records"].append(
        dict(extra["records"][0], at="2026-12-13T22:12:44Z", text="future change")
    )
    extra["records"].append(
        dict(extra["records"][0], at="2026-12-04T02:10:43Z", text="prior week")
    )
    r = delivery.sync(source[1], model=Model())
    for scope in ("all", "mine"):
        v = reports.project(r, scope=scope)
        rows = edition.items_for(v)
        facts = evidence.catalog(v, rows, extra)
        record = facts[next(row["number"] for row in rows if row["ids"] == ["p2"])]
        assert {x["kind"] for x in record["discussion"]} == (
            {"history", "conversation", "review"}
            if scope == "all"
            else {"history", "conversation"}
        )
        assert {x["state"] for x in record["delivery"]} == {"failure", "success"}
        assert len(record["delivery"]) == 2
        assert all(
            t not in json.dumps(record)
            for t in ("wrong-sha", "future change", "prior week")
        )


def test_optional_feed_absence_is_visible_and_does_not_abort_sync():
    class Partial(Feeds):
        def get(self, path, **query):
            if path == "/actions/runs":
                raise RuntimeError("missing permission")
            if path == "/issues/events":
                return [None]
            if path == "/issues/comments":
                return super().get(path, **query) * 100
            return super().get(path, **query)

    coverage = context.collect_context(Partial(), START)["coverage"]
    assert coverage["conversation"] == "limited"
    assert coverage["workflow"] == coverage["history"] == "unavailable"
    assert coverage["deployment"] == "available"


def test_mixed_group_cannot_inherit_one_pr_milestone(source):
    report = delivery.sync(source[1], model=Model())
    view = reports.project(report)
    assert view["milestones"][0]["merged"] == ["p2"]
    view["groups"] = [dict(view["groups"][0], ids=["p2", "p4"])]
    items = edition.items_for(view)
    item = next(i for i in items if i["ids"] == ["p2", "p4"])
    assert not item["milestones"]
    deps = Investigation(evidence.catalog(view, items, {}), {})
    n = item["number"]
    assert "plan" not in deps.records[n]
    deps.read("activity", [n])
    assert {c["url"] for c in deps.citations([f"A{n}"])} == {
        "https://example.com/pull/2",
        "https://example.com/pull/4",
    }


def test_skill_revision_invalidates_research_but_preserves_snapshot_copy(
    source, monkeypatch, tmp_path
):
    from shutil import copytree
    from whatshipped import history

    _, db = source
    snapshot = delivery.sync(db, model=Model())
    model = ResearchModel()
    copytree(evidence.SKILLS, tmp_path / "skills")
    monkeypatch.setattr(evidence, "SKILLS", tmp_path / "skills")
    original = reports.project(snapshot, db=db, editor=model.model)
    history.save(db, original)
    path = evidence.SKILLS / "evidence-verification" / "SKILL.md"
    path.write_text(path.read_text() + "\nInspect every linked review.\n")
    pending = reports.project(snapshot, db=db)
    assert pending["edition"]["pending"] and model.calls == 2
    updated = reports.project(snapshot, db=db, editor=model.model)
    assert (
        updated["edition"]["agent"]["skillVersion"]
        != original["edition"]["agent"]["skillVersion"]
    )
    assert model.calls == 4
    saved = history.saved(
        db, NAME, original["period"], "all", None, snapshot["version"]
    )
    assert saved["edition"] == original["edition"]


def test_report_budget_keeps_every_source_and_avoids_model_calls(source, monkeypatch):
    from whatshipped import report_agent

    _, db = source
    snapshot = delivery.sync(db, model=Model())
    model = ResearchModel()
    monkeypatch.setattr(report_agent, "BATCH_SIZE", 2)
    monkeypatch.setattr(report_agent, "MAX_BATCHES", 1)
    result = reports.project(snapshot, db=db, editor=model.model)
    assert not result["edition"]["ai"]
    assert "budget" in result["alerts"][-1]
    assert len(result["edition"]["items"]) == 4 and model.calls == 0
    monkeypatch.setattr(report_agent, "MAX_BATCHES", 2)
    ready = reports.project(snapshot, db=db, editor=model.model)
    assert ready["edition"]["ai"] and model.calls == 4
    assert [c["items"] for c in ready["edition"]["agent"]["trace"]] == [[1, 2], [3, 4]]
    assert all(i["citations"] for i in ready["edition"]["items"])


def test_only_item_disputed_keeps_source_without_an_ai_summary(client, monkeypatch):
    model = ResearchModel()
    monkeypatch.setattr(server, "DeepSeek", lambda: model.model)
    first = client.get("/api/report").json()
    args = dict(
        repo=NAME,
        period=first["period"],
        scope="contributor",
        contributor="bob",
        version=first["version"],
    )
    before = generate(client, args)
    target = before["edition"]["items"][0]["fingerprint"]
    correction = client.post(
        "/api/report/correction",
        headers=HEADERS,
        params=args,
        json=dict(fingerprint=target, reason="attribution"),
    )
    assert correction.status_code == 200
    args["version"] = correction.json()["version"]
    after = generate(client, args)
    assert model.calls == 2 and not after["edition"]["ai"] and not after["needsBrief"]
    assert after["edition"]["agent"]["excluded"] == 1
    assert (
        after["edition"]["items"][0]["sources"]
        == before["edition"]["items"][0]["sources"]
    )
    assert "Disputed" in after["edition"]["overview"]
