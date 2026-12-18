"""Calendar navigation and immutable editions in an account's own database."""

import json
from collections import Counter
from datetime import date

from . import edition, reports, store, evidence
from .delivery import local, monday
from .periods import span
from .source import digest


def save(db, view):
    """Freeze presentation and export together. Votes live outside both copies."""
    if view["alerts"] or view["needsBrief"] or view["edition"]["pending"]:
        return
    who = view["contributor"] or ""
    identity = (
        view["repo"],
        view["period"],
        evidence.partition(view["scope"], view.get("audience")),
        who,
        view["version"],
    )
    data = dict(view, edition=dict(view["edition"], feedback=None))
    with db:
        db.execute(
            """INSERT OR IGNORE INTO report_copies
            (repo,period,scope,person,version,payload,markdown) VALUES (?,?,?,?,?,?,?)""",
            (*identity, json.dumps(data), reports.markdown(data)),
        )


def saved(
    db, repo, period, scope, contributor, version, *, export=False, audience=None
):
    if (
        not period
        or not version
        or (scope == "contributor") != (contributor is not None)
    ):
        return None
    row = db.execute(
        """SELECT payload,markdown FROM report_copies
        WHERE repo=? AND period=? AND scope=? AND person=? AND version=?""",
        (repo, period, evidence.partition(scope, audience), contributor or "", version),
    ).fetchone()
    if not row:
        return None
    if export:
        return row[1]
    view = json.loads(row[0])
    rating = edition.feedback_key(repo, period, scope, contributor, version, audience)
    view["edition"]["feedback"] = store.get(db, rating)
    return view


def records(db, repo):
    for version, at, kind, payload in db.execute(
        "SELECT id,at,kind,payload FROM snapshots WHERE repo=? ORDER BY id DESC",
        (repo,),
    ):
        record = json.loads(payload)
        if record.get("format") == 3:
            yield dict(record, version=version), at, kind


def calendar_rows(db, repo, scope, contributor, audience=None):
    """List a single row per active period, even across overlapping sync windows."""
    saved_rows = {
        k: v
        for k, v in db.execute(
            """SELECT period,max(version) FROM report_copies
         WHERE repo=? AND scope=? AND person=? GROUP BY period""",
            (repo, evidence.partition(scope, audience), contributor or ""),
        )
    }
    rows = {}
    current = None
    for r, at, _ in records(db, repo):
        if current is None:
            current = r["version"]
        subject = r["viewer"] if scope == "mine" else contributor
        today = str(local(r["asOf"], r["zone"]))
        events = [
            e
            for e in r["events"] + list(reports.participation(r))
            if e["kind"] != "branch"
            and (subject is None or e["author"] == subject)
            and r["start"] <= e["day"] <= today
        ]
        days = Counter(e["day"] for e in events)
        periods = Counter()
        for day, n in days.items():
            periods["daily-" + day] = n
            periods["weekly-" + monday(date.fromisoformat(day))] += n
        if r["version"] == current:
            periods.setdefault("daily-" + today, 0)
            periods.setdefault("weekly-" + monday(date.fromisoformat(today)), 0)
        for period, version in saved_rows.items():
            if version == r["version"]:
                periods.setdefault(period, 0)
        for period, total in periods.items():
            if period not in rows:
                rows[period] = dict(
                    period=period,
                    span=span(period),
                    events=total,
                    version=r["version"],
                    current=r["version"] == current,
                    saved=saved_rows.get(period) == r["version"],
                    at=at,
                )
    return sorted(
        rows.values(), key=lambda x: x["period"].split("-", 1)[1], reverse=True
    )


def versions(db, repo, period, scope, contributor, audience=None):
    """Collapse adjacent identical syncs, but preserve reversions and saved prose."""
    rows = []
    previous = None
    for r, at, kind in records(db, repo):
        try:
            frozen = saved(
                db, repo, period, scope, contributor, r["version"], audience=audience
            )
            view = frozen or reports.project(
                r, period, scope, contributor, db=db, audience=audience
            )
        except (ValueError, OverflowError):
            continue
        signature = digest(
            [
                view[k]
                for k in (
                    "events",
                    "milestones",
                    "issues",
                    "goal",
                    "branchWork",
                    "openIds",
                    "stats",
                    "summary",
                    "technicalContributions",
                    "branch",
                )
            ]
            + [view["edition"][k] for k in ("items", "overview", "closing")]
            + [
                [(p["id"], p["title"], p["state"], p["links"]) for p in view["prs"]],
                view["sync"]["branchGaps"],
                view["sync"]["branchCoverage"],
            ]
        )
        row = dict(
            version=r["version"],
            at=at,
            kind=kind,
            saved=bool(frozen),
            events=view["edition"]["events"],
            merged=view["stats"]["merged"],
        )
        if signature == previous:
            if frozen and not rows[-1]["saved"]:
                rows[-1] = row
            continue
        rows.append(row)
        previous = signature
    return rows
