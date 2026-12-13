"""Exercise OAuth HTTP boundaries without a GitHub account or network credentials."""

import base64
import hashlib
import json
import time
from contextlib import closing
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient

from whatshipped import auth, collector, delivery, server, store
from whatshipped.source import GitHub as Source
from tests.test_delivery import GitHub, Model, HEADERS, NOW, URL


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("WS_HOME", str(tmp_path))
    monkeypatch.setenv("GITHUB_CLIENT_ID", "client")
    monkeypatch.setenv("GITHUB_CLIENT_SECRET", "client-secret-test")
    monkeypatch.setattr(collector, "utc", lambda: NOW)

    def provider(url, *, form=None, token=None):
        if url == auth.API + "/app-manifests/register/conversions":
            return dict(
                client_id="client",
                client_secret="client-secret-test",
                pem="discard",
                webhook_secret="discard",
            )
        if url == auth.GITHUB + "/login/oauth/access_token":
            assert form["client_id"] == "client"
            assert form["client_secret"] == "client-secret-test"
            assert form["redirect_uri"] == URL + "/auth/callback"
            if form["code"] == "invalid":
                return {"error": "bad_verification_code"}
            return {"access_token": "token-" + form["code"], "expires_in": 600}
        if url == auth.API + "/user":
            assert token in ("token-alice", "token-bob")
            return {"id": 1 if token == "token-alice" else 2, "login": token[6:]}
        if url.startswith(auth.API + "/users/alice/repos?"):
            assert token == "token-alice"
            return [
                dict(full_name="alice/demo", private=False, visibility="public"),
                dict(full_name="alice/private", private=True, visibility="private"),
            ]
        raise AssertionError("Unexpected provider call")

    monkeypatch.setattr(auth, "github", provider)
    return server.create(False)


def start(client):
    response = client.post("/api/auth/start", headers=HEADERS)
    assert response.status_code == 200
    target = urlsplit(response.json()["url"])
    assert target.netloc == "github.com" and target.path == "/login/oauth/authorize"
    args = parse_qs(target.query)
    assert args["redirect_uri"] == [URL + "/auth/callback"]
    assert "scope" not in args and "client_secret" not in args
    assert args["code_challenge_method"] == ["S256"]
    flow = client.app.state.auth.flows[args["state"][0]]
    expected = (
        base64.urlsafe_b64encode(hashlib.sha256(flow.verifier.encode()).digest())
        .decode()
        .rstrip("=")
    )
    assert args["code_challenge"] == [expected] and flow.verifier not in response.text
    return args["state"][0]


def finish(client, state, code="alice"):
    return client.get(
        "/auth/callback", params=dict(state=state, code=code), follow_redirects=False
    )


def signin(client, login="alice"):
    response = finish(client, start(client), login)
    assert response.status_code == 303 and response.headers["location"] == "/reports"
    assert (
        "HttpOnly" in response.headers["set-cookie"]
        and "SameSite=lax" in response.headers["set-cookie"]
    )
    info = client.get("/api/session")
    assert info.json()["login"] == login and "token-" not in info.text
    return client.app.state.auth.sessions[client.cookies[client.app.state.auth.cookie]]


def test_public_url_and_cli_cannot_login(app, monkeypatch):
    monkeypatch.setenv("WHATSHIPPED_GITHUB_TOKEN", "not-a-browser-session")
    with TestClient(app, base_url=URL) as c:
        assert c.get("/api/session?login=alice").json()["login"] is None
        for endpoint in [
            "status",
            "report",
            "export",
            "repositories",
            "github/repositories",
        ]:
            assert (
                c.get("/api/" + endpoint + "?scope=mine&viewer=alice").status_code
                == 401
            )
        for endpoint in ["sync", "repositories", "milestones", "match", "review"]:
            assert (
                c.post(
                    "/api/" + endpoint, headers=HEADERS, json={"name": "alice/demo"}
                ).status_code
                == 401
            )
        assert c.post("/api/auth/start").status_code == 403
        assert (
            c.post(
                "/api/auth/start", headers={**HEADERS, "Origin": "https://example.com"}
            ).status_code
            == 403
        )
        assert c.post("/api/auth/register", headers=HEADERS).status_code == 409
        assert c.get("/api/session", headers={"host": "other.test"}).status_code == 403


