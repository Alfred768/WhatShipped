"""Local-only HTTP API and single-writer sync worker."""

import asyncio
import logging
import os
import threading
import time
from contextlib import asynccontextmanager, closing
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import delivery, store
from .model import DeepSeek
from .reports import markdown, project
from .repository import identify, repo_name
from .source import clean, utc

WEB = store.ROOT / "web" / "dist"
INTERVAL = 15 * 60


class Vote(BaseModel):
    key: str = Field(pattern="^[0-9a-f]{64}$")
    version: int
    action: Literal["confirm", "reject", "undo"]
    reason: str = Field(default="", max_length=250)


class Match(BaseModel):
    pr: int = Field(gt=0)
    target: str = Field(
        pattern=r"^(?:#[1-9][0-9]{0,9}|local:[1-9][0-9]*|[A-Za-z0-9_-]{1,32})$"
    )
    version: int


class SnapshotVersion(BaseModel):
    version: int


class LocalMilestone(SnapshotVersion):
    name: str = Field(min_length=1, max_length=140)
    criterion: str = Field(min_length=1, max_length=360)
    evidence: list[str] = Field(default_factory=list, max_length=500)


class Worker:
    def __init__(self, cfg):
        self.cfg = cfg
        self.guard = threading.Lock()
        self.phase = "Idle"
        self.error = None
        self.next = time.monotonic() + INTERVAL

    def step(self, phase):
        self.phase = phase

    def start(self, full=False):
        if not self.guard.acquire(blocking=False):
            return False
        self.phase = "Connecting to GitHub"
        self.error = None
        threading.Thread(target=self.job, args=(full,), daemon=True).start()
        return True

    def job(self, full):
        try:
            with closing(store.database()) as db:
                delivery.sync(db, self.cfg, self.step, full)
        except Exception as exc:
            self.error = (
                str(exc)[:160]
                if type(exc) == RuntimeError
                and str(exc).startswith(("Git ", "GitHub ", "Branch moved"))
                else "Sync stopped · " + type(exc).__name__
            )
            logging.warning("%s", self.error)
            with closing(store.database()) as db, db:
                db.execute(
                    "INSERT INTO attempts(repo,at,result) VALUES(?,?,?)",
                    (self.cfg["project"], utc(), self.error),
                )
        finally:
            self.next = time.monotonic() + INTERVAL
            self.phase = "Idle"
            self.guard.release()


class Connection(BaseModel):
    name: str = Field(min_length=3, max_length=160)


