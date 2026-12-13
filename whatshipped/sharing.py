"""Opt-in, read-only Markdown copies between accounts on this installation."""

import secrets
import sqlite3
from contextlib import closing, contextmanager

from fastapi import HTTPException
from pydantic import BaseModel, Field

from . import auth, store
from .source import utc


class Share(BaseModel):
    login: str = Field(pattern=r"^[A-Za-z0-9-]{1,39}$")
    preview: str = Field(min_length=1, max_length=2000000)


@contextmanager
def library():
    home = store.state()
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(home / "shared.sqlite", timeout=15)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS copies(
            id TEXT PRIMARY KEY,owner INTEGER,sender TEXT,recipient INTEGER,
            handle TEXT,repo TEXT,period TEXT,scope TEXT,version INTEGER,
            at TEXT,body TEXT NOT NULL,
            UNIQUE(owner,recipient,repo,period,scope,version))""")
        yield db


def publish(account, choice, repo, period, scope, version):
    try:
        user = auth.github(auth.API + "/users/" + choice.login, token=account.token)
        uid, handle = user["id"], user["login"]
        if (
            type(uid) is not int
            or uid <= 0
            or handle.casefold() != choice.login.casefold()
        ):
            raise ValueError
    except (auth.ProviderError, KeyError, TypeError, AttributeError, ValueError):
        raise HTTPException(422, "Could not verify that GitHub account.") from None
    if uid == account.id:
        raise HTTPException(422, "Choose another GitHub account.")
    with library() as db:
        db.execute(
            """INSERT OR IGNORE INTO copies VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
            (
                secrets.token_urlsafe(18),
                account.id,
                account.login,
                uid,
                handle,
                repo,
                period,
                scope,
                version,
                utc(),
                choice.preview,
            ),
        )
    return dict(recipient=handle)


def index(account):
    with library() as db:
        return [
            dict(
                id=k,
                sent=account.id == owner,
                sender=sender,
                recipient=handle,
                repo=repo,
                period=period,
                scope=scope,
                version=version,
                at=at,
            )
            for k, owner, sender, handle, repo, period, scope, version, at in db.execute(
                """SELECT id,owner,sender,handle,repo,period,scope,version,at FROM copies
              WHERE owner=? OR recipient=? ORDER BY at DESC""",
                (account.id, account.id),
            )
        ]


def read(account, k):
    with library() as db:
        row = db.execute(
            "SELECT body FROM copies WHERE id=? AND (owner=? OR recipient=?)",
            (k, account.id, account.id),
        ).fetchone()
        if not row:
            raise HTTPException(404, "This shared copy is unavailable.")
        return row[0]


def revoke(account, k):
    with library() as db:
        if not db.execute(
            "DELETE FROM copies WHERE id=? AND owner=?", (k, account.id)
        ).rowcount:
            raise HTTPException(404, "This shared copy is unavailable.")
    return {"revoked": True}
