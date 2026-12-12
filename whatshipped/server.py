"""Extend the real Progress app in process. One worker and a local-only listener."""
import asyncio
import json
import os
from contextlib import asynccontextmanager, closing, suppress
from typing import Literal

from fastapi import Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import store
from .brief import view
from .pipeline import Worker, publish
from .trace import trace_pr

API = "/api/v1/whatshipped"
DIST = store.ROOT / ".runtime/progress/web/dist"


class Review(BaseModel):
    progress_id: int
    key: str
    action: Literal["confirm", "reject", "undo"]


def period_for(db, identifier):
    row = db.execute("SELECT period FROM reports WHERE progress_id=?", (identifier,)).fetchone()
    if not row:
        raise HTTPException(404, "No matching WhatShipped report")
    return row[0]


def extend(app, get_current_user, *, poll=True, dist=DIST):
    original = app.router.lifespan_context
    worker = Worker()

    @asynccontextmanager
    async def lifespan(api):
        async with original(api):
            task = asyncio.create_task(worker.run()) if poll else None
            try:
                yield
            finally:
                if task:
                    task.cancel()
                    with suppress(asyncio.CancelledError):
                        await task
    app.router.lifespan_context = lifespan
    auth = [Depends(get_current_user)]

    @app.get(API+"/status", dependencies=auth)
    async def status():
        with closing(store.database()) as db:
            last = db.execute("SELECT result FROM runs ORDER BY id DESC LIMIT 1").fetchone()
            previous = db.execute("SELECT result FROM runs WHERE result LIKE '%\"published\"%' ORDER BY id DESC LIMIT 1").fetchone()
            reports = dict(db.execute("SELECT period, progress_id FROM reports WHERE progress_id IS NOT NULL"))
            return dict(phase=worker.phase, queued=worker.wake.is_set(), config=store.settings(),
                        configured=bool(worker.api_key), reports=reports,
                        last=json.loads(last[0]) if last else None,
                        last_success=json.loads(previous[0])["finished"] if previous else None)

    def local_form(request):
        if (request.headers.get("host") != "127.0.0.1:8787"
                or request.headers.get("origin") != "http://127.0.0.1:8787"
                or request.headers.get("content-type") != "application/json"
                or not request.client or request.client.host != "127.0.0.1"):
            raise HTTPException(403,"Local setup only")

    @app.post(API+"/model")
    async def set_model(request: Request, user=Depends(get_current_user)):
        local_form(request)
        if user.username != "manager" and not user.is_superuser:
            raise HTTPException(403, "Manager access required")
        fields = await request.json()
        key = fields.get("key") if isinstance(fields,dict) else None
        if not isinstance(key,str) or (key and not (key.startswith("sk-") and
                key.isascii() and key.isprintable() and " " not in key and 15 < len(key) < 200)):
            raise HTTPException(400,"Check the key format.")
        worker.api_key = key
        worker.trigger()
        return {"configured":bool(key)}

    @app.get("/connect", include_in_schema=False)
    async def setup():
        return FileResponse(store.ROOT/"widget"/"connect.html",
                            headers={"Cache-Control":"no-store","X-Frame-Options":"DENY"})

    @app.post(API+"/setup")
    async def setup_manager(request: Request):
        local_form(request)
        from progress.db.models import User
        from progress.utils.security import hash_password
        fields = await request.json()
        password = fields.get("password") if isinstance(fields,dict) else None
        if not isinstance(password,str) or not 10 <= len(password) <= 96:
            raise HTTPException(400,"Use a password between 10 and 96 characters.")
        async with worker.lock:
            if await User.filter(username="manager").first() is not None:
                return {"created":False}
            await User.create(username="manager", email="", hashed_password=hash_password(password),
                              is_active=True, is_superuser=False)
            return {"created":True}

    @app.post(API+"/sync", dependencies=auth, status_code=202)
    async def sync(refresh: bool=False):
        worker.trigger(refresh)
        return {"queued":True}

    @app.get(API+"/reports/{identifier}", dependencies=auth)
    async def detail(identifier: int):
        with closing(store.database()) as db:
            return view(db, period_for(db, identifier))

    @app.get(API+"/reports/{identifier}/trace/{number}", dependencies=auth)
    async def trace(identifier: int, number: int):
        with closing(store.database()) as db, db:
            db.execute("BEGIN")
            try:
                return trace_pr(db, period_for(db, identifier), number)
            except LookupError as exc:
                raise HTTPException(404, "PR outside report period") from exc

    @app.post(API+"/review")
    async def review(vote: Review, user=Depends(get_current_user)):
        async with worker.lock:
            with closing(store.database()) as db:
                period = period_for(db, vote.progress_id)
                try:
                    store.record_vote(db, period, vote.key, vote.action, user.username)
                except LookupError as exc:
                    raise HTTPException(409, "Evidence changed. Reload the report.") from exc
                await publish(db)
                return view(db, period)

    # Serve only the built Progress application and two extension assets.
    # No catch-all route can mask a missing API or expose either database.
    app.mount("/assets", StaticFiles(directory=dist/"assets"), name="assets")
    app.mount("/ws-assets", StaticFiles(directory=store.ROOT/"widget"), name="ws-assets")
    html = (dist/"index.html").read_text().replace("</body>", (
        '<link rel="stylesheet" href="/ws-assets/widget.css">'
        '<script type="module" src="/ws-assets/widget.js"></script></body>'))

    @app.get("/favicon.svg", include_in_schema=False)
    async def icon():
        return FileResponse(dist/"favicon.svg")

    async def dashboard():
        return HTMLResponse(html, headers={"Cache-Control":"no-store"})

    for route in ("/", "/login", "/reports", "/reports/{identifier}", "/settings",
                  "/settings/{rest:path}", "/config", "/integrations"):
        app.add_api_route(route, dashboard, methods=["GET"], include_in_schema=False)
    return app


def create(poll=True):
    from progress.api import create_app
    from progress.api.auth import get_current_user
    return extend(create_app(os.environ["PROGRESS_CONFIG"]), get_current_user, poll=poll)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(create(), host="127.0.0.1", port=8787, access_log=False)
