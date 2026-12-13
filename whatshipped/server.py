"""Local-only HTTP API and single-writer sync worker."""

import asyncio
import logging
import os
import socket
import threading
import time
from contextlib import asynccontextmanager, closing, nullcontext
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import (
    FileResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
)
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import delivery, edition, store
from .auth import Account, GitHubLogin
from .model import DeepSeek
from .reports import markdown, project
from .repository import identify, repo_name
from .source import GitHub, clean, utc

WEB = store.ROOT / "web" / "dist" / "signed-in"
INTERVAL = 15 * 60
Scope = Literal["all", "mine", "contributor"]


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


class ReportFeedback(BaseModel):
    useful: bool | None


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
        self.brief_lock = threading.Lock()
        self.phase = "Idle"
        self.error = None
        self.next = time.monotonic() + INTERVAL

    def step(self, phase):
        self.phase = phase

    def start(self, account: Account, full=False):
        if not self.guard.acquire(blocking=False):
            return False
        self.phase = "Connecting to GitHub"
        self.error = None
        threading.Thread(target=self.job, args=(account, full), daemon=True).start()
        return True

    def job(self, account, full):
        try:
            with closing(store.database(account.home)) as db:
                delivery.sync(db, self.cfg, self.step, full, account=account)
        except Exception as exc:
            self.error = (
                str(exc)[:160]
                if type(exc) == RuntimeError
                and str(exc).startswith(("Git ", "GitHub ", "Branch moved"))
                else "Sync stopped · " + type(exc).__name__
            )
            logging.warning("%s", self.error)
            with closing(store.database(account.home)) as db, db:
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