def test_setup_is_one_time_and_uses_separate_callback(app):
    login = app.state.auth
    login.client = login.secret = None
    with TestClient(app, base_url=URL) as c:
        assert c.post("/api/auth/start", headers=HEADERS).status_code == 409
        spec = c.post("/api/auth/register", headers=HEADERS).json()
        manifest = spec["manifest"]
        assert not manifest["public"] and not manifest["default_permissions"]
        assert manifest["url"] == "https://github.com/Alfred768/WhatShipped"
        assert "hook_attributes" not in manifest
        assert manifest["default_events"] == []
        assert manifest["callback_urls"][0] == URL + "/auth/callback"
        assert manifest["redirect_url"] == URL + "/auth/setup"
        state = parse_qs(urlsplit(spec["url"]).query)["state"][0]
        assert (
            finish(c, state, "register").headers["location"] == "/reports?auth=expired"
        )
        result = c.get(
            "/auth/setup",
            params={"code": "register", "state": state},
            follow_redirects=False,
        )
        target = urlsplit(result.headers["location"])
        assert target.netloc == "github.com"
        assert login.path.stat().st_mode & 0o077 == 0
        assert set(json.loads(login.path.read_text())) == {"client_id", "client_secret"}
        assert not c.get("/api/session").json()["login"]
        assert (
            finish(c, parse_qs(target.query)["state"][0]).headers["location"]
            == "/reports"
        )
        assert c.post("/api/auth/register", headers=HEADERS).status_code == 409


def test_expiry_replay_account_switch_and_sign_out(app):
    with TestClient(app, base_url=URL) as a, TestClient(app, base_url=URL) as b:
        state = start(a)
        assert finish(b, state).headers["location"] == "/reports?auth=expired"
        assert finish(a, state).headers["location"] == "/reports"
        assert finish(a, state).headers["location"] == "/reports?auth=expired"
        cookie = app.state.auth.cookie
        previous = a.cookies[cookie]
        assert a.get("/api/github/repositories").json() == ["alice/demo"]
        signin(a, "bob")
        assert previous not in app.state.auth.sessions
        assert a.get("/api/status", headers={"X-WS-Account": "1"}).status_code == 401
        assert a.post("/api/auth/logout", headers=HEADERS).status_code == 200
        assert not app.state.auth.active()
        assert a.get("/api/status").status_code == 401
        assert (
            finish(b, start(b), "invalid").headers["location"] == "/reports?auth=failed"
        )
        assert not b.get("/api/session").json()["login"]
        signin(b)
        sid = b.cookies[cookie]
        app.state.auth.sessions[sid] = auth.Account(
            1, "alice", "dummy", time.monotonic() - 1
        )
        assert b.get("/api/report").status_code == 401


def test_distinct_users_have_their_own_work_history_and_decisions(app, monkeypatch):
    class PerUser(GitHub):
        def __init__(self, cfg, *, token):
            super().__init__()
            self.token = token

        def get(self, route, **kw):
            if route == "/user":
                return auth.github(auth.API + "/user", token=self.token)
            return super().get(route, **kw)

    monkeypatch.setattr(collector, "GitHub", PerUser)
    with TestClient(app, base_url=URL) as a, TestClient(app, base_url=URL) as b:
        alice = signin(a)
        bob = signin(b, "bob")
        for user in (alice, bob):
            with closing(store.database(user.home)) as db:
                snap = delivery.sync(db, model=Model(), account=user)
                assert user.token not in json.dumps(snap)
        mine = a.get("/api/report?scope=mine&viewer=bob").json()
        other = b.get("/api/report?scope=mine&viewer=alice").json()
        assert mine["viewer"] == "alice" and other["viewer"] == "bob"
        assert mine["stats"]["changes"] == 2 and other["stats"]["changes"] == 1
        assert mine["teamChanges"] == other["teamChanges"] == 3
        assert mine["stats"]["reviews"] == 1 and other["stats"]["reviews"] == 0
        assert "alice" in a.get("/api/export?scope=mine").text
        assert "bob" in b.get("/api/export?scope=mine").text
        payload = dict(
            name="Alice's local plan",
            criterion="Check local report",
            version=mine["version"],
        )
        new = a.post("/api/milestones", json=payload, headers=HEADERS).json()["version"]
        assert "Alice's local plan" in a.get("/api/report").text
        assert "Alice's local plan" not in b.get("/api/report").text
        assert b.get("/api/report?version=" + str(new)).status_code == 404
        assert b.get("/api/status").json()["version"] == other["version"]
        assert a.post("/api/auth/logout", headers=HEADERS).status_code == 200
        assert b.get("/api/status").status_code == 200
        signin(a)
        assert "Alice's local plan" in a.get("/api/report").text


def test_web_sync_never_uses_cli_or_another_identity(app, monkeypatch):
    monkeypatch.setenv("WHATSHIPPED_GITHUB_TOKEN", "local-cli")
    with TestClient(app, base_url=URL) as c:
        user = signin(c)
        source = Source(store.settings(), token=user.token)
        assert source.token == "token-alice" and not source.use_cli
        assert source.token not in repr(user)
        fake = GitHub()
        original = fake.get
        fake.get = lambda path, **kw: (
            {"login": "bob", "id": 2} if path == "/user" else original(path, **kw)
        )
        with closing(store.database(user.home)) as db:
            with pytest.raises(RuntimeError, match="identity changed"):
                collector.collect(db, store.settings(), api=fake, account=user)