def create(start_sync=True):
    cfg = store.settings()
    default = cfg["project"]
    workers = {}
    lock = threading.Lock()

    def worker(name):
        with lock:
            if name not in workers:
                with closing(store.database()) as db:
                    if name not in store.repositories(db):
                        raise HTTPException(404, "Select a connected repository")
                workers[name] = Worker(dict(cfg, project=name))
            return workers[name]

    @asynccontextmanager
    async def lifespan(app):
        async def poll():
            while True:
                await asyncio.sleep(10)
                for w in list(workers.values()):
                    if time.monotonic() >= w.next:
                        w.start()

        if start_sync:
            with closing(store.database()) as db:
                names = store.repositories(db)
            for name in names:
                worker(name).start()
        task = asyncio.create_task(poll()) if start_sync else None
        try:
            yield
        finally:
            if task:
                task.cancel()

    app = FastAPI(title="WhatShipped", lifespan=lifespan, docs_url=None, redoc_url=None)

    @app.middleware("http")
    async def local(request: Request, call_next):
        host = request.headers.get("host", "")
        allowed = {"127.0.0.1:8787", "localhost:8787"}
        if host not in allowed or (
            request.method != "GET"
            and (
                request.headers.get("origin") != "http://" + host
                or request.headers.get("x-whatshipped") != "1"
            )
        ):
            return JSONResponse({"detail": "Local dashboard only"}, 403)
        resp = await call_next(request)
        resp.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Frame-Options": "DENY",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'self'; object-src 'none'; frame-ancestors 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; base-uri 'none'",
            }
        )
        return resp

    @app.get("/api/repositories")
    def repository_list():
        with closing(store.database()) as db:
            rows = []
            for name in store.repositories(db):
                w = worker(name)
                r = store.snapshot(db, name)
                rows.append(
                    dict(
                        repo=name,
                        busy=w.guard.locked(),
                        error=w.error,
                        finished=r["finished"] if r else None,
                        prs=len(r["prs"]) if r else 0,
                        commits=len(r["mainline"]) if r else 0,
                    )
                )
            return rows

    @app.post("/api/repositories")
    def connect(spec: Connection):
        try:
            name = identify(repo_name(spec.name))["full_name"]
        except ValueError as e:
            raise HTTPException(422, str(e)) from None
        except RuntimeError:
            raise HTTPException(
                422, "Cannot access a public GitHub repository with that name."
            ) from None
        with closing(store.database()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            names = store.repositories(db)
            if name not in names:
                store.put(db, "repos", names + [name])
        worker(name).start()
        return dict(repo=name)

    @app.get("/api/status")
    def status(repo: str = default):
        w = worker(repo)
        with closing(store.database()) as db:
            history = store.history(db, repo)
            names = store.repositories(db)
        return dict(
            repo=repo,
            repos=names,
            phase=w.phase,
            error=w.error,
            busy=w.guard.locked(),
            history=history,
            configured=bool(DeepSeek().key),
            interval=INTERVAL,
            version=history[0]["id"] if history else 0,
        )

    @app.get("/api/report")
    def report(
        repo: str = default,
        period: str | None = None,
        scope: Literal["all", "mine"] = "all",
        version: int | None = None,
    ):
        worker(repo)
        with closing(store.database()) as db:
            r = store.snapshot(db, repo, version)
        if not r:
            raise HTTPException(404, "Snapshot unavailable")
        try:
            return project(r, period, scope)
        except (ValueError, OverflowError):
            raise HTTPException(422, "This scope or date is unavailable.") from None

    @app.get("/api/export", response_class=PlainTextResponse)
    def export(
        repo: str = default,
        period: str | None = None,
        scope: Literal["all", "mine"] = "all",
        version: int | None = None,
    ):
        return markdown(report(repo, period, scope, version))

    @app.post("/api/sync", status_code=202)
    def sync(repo: str = default, full: bool = False):
        return {"started": worker(repo).start(full)}

    def edit_plan(repo, version, **options):
        worker(repo)
        try:
            with closing(store.database()) as db:
                return {"version": store.local_milestone(db, repo, version, **options)}
        except LookupError:
            raise HTTPException(
                409, "The plan changed. Reopen the latest report."
            ) from None
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None

    @app.post("/api/milestones")
    def add_milestone(draft: LocalMilestone, repo: str = default):
        return edit_plan(
            repo,
            draft.version,
            name=draft.name,
            criterion=draft.criterion,
            evidence=draft.evidence,
        )

    @app.post("/api/milestones/{target}/remove")
    def remove_milestone(target: str, ref: SnapshotVersion, repo: str = default):
        return edit_plan(repo, ref.version, remove=target)

    @app.post("/api/match")
    def match(choice: Match, repo: str = default):
        worker(repo)
        try:
            with closing(store.database()) as db:
                return {
                    "version": store.match(
                        db, repo, choice.version, choice.pr, choice.target
                    )
                }
        except LookupError:
            raise HTTPException(
                409, "Open the latest PR and select an available target."
            ) from None

    @app.post("/api/review")
    def review(vote: Vote, repo: str = default):
        worker(repo)
        try:
            with closing(store.database()) as db:
                v = store.review(
                    db, repo, vote.version, vote.key, vote.action, clean(vote.reason)
                )
        except LookupError:
            raise HTTPException(
                409, "Report changed. Open the latest evidence and retry."
            ) from None
        return {"version": v}

    if (WEB / "assets").exists():
        app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

    @app.get("/")
    @app.get("/reports")
    def dashboard():
        return FileResponse(WEB / "index.html")

    return app


if __name__ == "__main__":
    import uvicorn

    os.umask(0o077)
    uvicorn.run(create(), host="127.0.0.1", port=8787, access_log=False)