def create(start_sync=True, *, port=8787):
    auth = GitHubLogin(port)
    cfg = store.settings()
    default = cfg["project"]
    workers = {}
    lock = threading.Lock()

    def worker(account, name):
        key = (account.id, name)
        with lock:
            if key not in workers:
                with closing(store.database(account.home)) as db:
                    if name not in store.repositories(db):
                        raise HTTPException(404, "Select a connected repository")
                workers[key] = Worker(dict(cfg, project=name))
            return workers[key]

    def on_login(account):
        if start_sync:
            with closing(store.database(account.home)) as db:
                names = store.repositories(db)
            for name in names:
                worker(account, name).start(account)

    @asynccontextmanager
    async def lifespan(app):
        async def poll():
            while True:
                await asyncio.sleep(10)
                active = auth.active()
                with lock:
                    current = list(workers.items())
                for key, w in current:
                    user = active.get(key[0])
                    if user and time.monotonic() >= w.next:
                        w.start(user)

        task = asyncio.create_task(poll()) if start_sync else None
        try:
            yield
        finally:
            if task:
                task.cancel()

    app = FastAPI(
        title="WhatShipped",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    auth.routes(app, on_login)
    app.state.auth = auth

    @app.middleware("http")
    async def local(request: Request, call_next):
        host = request.headers.get("host", "")
        allowed = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if (
            host == f"localhost:{port}"
            and request.method == "GET"
            and request.url.path in ("/", "/reports")
        ):
            return RedirectResponse(auth.origin + "/reports", 307)
        if host not in allowed or (
            request.method != "GET"
            and (
                request.headers.get("origin") != "http://" + host
                or request.headers.get("x-whatshipped") != "1"
            )
        ):
            return JSONResponse({"detail": "Local dashboard only"}, 403)
        path = request.url.path
        if path.startswith("/api/") and path not in {
            "/api/session",
            "/api/auth/start",
            "/api/auth/register",
            "/api/auth/logout",
        }:
            account = auth.current(request)
            if account is None or request.headers.get(
                "x-ws-account", str(account.id)
            ) != str(account.id):
                return JSONResponse(
                    {"detail": "Sign in with GitHub."},
                    401,
                    headers={"Cache-Control": "no-store"},
                )
            request.state.account = account
        resp = await call_next(request)
        resp.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Frame-Options": "DENY",
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'self'; object-src 'none'; frame-ancestors 'none'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; base-uri 'none'; form-action 'self' https://github.com",
            }
        )
        return resp

    @app.get("/api/repositories")
    def repository_list(request: Request):
        account = request.state.account
        with closing(store.database(account.home)) as db:
            rows = []
            for name in store.repositories(db):
                w = worker(account, name)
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
    def connect(request: Request, spec: Connection):
        account = request.state.account
        try:
            name = repo_name(spec.name)
            name = identify(name, GitHub(dict(cfg, project=name), token=account.token))[
                "full_name"
            ]
        except ValueError as e:
            raise HTTPException(422, str(e)) from None
        except RuntimeError:
            raise HTTPException(
                422, "Cannot access a public GitHub repository with that name."
            ) from None
        with closing(store.database(account.home)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            names = store.repositories(db)
            if name not in names:
                store.put(db, "repos", names + [name])
        worker(account, name).start(account)
        return dict(repo=name)

    @app.get("/api/status")
    def status(request: Request, repo: str = default):
        account = request.state.account
        w = worker(account, repo)
        with closing(store.database(account.home)) as db:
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
    @app.post("/api/report")
    def report(
        request: Request,
        repo: str = default,
        period: str | None = None,
        scope: Scope = "all",
        version: int | None = None,
        contributor: str | None = None,
        editorial: bool = False,
    ):
        account = request.state.account
        w = worker(account, repo)
        generate = request.method == "POST"
        if generate and (
            (scope == "all" and not editorial) or not version or not period
        ):
            raise HTTPException(422, "Select a contributor, snapshot and period.")
        with closing(store.database(account.home)) as db:
            r = store.snapshot(db, repo, version)
            if not r:
                raise HTTPException(404, "Snapshot unavailable")
            try:
                with w.brief_lock if generate else nullcontext():
                    model = DeepSeek() if generate else None
                    return project(
                        r,
                        period,
                        scope,
                        contributor,
                        db=db,
                        model=model,
                        editor=model if editorial else None,
                    )
            except (ValueError, OverflowError):
                raise HTTPException(422, "This scope or date is unavailable.") from None

    @app.post("/api/report/feedback")
    def feedback(
        request: Request,
        decision: ReportFeedback,
        repo: str,
        version: int,
        period: str,
        scope: Scope,
        contributor: str | None = None,
    ):
        account = request.state.account
        worker(account, repo)
        if version <= 0:
            raise HTTPException(422, "Select a saved report.")
        with closing(store.database(account.home)) as db:
            snapshot = store.snapshot(db, repo, version)
            if not snapshot:
                raise HTTPException(404, "Snapshot unavailable")
            try:
                project(snapshot, period, scope, contributor, db=db)
            except (ValueError, OverflowError):
                raise HTTPException(422, "This scope or date is unavailable.") from None
            key = edition.feedback_key(repo, period, scope, contributor, version)
            with db:
                if decision.useful is None:
                    db.execute("DELETE FROM metadata WHERE k=?", (key,))
                else:
                    store.put(db, key, decision.useful)
        return {"useful": decision.useful}

    @app.get("/api/export", response_class=PlainTextResponse)
    def export(
        request: Request,
        repo: str = default,
        period: str | None = None,
        scope: Scope = "all",
        version: int | None = None,
        contributor: str | None = None,
    ):
        return markdown(report(request, repo, period, scope, version, contributor))

    @app.post("/api/sync", status_code=202)
    def sync(request: Request, repo: str = default, full: bool = False):
        account = request.state.account
        return {"started": worker(account, repo).start(account, full)}

    def edit_plan(account, repo, version, **options):
        worker(account, repo)
        try:
            with closing(store.database(account.home)) as db:
                return {"version": store.local_milestone(db, repo, version, **options)}
        except LookupError:
            raise HTTPException(
                409, "The plan changed. Reopen the latest report."
            ) from None
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None

    @app.post("/api/milestones")
    def add_milestone(request: Request, draft: LocalMilestone, repo: str = default):
        return edit_plan(
            request.state.account,
            repo,
            draft.version,
            name=draft.name,
            criterion=draft.criterion,
            evidence=draft.evidence,
        )

    @app.post("/api/milestones/{target}/remove")
    def remove_milestone(
        request: Request, target: str, ref: SnapshotVersion, repo: str = default
    ):
        return edit_plan(request.state.account, repo, ref.version, remove=target)

    @app.post("/api/match")
    def match(request: Request, choice: Match, repo: str = default):
        account = request.state.account
        worker(account, repo)
        try:
            with closing(store.database(account.home)) as db:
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
    def review(request: Request, vote: Vote, repo: str = default):
        account = request.state.account
        worker(account, repo)
        try:
            with closing(store.database(account.home)) as db:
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
    port = int(os.environ.get("WHATSHIPPED_PORT", "8787"))
    if port == 8787 and "WHATSHIPPED_PORT" not in os.environ:
        with socket.socket() as sock:
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                port = 8788
    print(f"WhatShipped · http://127.0.0.1:{port}/reports", flush=True)
    uvicorn.run(create(port=port), host="127.0.0.1", port=port, access_log=False)
