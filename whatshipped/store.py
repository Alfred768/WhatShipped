"""Private, single-repository state. The Progress database stays upstream-owned."""
import json
import os
import sqlite3
from pathlib import Path
from .source import utc, digest

ROOT=Path(__file__).resolve().parents[1]


def settings():
    return json.loads((ROOT/"objectives.json").read_text())


def state():
    return Path(os.environ.get("WS_HOME",ROOT/".runtime"/"state")).resolve()


def database(home=None):
    path=Path(home or state())
    path.mkdir(mode=0o700,parents=True,exist_ok=True)
    db=sqlite3.connect(path/"work.sqlite",timeout=20)
    db.executescript("""
      PRAGMA journal_mode=WAL;
      CREATE TABLE IF NOT EXISTS metadata(k TEXT PRIMARY KEY, v TEXT NOT NULL);
      CREATE TABLE IF NOT EXISTS contributions(repo TEXT, n INTEGER, sha TEXT, updated TEXT, payload TEXT,
                                                PRIMARY KEY(repo,n));
      CREATE TABLE IF NOT EXISTS inference(id TEXT PRIMARY KEY,response TEXT);
      CREATE TABLE IF NOT EXISTS decisions(k TEXT PRIMARY KEY, result TEXT, user TEXT, at TEXT);
      CREATE TABLE IF NOT EXISTS feedback(k TEXT,result TEXT,user TEXT,at TEXT);
      CREATE TABLE IF NOT EXISTS reports(period TEXT PRIMARY KEY, hash TEXT, raw TEXT, progress_id INTEGER);
      CREATE TABLE IF NOT EXISTS versions(id INTEGER PRIMARY KEY,period TEXT,hash TEXT,payload TEXT,at TEXT);
      CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY, started TEXT, finished TEXT, result TEXT);
    """)
    return db


def get(db,k):
    row=db.execute("SELECT v FROM metadata WHERE k=?",(k,)).fetchone()
    return json.loads(row[0]) if row else None


def put(db,k,v):
    db.execute("INSERT OR REPLACE INTO metadata VALUES(?,?)",(k,json.dumps(v)))


def ingest(db,github,refresh=False):
    from .source import cutoff
    from .model import migrate_line_ids
    cfg=github.config
    repo=cfg["project"]
    key="checkpoint:"+repo+":"+cfg["branch"]
    started=utc()
    known={n:(sha,t) for n,sha,t in db.execute(
        "SELECT n,sha,updated FROM contributions WHERE repo=?",(repo,))}
    # One bounded reindex for installations that predate patch indexing.
    migration = "patch-index-v1:" + repo + ":" + cfg["branch"]
    if known and not get(db, migration):
        refresh = True
    # Finish all API pages before advancing the cursor. An interrupted sync is replayable.
    updates=list(github.changes(cutoff(get(db,key),refresh=refresh),known,refresh))
    with db:
        for pr in updates:
            row = db.execute("SELECT payload FROM contributions WHERE repo=? AND n=? AND sha=?",
                             (repo,pr["number"],pr["sha"])).fetchone()
            if row:
                previous = json.loads(row[0])
                if previous.get("document") and "document" not in pr:
                    pr["document"] = previous["document"]
                if "patch_index" not in previous:
                    migrate_line_ids(db, previous, pr)
            db.execute("INSERT OR REPLACE INTO contributions VALUES(?,?,?,?,?)",
                       (repo,pr["number"],pr["sha"],pr["updated"],json.dumps(pr)))
        put(db,key,started)
        put(db,migration,True)
    return len(updates)


def save_report(db,period,payload):
    rev=digest(payload)
    serialized=json.dumps(payload)
    with db:
        if db.execute("SELECT 1 FROM reports WHERE period=? AND hash=?",(period,rev)).fetchone():
            return
        db.execute("INSERT INTO versions(period,hash,payload,at) VALUES(?,?,?,?)",
                   (period,rev,serialized,utc()))
        db.execute("""INSERT INTO reports(period,hash,raw) VALUES(?,?,?)
                   ON CONFLICT(period) DO UPDATE SET hash=excluded.hash,raw=excluded.raw""",
                   (period,rev,serialized))


def report(db,period):
    row=db.execute("SELECT raw FROM reports WHERE period=?",(period,)).fetchone()
    if not row:
        raise LookupError("Unknown report")
    return json.loads(row[0])


def record_vote(db,period,key,result,user):
    if result not in ("confirm","reject","undo"):
        raise ValueError("Invalid action")
    with db:
        db.execute("BEGIN IMMEDIATE")
        data=report(db,period)
        if not any(c["key"]==key and c["proposal"] for c in data["cards"]):
            raise LookupError("Suggestion has changed")
        prior=db.execute("SELECT result FROM decisions WHERE k=?",(key,)).fetchone()
        if (prior[0] if prior else "undo")==result:
            return
        event=key,result,user,utc()
        db.execute("INSERT INTO feedback VALUES(?,?,?,?)",event)
        db.execute("INSERT OR REPLACE INTO decisions VALUES(?,?,?,?)",event)
