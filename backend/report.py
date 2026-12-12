"""Snapshots, milestone evidence and corrections for a single local reviewer."""
import json
from datetime import date, timedelta
from uuid import uuid4
from .analysis import analyze
from .history import STATE, collect, now, window


def assessment(goal, before, changes, checks, revision):
    has_changes = any(x["goal"]==goal["id"] and x["clips"] for x in changes)
    scope = bool(before and before["criterion"]!=goal["criterion"])
    result = checks.get("results",{}).get(goal["check"]) if checks.get("sha")==revision else None
    if result=="passed":
        status, reason="Check passed","The named check passed on the selected revision."
    elif result=="failed":
        status,reason="Needs attention","The current check failed. Inspect the run before calling this a regression."
    elif has_changes:
        status,reason="Needs attention","Related code is present. A matching test run is missing."
    else:
        status,reason="No new evidence","No matching evidence in this period."
    if scope:
        delta="Scope changed"
    elif not before:
        delta="First snapshot"
    elif has_changes and result=="passed":
        delta="Progress made"
    else:
        delta="No measured change"
    return {**goal,"status":status,"reason":reason,"delta":delta,"result":result}


def build(db, start=None, end=None, refresh=False):
    if not start and not end:
        start,end=window()
    if not start or not end or not 0 <= (date.fromisoformat(end)-date.fromisoformat(start)).days < 31:
        raise ValueError("Select a period of 1 to 31 days.")
    snap=collect(db,start,end,refresh)
    info=analyze(db,snap)
    record=STATE/"checks.json"
    checks=json.loads(record.read_text()) if record.exists() else {}
    if checks.get("sha")!=snap["head"] or checks.get("at","")[:10]>end:
        checks={}
    previous={g["id"]:g for g in snap.pop("previous")}
    snap["goals"]=[assessment(g,previous.get(g["id"]),snap["changes"],checks,snap["head"])
                   for g in snap["goals"]]
    if snap["missing"]:
        info["warnings"].append("GitHub metadata is incomplete. Local source excerpts remain available.")
    report=dict(**snap,**info,id=uuid4().hex,created=now(),checks=checks)
    db.execute("INSERT INTO reports VALUES(?,?,?)",(report["id"],report["created"],json.dumps(report)))
    db.commit()
    return attach(db,report)


def attach(db,report):
    keys={c["key"] for c in report["cards"] if c["candidate"]}
    decisions={k:v for k,v in db.execute("SELECT key,action FROM decisions") if k in keys}
    return {**report,"decisions":decisions}


def get(db,report_id=None):
    row=(db.execute("SELECT payload FROM reports WHERE id=?",(report_id,)) if report_id else
         db.execute("SELECT payload FROM reports ORDER BY rowid DESC LIMIT 1")).fetchone()
    if not row:
        raise KeyError("Unknown report")
    return attach(db,json.loads(row[0]))


def review(db,report_id,key,action):
    if action not in ("confirm","reject","undo"):
        raise ValueError("Invalid review action")
    # Reserve a write lock before comparing the previous decision.
    with db:
        db.execute("BEGIN IMMEDIATE")
        report=get(db,report_id)
        if not any(c["key"]==key and c["candidate"] for c in report["cards"]):
            raise KeyError("Unknown suggestion")
        if report["decisions"].get(key,"undo")!=action:
            when=now()
            if action=="undo":
                db.execute("DELETE FROM decisions WHERE key=?",(key,))
            else:
                db.execute("INSERT OR REPLACE INTO decisions VALUES(?,?,?)",(key,action,when))
            db.execute("INSERT INTO reviews VALUES(?,?,?)",(key,action,when))
    return attach(db,report)

