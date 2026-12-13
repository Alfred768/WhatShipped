"""Browser-bound GitHub web flow for a single-process, loopback-only dashboard."""

import base64
import hashlib
import json
import os
import re
import secrets
import threading
import time
from dataclasses import dataclass, field
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, build_opener
from urllib.request import Request as Outbound

from dotenv import dotenv_values
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import RedirectResponse

from . import store

GITHUB = "https://github.com"
API = "https://api.github.com"
SESSION_TTL = 8 * 3600
FLOW_TTL = 600


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class ProviderError(Exception):
    pass


def github(url, *, form=None, token=None):
    headers = {"Accept": "application/json", "User-Agent": "WhatShipped"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = urlencode(form).encode() if form is not None else None
    try:
        req = Outbound(url, data=data, headers=headers)
        with build_opener(NoRedirect()).open(req, timeout=18) as response:
            return json.load(response)
    except HTTPError as exc:
        exc.close()
        raise ProviderError from None
    except (ValueError, OSError):
        raise ProviderError from None


@dataclass(frozen=True)
class Account:
    id: int
    login: str
    token: str = field(repr=False)
    expires: float

    @property
    def home(self):
        return store.state() / "accounts" / str(self.id)


@dataclass(frozen=True)
class Flow:
    purpose: str
    nonce: str
    verifier: str = field(repr=False)
    expires: float


class GitHubLogin:
    def __init__(self, port):
        self.origin = f"http://127.0.0.1:{port}"
        self.callback = self.origin + "/auth/callback"
        self.cookie = f"ws_session_{port}"
        self.flow_cookie = f"ws_flow_{port}"
        self.path = store.state() / "github-app.json"
        env = dotenv_values(store.ROOT / ".env", interpolate=False)
        self.client = os.getenv("GITHUB_CLIENT_ID") or env.get("GITHUB_CLIENT_ID")
        self.secret = os.getenv("GITHUB_CLIENT_SECRET") or env.get(
            "GITHUB_CLIENT_SECRET"
        )
        if not self.client and not self.secret and self.path.exists():
            creds = json.loads(self.path.read_text())
            self.client, self.secret = creds["client_id"], creds["client_secret"]
        self.lock = threading.RLock()
        self.flows: dict[str, Flow] = {}
        self.sessions: dict[str, Account] = {}

    @property
    def ready(self):
        return bool(self.client and self.secret)

    def prune(self):
        with self.lock:
            now = time.monotonic()
            for table in (self.flows, self.sessions):
                for key in list(table):
                    if table[key].expires <= now:
                        del table[key]

    def current(self, request):
        with self.lock:
            self.prune()
            return self.sessions.get(request.cookies.get(self.cookie, ""))

    def active(self):
        with self.lock:
            self.prune()
            return {u.id: u for u in self.sessions.values()}

    def begin(self, purpose, response):
        with self.lock:
            self.prune()
            if len(self.flows) >= 64:
                raise HTTPException(429, "Too many pending sign-ins. Try again later.")
            state = secrets.token_urlsafe(32)
            flow = Flow(
                purpose,
                secrets.token_urlsafe(32),
                secrets.token_urlsafe(48),
                time.monotonic() + FLOW_TTL,
            )
            self.flows[state] = flow
        response.set_cookie(
            self.flow_cookie,
            flow.nonce,
            httponly=True,
            samesite="lax",
            max_age=FLOW_TTL,
        )
        return state, flow

    def consume(self, request, purpose):
        state = request.query_params.get("state", "")
        nonce = request.cookies.get(self.flow_cookie, "")
        with self.lock:
            self.prune()
            flow = self.flows.get(state)
            if (
                not flow
                or flow.purpose != purpose
                or not nonce.isascii()
                or not secrets.compare_digest(nonce, flow.nonce)
            ):
                return None
            return self.flows.pop(state)

    def authorize(self, response):
        state, flow = self.begin("login", response)
        digest = hashlib.sha256(flow.verifier.encode()).digest()
        challenge = base64.urlsafe_b64encode(digest).decode().rstrip("=")
        return (
            GITHUB
            + "/login/oauth/authorize?"
            + urlencode(
                dict(
                    client_id=self.client,
                    redirect_uri=self.callback,
                    state=state,
                    code_challenge=challenge,
                    code_challenge_method="S256",
                    prompt="select_account",
                )
            )
        )

    def save_app(self, code):
        data = github(API + "/app-manifests/" + code + "/conversions", form={})
        client, secret = data["client_id"], data["client_secret"]
        if not (
            isinstance(client, str) and client and isinstance(secret, str) and secret
        ):
            raise ProviderError
        with self.lock:
            if self.client or self.secret:
                raise ProviderError
            self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            # Never save the generated signing key, webhook secret or registration code.
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w") as out:
                json.dump(dict(client_id=client, client_secret=secret), out)
            self.client, self.secret = client, secret

    def exchange(self, code, flow):
        result = github(
            GITHUB + "/login/oauth/access_token",
            form=dict(
                client_id=self.client,
                client_secret=self.secret,
                code=code,
                redirect_uri=self.callback,
                code_verifier=flow.verifier,
            ),
        )
        token = result["access_token"]
        if not isinstance(token, str) or not token:
            raise ProviderError
        profile = github(API + "/user", token=token)
        uid, login = profile["id"], profile["login"]
        ttl = min(SESSION_TTL, int(result.get("expires_in", SESSION_TTL)))
        if (
            type(uid) is not int
            or uid <= 0
            or ttl <= 0
            or not re.fullmatch(r"[a-zA-Z0-9-]{1,39}", login)
        ):
            raise ProviderError
        return Account(uid, login, token, time.monotonic() + ttl), ttl

    def routes(self, app: FastAPI, on_login):
        @app.get("/api/session")
        def session(request: Request):
            who = self.current(request)
            return dict(
                configured=self.ready,
                login=who.login if who else None,
                id=who.id if who else None,
            )

        @app.post("/api/auth/register")
        def register(response: Response):
            if self.client or self.secret:
                raise HTTPException(
                    409,
                    "GitHub configuration already exists. Check both client settings.",
                )
            state, _ = self.begin("setup", response)
            # This app polls GitHub. A hook_attributes object requires a URL
            # even with active=false, so leave the optional webhook out.
            manifest = dict(
                name="WhatShipped Local " + secrets.token_hex(4),
                url=GITHUB + "/Alfred768/WhatShipped",
                redirect_url=self.origin + "/auth/setup",
                callback_urls=[self.callback]
                + [
                    f"http://127.0.0.1:{p}/auth/callback"
                    for p in (8787, 8788, 8789)
                    if self.origin != f"http://127.0.0.1:{p}"
                ],
                public=False,
                default_permissions={},
                default_events=[],
            )
            return dict(
                url=GITHUB + "/settings/apps/new?" + urlencode({"state": state}),
                manifest=manifest,
            )

        @app.post("/api/auth/start")
        def start(response: Response):
            if not self.ready:
                raise HTTPException(409, "Register the local GitHub app first.")
            return {"url": self.authorize(response)}

        @app.get("/auth/{purpose}")
        def callback(purpose: str, request: Request):
            if purpose not in ("callback", "setup"):
                raise HTTPException(404)
            setup = purpose == "setup"
            flow = self.consume(request, "setup" if setup else "login")
            if not flow:
                return RedirectResponse("/reports?auth=expired", 303)
            code = request.query_params.get("code", "")
            if not re.fullmatch(r"[A-Za-z0-9._-]{1,512}", code):
                return RedirectResponse("/reports?auth=cancelled", 303)
            try:
                if setup:
                    self.save_app(code)
                    response = RedirectResponse("/reports", 303)
                    response.headers["Location"] = self.authorize(response)
                    return response
                user, ttl = self.exchange(code, flow)
            except (ProviderError, KeyError, ValueError, TypeError, OSError):
                return RedirectResponse("/reports?auth=failed", 303)
            response = RedirectResponse("/reports", 303)
            sid = secrets.token_urlsafe(32)
            with self.lock:
                self.sessions.pop(request.cookies.get(self.cookie, ""), None)
                self.sessions[sid] = user
            response.delete_cookie(self.flow_cookie)
            response.set_cookie(
                self.cookie, sid, httponly=True, samesite="lax", max_age=ttl
            )
            on_login(user)
            return response

        @app.post("/api/auth/logout")
        def logout(request: Request, response: Response):
            with self.lock:
                self.sessions.pop(request.cookies.get(self.cookie, ""), None)
                nonce = request.cookies.get(self.flow_cookie)
                for key, flow in list(self.flows.items()):
                    if flow.nonce == nonce:
                        del self.flows[key]
            response.delete_cookie(self.cookie)
            response.delete_cookie(self.flow_cookie)
            return {"signedOut": True}

        @app.get("/api/github/repositories")
        def choices(request: Request):
            who = request.state.account
            try:
                rows = github(
                    API
                    + f"/users/{who.login}/repos?type=owner&sort=pushed&per_page=100",
                    token=who.token,
                )
                return [
                    r["full_name"]
                    for r in rows
                    if not r.get("private", True) and r.get("visibility") == "public"
                ]
            except (KeyError, TypeError, AttributeError, ProviderError):
                raise HTTPException(
                    502, "Could not list your public repositories."
                ) from None
