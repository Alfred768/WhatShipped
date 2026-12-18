"""A private, append-only history of complete reports and review decisions."""

import json
import os
import sqlite3
from pathlib import Path

from .source import clean, digest, utc
from . import evidence

ROOT = Path(__file__).resolve().parents[1]


def settings():
    return json.loads((ROOT / "objectives.json").read_text())


def state():
    return Path(os.environ.get("WS_HOME", ROOT / ".runtime" / "state")).resolve()


def database(home=None):
    path = Path(home or state())
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(path / "work.sqlite", timeout=20)
    db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS metadata(k TEXT PRIMARY KEY,v TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS inference(id TEXT PRIMARY KEY,response TEXT);
        CREATE TABLE IF NOT EXISTS receipts(id TEXT PRIMARY KEY,payload TEXT,at TEXT);
        CREATE TABLE IF NOT EXISTS objects(id TEXT PRIMARY KEY, payload TEXT);
        CREATE TABLE IF NOT EXISTS snapshots(id INTEGER PRIMARY KEY, repo TEXT, at TEXT, kind TEXT, payload TEXT);
        CREATE INDEX IF NOT EXISTS by_repo ON snapshots(repo,id);
        -- A pre-upgrade worker can still be running on another local port.
        -- Once a repo has branch coverage, never silently replace it with a
        -- legacy mainline-only sync. Existing snapshots remain readable.
        CREATE TRIGGER IF NOT EXISTS require_branch_coverage
        BEFORE INSERT ON snapshots
        WHEN NEW.kind='GitHub sync'
         AND json_extract(NEW.payload,'$.format')=3
         AND json_type(NEW.payload,'$.branchCommits') IS NULL
         AND (SELECT json_type(payload,'$.branchCommits') FROM snapshots
              WHERE repo=NEW.repo AND json_extract(payload,'$.format')=3
              ORDER BY id DESC LIMIT 1)='array'
        BEGIN
            SELECT RAISE(ABORT,'Restart the outdated sync worker for branch coverage');
        END;
        CREATE TABLE IF NOT EXISTS reviews(id INTEGER PRIMARY KEY, repo TEXT, link TEXT,
          action TEXT, reason TEXT, at TEXT, reviewer TEXT, snapshot INTEGER);
        CREATE TABLE IF NOT EXISTS matches(repo TEXT, pr INTEGER, revision TEXT, target TEXT,
          PRIMARY KEY(repo,pr,revision,target));
        CREATE TABLE IF NOT EXISTS report_copies(
            repo TEXT,period TEXT,scope TEXT,person TEXT,version INTEGER,
            payload TEXT NOT NULL,markdown TEXT NOT NULL,
            PRIMARY KEY(repo,period,scope,person,version));
        CREATE TABLE IF NOT EXISTS attempts(id INTEGER PRIMARY KEY, repo TEXT, at TEXT, result TEXT);
    """)
    return db


def get(db, k):
    row = db.execute("SELECT v FROM metadata WHERE k=?", (k,)).fetchone()
    return json.loads(row[0]) if row else None


def put(db, k, v):
    db.execute("INSERT OR REPLACE INTO metadata VALUES(?,?)", (k, json.dumps(v)))


def save_object(db, payload):
    identifier = digest(payload)
    with db:
        db.execute(
            "INSERT OR IGNORE INTO objects VALUES(?,?)",
            (identifier, json.dumps(payload)),
        )
    return identifier


def read_object(db, k):
    row = db.execute("SELECT payload FROM objects WHERE id=?", (k,)).fetchone()
    if not row:
        raise LookupError("Evidence unavailable")
    return json.loads(row[0])


def snapshot(db, repo, version=None):
    sql = "SELECT id,payload FROM snapshots WHERE repo=? AND json_extract(payload,'$.format')=3"
    row = db.execute(
        sql + (" AND id=?" if version is not None else " ORDER BY id DESC LIMIT 1"),
        (repo, version) if version is not None else (repo,),
    ).fetchone()
    if row:
        return {**json.loads(row[1]), "version": row[0]}


def history(db, repo):
    return [
        dict(id=i, at=t, kind=k)
        for i, t, k in db.execute(
            "SELECT id,at,kind FROM snapshots WHERE repo=? AND json_extract(payload,'$.format')=3 ORDER BY id DESC LIMIT 30",
            (repo,),
        )
    ]


def repositories(db):
    return get(db, "repos") or [settings()["project"]]


def link_key(repo, p, target, obj, suggested):
    return digest(
        [
            repo,
            p["id"],
            p["head"],
            p["result"],
            target,
            obj.get("title", obj.get("name")),
            obj.get("criterion"),
            p["title"],
            p["body"],
            suggested,
        ]
    )


def publish(db, report, kind):
    repo = report["repo"]
    actions = {
        link: (vote, note, at)
        for link, vote, note, at in db.execute(
            "SELECT link,action,reason,at FROM reviews WHERE repo=? ORDER BY id",
            (repo,),
        )
    }
    issues = {i["number"]: i for i in report["issues"]}
    # Read inside the publication transaction. A concurrent sync must keep
    # local decisions but never send private plan text to the summarizer.
    report["localMilestones"] = get(db, "milestones/" + repo) or []
    report["corrections"] = get(db, "corrections/" + repo) or {}
    goals = {
        m["id"]: m for m in report["goal"]["milestones"] + report["localMilestones"]
    }
    manual = {}
    for pr, revision, target in db.execute(
        "SELECT pr,revision,target FROM matches WHERE repo=?", (repo,)
    ):
        manual.setdefault((pr, revision), set()).add(target)
    for p in report["prs"]:
        hint = report["suggestions"].get(p["id"], {})
        candidates = {f"#{n}" for n in p["issues"]} | set(p["goals"])
        if hint:
            candidates.add(hint["target"])
        options = manual.get((p["number"], p["head"]), set()) - candidates
        options.intersection_update(set(goals) | {f"#{n}" for n in issues})
        candidates.update(options)
        links = []
        for target in sorted(candidates):
            suggested = target == hint.get("target")
            obj = issues[int(target[1:])] if target.startswith("#") else goals[target]
            key = link_key(repo, p, target, obj, suggested)
            if target in options:
                key = digest([key, "manual"])
            action, note, at = actions.get(key, ("undo", "", None))
            if target in options and action == "undo":
                continue
            links.append(
                dict(
                    key=key,
                    target=target,
                    reason="Manually linked in WhatShipped"
                    if target in options
                    else hint["reason"]
                    if suggested
                    else (
                        "GitHub issue reference"
                        if target.startswith("#")
                        else "Milestone or goal reference"
                    ),
                    suggested=suggested,
                    decision=action
                    if action != "undo"
                    else ("suggested" if suggested else "linked"),
                    reviewedAt=at,
                    note=note,
                )
            )
        p["links"] = links
    report.pop("version", None)
    return db.execute(
        "INSERT INTO snapshots(repo,at,kind,payload) VALUES(?,?,?,?)",
        (repo, utc(), kind, json.dumps(report)),
    ).lastrowid


def correct(db, view, fingerprint, reason, note):
    """Hold a claim for one selection. Original source dates and credits are immutable."""
    repo = view["repo"]
    with db:
        db.execute("BEGIN IMMEDIATE")
        report = snapshot(db, repo)
        if not report or report["version"] != view["version"]:
            raise LookupError
        key = "corrections/" + repo
        decisions = get(db, key) or {}
        selected = decisions.setdefault(evidence.selection(view), {})
        if reason == "undo":
            if not selected.pop(fingerprint, None):
                raise LookupError
        else:
            selected[fingerprint] = reason
        # Free text stays local, outside the model prompt and the exported copy.
        put(db, key, decisions)
        put(
            db,
            f"correction-log/{view['version']}",
            dict(
                fingerprint=fingerprint,
                reason=reason,
                note=note,
                at=utc(),
                selection=evidence.selection(view),
            ),
        )
        return publish(db, report, "Report correction · " + reason)


def match(db, repo, version, number, target):
    """Add a reviewable local link, leaving the GitHub source unchanged."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        report = snapshot(db, repo)
        if not report or report["version"] != version:
            raise LookupError
        p = next((x for x in report["prs"] if x["number"] == number), None)
        targets = {f"#{i['number']}": i for i in report["issues"]}
        targets.update(
            {
                m["id"]: m
                for m in report["goal"]["milestones"]
                + report.get("localMilestones", [])
            }
        )
        if (
            not p
            or target not in targets
            or any(l["target"] == target for l in p["links"])
        ):
            raise LookupError
        obj = targets[target]
        confirm_match(db, report, p, obj, target)
        return publish(db, report, "Review · manual link")


def review(db, repo, version, link, action, reason):
    with db:
        db.execute("BEGIN IMMEDIATE")
        report = snapshot(db, repo)
        if not report or report["version"] != version:
            raise LookupError
        item = next(
            (l for p in report["prs"] for l in p["links"] if l["key"] == link), None
        )
        if not item or action not in ("confirm", "reject", "undo"):
            raise LookupError
        if item["decision"] == action:
            return version
        db.execute(
            "INSERT INTO reviews(repo,link,action,reason,at,reviewer,snapshot) VALUES(?,?,?,?,?,?,?)",
            (
                repo,
                link,
                action,
                reason,
                utc(),
                report["viewer"] or "local reviewer",
                version,
            ),
        )
        return publish(db, report, "Review · " + action)


def confirm_match(db, report, p, obj, target):
    repo, version = report["repo"], report["version"]
    db.execute(
        "INSERT OR IGNORE INTO matches VALUES(?,?,?,?)",
        (repo, p["number"], p["head"], target),
    )
    key = digest([link_key(repo, p, target, obj, False), "manual"])
    db.execute(
        "INSERT INTO reviews(repo,link,action,reason,at,reviewer,snapshot) VALUES(?,?,?,?,?,?,?)",
        (
            repo,
            key,
            "confirm",
            "Manually linked",
            utc(),
            report["viewer"] or "local reviewer",
            version,
        ),
    )


def local_milestone(
    db, repo, version, *, name="", criterion="", evidence=(), remove=None
):
    """Edit a repository-local plan, keeping every previous snapshot intact."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        report = snapshot(db, repo)
        if not report or report["version"] != version:
            raise LookupError
        key = "milestones/" + repo
        items = get(db, key) or []
        if remove is not None:
            kept = [m for m in items if m["id"] != remove]
            if len(kept) == len(items):
                raise LookupError
            put(db, key, kept)
            return publish(db, report, "Removed local milestone")

        title = clean(" ".join(name.split()), 140)
        criterion = clean(" ".join(criterion.split()), 360)
        if not title or not criterion:
            raise ValueError("Enter a milestone name and acceptance criterion.")
        if any(
            m["name"].casefold() == title.casefold()
            for m in items + report["goal"]["milestones"]
        ):
            raise ValueError("This milestone name is already in use.")
        selected = set(evidence)
        eligible = {
            e["id"] for e in report["events"] if e["kind"] in ("merged", "direct")
        }
        if not selected.issubset(eligible):
            raise ValueError("Select changes from the current repository snapshot.")
        # A colon cannot occur in a repository-defined milestone ID.
        target = f"local:{version}"
        milestone = {
            "id": target,
            "name": title,
            "criterion": criterion,
            "source": "",
            "state": "local",
            "direct": sorted(k for k in selected if k.startswith("c")),
        }
        put(db, key, items + [milestone])
        for p in report["prs"]:
            if p["id"] in selected:
                confirm_match(db, report, p, milestone, target)
        return publish(db, report, "Created local milestone")
