"""Single-Hub collaboration acceptance. Only the Actions debug binary can use these loopback fixtures."""

from __future__ import annotations

import base64
import hashlib
import html
import json
import os
import secrets
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.client import HTTPConnection
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

import team_agent_projects
import team_channels
import team_documents
import team_engines
import team_guest_agent
import team_im
import team_invitations
import team_model_policy
import team_projects
import team_recovery
import team_revocation
import team_tasks
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

BIN = Path("target/debug/funfleet").resolve()
API = "/api/v2"
CLIENT_ID = "funfleet-team-fixture"
CLIENT_SECRET = secrets.token_hex(24)
BOOTSTRAP = secrets.token_hex(32)
CALLBACK = API + "/auth/oidc/callback"


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def encoded(v):
    return b64(json.dumps(v, separators=(",", ":")).encode())


def query(s):
    return {k: v[0] for k, v in parse_qs(s).items()}


def uid():
    return secrets.token_hex(32)


class IdentityProvider:
    def __init__(self):
        self.codes = {}
        self.access = {}
        self.disabled = set()
        self.info_override = {}
        self.key_mode = ""
        self.offline = False
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.kid = "fixture-1"
        self.issuer = ""
        self.redirect = ""

    def sign(self, claims, kid=None):
        head = encoded({"alg": "RS256", "kid": kid or self.kid, "typ": "JWT"})
        text = head + "." + encoded(claims)
        signature = self.key.sign(text.encode(), padding.PKCS1v15(), hashes.SHA256())
        return text + "." + b64(signature)

    def keys(self):
        pub = self.key.public_key().public_numbers()
        result = {
            "keys": [
                {
                    "kty": "RSA",
                    "alg": "RS256",
                    "use": "sig",
                    "kid": self.kid,
                    "n": b64(pub.n.to_bytes(256, "big")),
                    "e": b64(pub.e.to_bytes(3, "big")),
                }
            ]
        }

        key = result["keys"][0]
        if self.key_mode == "duplicate":
            result["keys"].insert(0, dict(key, use="enc"))
        elif self.key_mode == "rotate":
            self.key_mode = ""
            key["kid"] = "previous"
        elif self.key_mode == "encrypt":
            key["key_ops"] = ["encrypt"]
        elif self.key_mode == "multiple":
            result["keys"].append({"kid": "other", "kty": "EC", "alg": "ES256"})
        return result

    def issue_code(self, q, sub, problem=""):
        assert q["client_id"] == CLIENT_ID and q["redirect_uri"] == self.redirect
        assert q["code_challenge_method"] == "S256" and q["response_type"] == "code"
        assert len(q["nonce"]) >= 32 and len(q["state"]) >= 32
        code = uid()
        self.codes[code] = (q, sub, problem)
        return CALLBACK + "?" + urlencode({"state": q["state"], "code": code})

    def exchange(self, data):
        q, sub, problem = self.codes.pop(data["code"])
        assert (
            data["grant_type"] == "authorization_code"
            and data["redirect_uri"] == self.redirect
        )
        assert (
            b64(hashlib.sha256(data["code_verifier"].encode()).digest())
            == q["code_challenge"]
        )
        now = int(time.time())
        claims = {
            "iss": self.issuer,
            "aud": CLIENT_ID,
            "sub": sub,
            "nonce": q["nonce"],
            "sid": uid(),
            "iat": now,
            "auth_time": now,
            "exp": now + 3600,
        }
        changes = {
            "issuer": {"iss": self.issuer + "/fake"},
            "aud": {"aud": "not-us"},
            "nonce": {"nonce": uid()},
            "expired": {"exp": now - 1},
            "future": {"iat": now + 3600},
            "azp": {"azp": "not-us"},
            "empty": {"sub": ""},
            "old": {"auth_time": now - 400},
            "too_old": {"auth_time": now - 1200},
            "future_auth": {"auth_time": now + 1},
        }
        token = uid()
        claims["at_hash"] = b64(hashlib.sha256(token.encode()).digest()[:16])
        if problem == "hash":
            claims["at_hash"] = uid()
        claims.update(changes.get(problem, {}))
        if problem == "no_auth_time":
            del claims["auth_time"]
        jwt = self.sign(claims, "unknown" if problem == "kid" else self.kid)
        if problem == "signature":
            jwt = jwt[:-12] + ("A" if jwt[-12] != "A" else "B") + jwt[-11:]
        self.access[token] = "imposter" if problem == "userinfo" else sub
        return {
            "id_token": jwt,
            "access_token": token,
            "token_type": "Bearer",
            "expires_in": 3600,
        }


@contextmanager
def provider(*, port=0):
    issuer = IdentityProvider()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, data, status=200, mime="application/json"):
            payload = (
                json.dumps(data) if mime == "application/json" else data
            ).encode()
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):
            u = urlsplit(self.path)
            if issuer.offline:
                self.send({}, 503)
            elif u.path == "/.well-known/jwks":
                self.send(issuer.keys())
            elif u.path == "/api/userinfo":
                token = self.headers.get("Authorization", "").removeprefix("Bearer ")
                sub = issuer.access.get(token)
                if not sub:
                    self.send({}, 401)
                else:
                    self.send(
                        {
                            "sub": sub,
                            "name": "same" if sub.startswith("same-") else sub,
                            "isAdmin": True,
                            "iss": issuer.issuer,
                            "aud": CLIENT_ID,
                            "disabled": sub in issuer.disabled,
                            **issuer.info_override,
                        }
                    )
            elif u.path == "/login/oauth/authorize":
                self.send(
                    '<form method="post" action="/login"><input type="hidden" name="q" value="'
                    + html.escape(u.query, quote=True)
                    + '"><input name="sub" required><button type="submit">Sign in</button></form>',
                    mime="text/html",
                )
            else:
                self.send({}, 404)

        def do_POST(self):
            data = query(self.rfile.read(int(self.headers["Content-Length"])).decode())
            if self.path == "/login":
                path = issuer.issue_code(query(data["q"]), data["sub"])
                self.send_response(302)
                self.send_header(
                    "Location", issuer.redirect.removesuffix(CALLBACK) + path
                )
                self.end_headers()
            elif self.path == "/api/login/oauth/access_token":
                auth = base64.b64encode(
                    f"{CLIENT_ID}:{CLIENT_SECRET}".encode()
                ).decode()
                if (
                    self.headers.get("Authorization") != "Basic " + auth
                    or data.get("code") not in issuer.codes
                ):
                    self.send({}, 401)
                else:
                    self.send(issuer.exchange(data))
            else:
                self.send({}, 404)

    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        issuer.issuer = f"http://127.0.0.1:{server.server_port}"
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield issuer
        finally:
            server.shutdown()
            thread.join()


class Client:
    def __init__(self, suite):
        self.suite = suite
        self.cookie = ""
        self.flow = ""

    def request(self, method, path, data=None, status=200, headers=None):
        url = self.suite.url
        h = {"Origin": url, "Content-Type": "application/json"}
        raw = None
        if data is not None:
            raw = data if isinstance(data, bytes) else json.dumps(data).encode()
        if self.cookie or self.flow:
            h["Cookie"] = "; ".join(filter(bool, [self.cookie, self.flow]))
        h.update(headers or {})
        conn = HTTPConnection("127.0.0.1", self.suite.port, timeout=20)
        try:
            conn.request(method, path, raw, h)
            res = conn.getresponse()
            content = res.read()
            assert res.status == status, (
                method,
                path.split("?")[0],
                status,
                res.status,
                content[:180] if res.status >= 400 else "unexpected success",
            )
            for k, v in res.getheaders():
                if k.lower() != "set-cookie":
                    continue
                for name, field in SimpleCookie(v).items():
                    assert field["httponly"] and field["samesite"] == "Lax"
                    value = name + "=" + field.value if field.value else ""
                    if name.endswith("_flow"):
                        self.flow = value
                    elif name == "ff_team":
                        self.cookie = value
            return res, content
        finally:
            conn.close()

    def call(self, method, path, data=None, status=200, headers=None):
        res, content = self.request(method, path, data, status, headers)
        if "application/json" in res.getheader("Content-Type", ""):
            return json.loads(content)
        if status >= 400 or not content:
            return {}
        raise AssertionError((method, path, res.status, content[:80]))

    def start(self, sub, invite=None, problem="", bootstrap=None):
        body = {"device": "Web acceptance"}
        if invite is not None:
            body["invite"] = invite
        if bootstrap is not None:
            body["bootstrap"] = bootstrap
        result = self.call("POST", API + "/auth/oidc/start", body)
        return self.suite.issuer.issue_code(
            query(urlsplit(result["url"]).query), sub, problem
        )

    def finish(self, path, success=True):
        res, _ = self.request("GET", path, status=302)
        target = res.getheader("Location")
        landing = "/" if self.suite.env.get("FUNFLEET_LOGIN") == "casdoor" else "/?team=1"
        assert (
            target == landing if success else target.startswith("/?team=1&error=")
        ), target
        return self


class Suite:
    def __init__(self, root, issuer, model, channels=None):
        self.root = root
        self.issuer = issuer
        self.model = model
        self.channels = channels
        self.owner = uid()
        self.worker = uid()
        self.anon = Client(self)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.url = f"http://127.0.0.1:{self.port}"
        issuer.redirect = self.url + CALLBACK
        self.env = {
            "FUNFLEET_TEAM_ORIGIN": self.url,
            "FUNFLEET_TEAM_TEST": "1",
            "FUNFLEET_PORT": str(self.port),
            "FUNFLEET_TEAM_BOOTSTRAP": BOOTSTRAP,
            "FUNFLEET_OIDC_CLIENT_ID": CLIENT_ID,
            "FUNFLEET_OIDC_CLIENT_SECRET": CLIENT_SECRET,
            "FUNFLEET_OIDC_ISSUER": issuer.issuer,
            "FUNFLEET_TOKEN": self.owner,
            "FUNFLEET_RUNNERS": json.dumps({"old": self.worker}),
            "FUNFLEET_NAMESPACES": json.dumps(
                {"team": {"token": uid(), "runners": {"other": uid()}}}
            ),
        }
        self.env.update(model.env)
        self.env["FUNFLEET_TEAM_LEGACY_GRANTS"] = json.dumps(
            [
                {
                    "issuer": issuer.issuer,
                    "subject": "alice",
                    "namespace": "default",
                    "space": "default",
                    "thread": "old-root",
                    "last": "old-last",
                }
            ]
        )
        if channels:
            self.env.update(channels.env)
        self.proc = None

    def stop(self):
        if self.proc is not None:
            self.proc.terminate()
            self.proc.wait(timeout=10)
            self.proc = None

    def restart(self):
        self.stop()
        self.proc = subprocess.Popen([BIN, "hub"], cwd=self.root, env=self.env)
        for _ in range(100):
            assert self.proc.poll() is None, "Hub exited"
            try:
                assert self.anon.call("GET", API + "/capabilities")["team"]
                return
            except ConnectionRefusedError:
                time.sleep(0.05)
        raise AssertionError("no team Hub")

    def invite(self, role="member"):
        return self.alice.call("POST", API + "/invitations", {"role": role})["invite"]

    def login(self, sub, invite=None, **kw):
        who = Client(self)
        return who.finish(who.start(sub, invite, **kw))

    def db(self):
        return sqlite3.connect(self.root / "funfleet.team.sqlite", timeout=4)


def check_migration(suite):
    # A second listener on another port must not reset live leases or deliveries.
    with socket.socket() as candidate:
        candidate.bind(("127.0.0.1", 0))
        port = str(candidate.getsockname()[1])
    duplicate = subprocess.run(
        [BIN, "hub"],
        cwd=suite.root,
        env={
            **suite.env,
            "FUNFLEET_PORT": port,
            "FUNFLEET_TEAM_ORIGIN": "http://127.0.0.1:" + port,
        },
        capture_output=True,
        check=False,
        timeout=6,
    )
    assert (
        duplicate.returncode != 0
        and b"team database already in use" in duplicate.stderr
    )
    assert suite.anon.call("GET", API + "/capabilities")["team"]
    suite.stop()
    path = suite.root / "funfleet.team.sqlite"
    assert path.stat().st_mode & 0o077 == 0
    assert (suite.root / "funfleet-team.sqlite").is_file()
    with sqlite3.connect(suite.root / "funfleet.sqlite") as legacy:
        owner = legacy.execute("SELECT user FROM console_account WHERE slot=1").fetchone()
        assert owner and owner[0]
        legacy.execute("CREATE TABLE rollout_sample(marker TEXT)")
        legacy.execute("INSERT INTO rollout_sample VALUES('still private')")
        legacy.executemany(
            "INSERT INTO sessions(id,thread,title,prompt,output,state) VALUES(?1,'old-root','legacy title','private question',?1,'completed')",
            [("old-root",), ("old-last",), ("unapproved",)],
        )
    # A conflicting schema must abort the entire migration.
    path.rename(suite.root / "clean.sqlite")
    with suite.db() as db:
        db.execute("CREATE TABLE projects(wrong TEXT)")
        db.execute("CREATE TABLE login_sessions(wrong TEXT)")
    path.chmod(0o600)
    failed = subprocess.run(
        [BIN, "hub"],
        cwd=suite.root,
        env=suite.env,
        timeout=5,
        capture_output=True,
        check=False,
    )
    assert failed.returncode != 0
    with suite.db() as db:
        assert db.execute("PRAGMA user_version").fetchone() == (0,)
        assert not db.execute(
            "SELECT name FROM sqlite_schema WHERE name='users'"
        ).fetchall()
    (suite.root / "clean.sqlite").replace(path)
    with suite.db() as db:
        db.execute("PRAGMA user_version=1")
        db.execute("DROP VIEW team_guest_agents")
        db.execute("DROP TABLE channel_revocations")
        db.execute("DROP TABLE team_model_policies")
        db.execute("DROP TABLE team_project_agents")
        db.execute("DROP TABLE im_invites")
        db.execute(
            "CREATE TABLE im_invites(digest BLOB PRIMARY KEY,room TEXT,version INTEGER,expires INTEGER,used_by TEXT,generation INTEGER)"
        )
        db.execute(
            "INSERT INTO im_invites VALUES(randomblob(32),'old-room',1,unixepoch()+600,NULL,NULL)"
        )
        db.execute("ALTER TABLE team_assets DROP COLUMN scope_since")
        db.execute("ALTER TABLE team_proposals DROP COLUMN source_digest")
        db.execute("ALTER TABLE team_proposals DROP COLUMN agent_snapshot")
        db.execute(
            """INSERT INTO team_proposals(id,space,user,request,fingerprint,expires)
               VALUES('legacy','default','fixture','{}','unverified',unixepoch()+300)"""
        )
    suite.restart()
    with suite.db() as db:
        assert db.execute("PRAGMA user_version").fetchone() == (4,)
        assert not db.execute("SELECT 1 FROM im_invites").fetchall()
        assert db.execute(
            "SELECT scope_since FROM team_assets WHERE id='codex'"
        ).fetchone() == (1,)
        assert db.execute(
            "SELECT source_digest,expires FROM team_proposals WHERE id='legacy'"
        ).fetchone() == (None, 0)
    with sqlite3.connect(suite.root / "funfleet.sqlite") as legacy:
        assert legacy.execute("SELECT marker FROM rollout_sample").fetchone() == (
            "still private",
        )
        # The isolated legacy console now has its own persistent user. A
        # migration must neither change that grant nor bind a team identity.
        assert legacy.execute("SELECT id FROM users").fetchall() == [owner]
        assert legacy.execute("SELECT user FROM console_account").fetchall() == [owner]
        assert legacy.execute("SELECT space,user,role FROM space_members").fetchall() == [
            ("default", owner[0], "owner")
        ]
        assert legacy.execute("SELECT space,user FROM console_grants").fetchall() == [
            ("default", owner[0])
        ]
        assert not legacy.execute("SELECT 1 FROM oidc_subjects").fetchone()
    with suite.db() as db:
        assert not db.execute("SELECT 1 FROM users WHERE id=?", owner).fetchone()
    old = {"Authorization": "Bearer " + suite.owner}
    suite.anon.call("GET", "/api/v1/fleet", headers=old)
    for path in ["/me", "/members", "/projects", "/conversations", "/events"]:
        suite.anon.call("GET", API + path, status=401, headers=old)
    suite.anon.call("POST", API + "/auth/oidc/start", {"bootstrap": suite.owner}, 403)
    print(
        "2A01 migration rollback, legacy namespace collision and shared credentials verified",
        flush=True,
    )


def check_login(s):
    s.alice = s.login("alice", bootstrap=BOOTSTRAP)
    alice = s.alice
    owner = alice.call("GET", API + "/me")
    assert owner["role"] == "owner" and owner["name"] == "alice"
    alice.call("GET", "/api/v1/fleet", status=401)
    alice.call("GET", API + "/writes", status=401)
    alice.call(
        "POST",
        API + "/projects",
        {"name": "csrf"},
        403,
        {"Origin": "https://invalid.test"},
    )
    alice.call("GET", API + "/me", status=401, headers={"X-FunFleet-Session": uid()})
    other = Client(s)
    other.finish(other.start("second", bootstrap=BOOTSTRAP), False)
    other.finish(other.start("uninvited"), False)
    for problem in (
        "issuer",
        "aud",
        "nonce",
        "expired",
        "future",
        "no_auth_time",
        "too_old",
        "future_auth",
        "azp",
        "empty",
        "kid",
        "signature",
        "hash",
        "userinfo",
    ):
        other.finish(other.start("alice", problem=problem), False)
        other.call("GET", API + "/me", status=401)
    for key_mode in ("duplicate", "encrypt", "rotate", "multiple"):
        s.issuer.key_mode = key_mode
        other.finish(other.start("alice"), key_mode in ("rotate", "multiple"))
    s.issuer.key_mode = ""
    for wrong in [{"aud": "elsewhere"}, {"iss": s.issuer.issuer + "/other"}]:
        s.issuer.info_override = wrong
        other.finish(other.start("alice"), False)
    s.issuer.info_override = {}
    path = other.start("alice")
    original = other.flow
    Client(s).finish(path, False)
    other.finish(path, True)
    other.flow = original
    other.finish(path, False)
    cancelled = other.start("alice")
    original = other.flow
    other.finish(cancelled + "&error=access_denied", False)
    other.flow = original
    other.finish(cancelled, False)
    # Repeated login of the same subject never creates duplicate users.
    invite = s.invite()
    twins = [Client(s), Client(s)]
    requests = [c.start("bob", invite) for c in twins]

    def use(i):
        res, _ = twins[i].request("GET", requests[i], status=302)
        return res.getheader("Location") == "/?team=1"

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(use, range(2))) == [False, True]
    s.bob = s.login("bob")
    bob_identity = s.bob.call("GET", API + "/me")
    assert bob_identity["role"] == "member"
    directory = alice.call("GET", API + "/members")["members"]
    assert {m["id"]: m["can_change_status"] for m in directory} == {
        owner["id"]: False,
        bob_identity["id"]: True,
    }
    c1, c2 = [s.login("same-" + str(n), s.invite()) for n in range(2)]
    a, b = [c.call("GET", API + "/me") for c in (c1, c2)]
    assert a["id"] != b["id"] and a["name"] == b["name"]
    with s.db() as db:
        assert db.execute(
            "SELECT count(*) FROM oidc_subjects WHERE subject='bob'"
        ).fetchone() == (1,)
        assert db.execute("SELECT count(*) FROM users").fetchone() == (4,)
    for outcome in ("expired", "revoked"):
        entry = alice.call("POST", API + "/invitations", {"role": "guest"})
        if outcome == "expired":
            with s.db() as db:
                db.execute(
                    "UPDATE invitations SET expires=0 WHERE id=?", (entry["id"],)
                )
        else:
            alice.call("POST", API + "/invitations/" + entry["id"] + "/revoke", {})
        c = Client(s)
        c.finish(c.start(outcome, entry["invite"]), False)
    print(
        "2A02–03 simulated authorization, PKCE, key, replay, invite, same-name and two-browser checks passed",
        flush=True,
    )

    # A replacement supersedes only this browser, and only after successful enrollment.
    assert 0 < owner["expires_at"] - owner["server_time"] <= 900
    tab = s.login("alice")
    cached = Client(s)
    cached.cookie = tab.cookie
    tab.finish(tab.start("bob") + "&error=access_denied", False)
    tab.finish(tab.start("unknown"), False)
    assert tab.cookie == cached.cookie
    assert cached.call("GET", API + "/me")["id"] == owner["id"]
    for subject in ("alice", "bob"):
        cached.cookie = tab.cookie
        tab.finish(tab.start(subject))
        assert tab.call("GET", API + "/me")["name"] == subject
        cached.call("GET", API + "/me", status=401)
        alice.call("GET", API + "/me")
    # An expired token does not indicate that the account was suspended.
    del s.issuer.access[next(reversed(s.issuer.access))]
    tab.call("POST", API + "/projects", {"name": "token expired"}, 401)
    tab.call("GET", API + "/me", status=401)
    s.bob.call("GET", API + "/me")
    # Device-specific and global logout, disable and signed issuer revocation.
    sid = other.call("GET", API + "/me")["session"]
    assert sid in [d["id"] for d in alice.call("GET", API + "/devices")["devices"]]
    alice.call("POST", API + "/auth/logout", {"session": sid})
    other.call("GET", API + "/me", status=401)
    extra = s.login("same-0")
    c1.call("POST", API + "/auth/logout", {"all": True})
    extra.call("GET", API + "/me", status=401)
    path = API + "/members/" + b["id"] + "/status"
    stream = HTTPConnection("127.0.0.1", s.port, timeout=6)
    try:
        stream.request("GET", API + "/events", headers={"Cookie": c2.cookie})
        with stream.getresponse() as events:
            assert events.status == 200 and events.getheader("Content-Type").startswith(
                "text/event-stream"
            )
            assert events.readline().startswith(b"id:")
            assert events.readline().strip() == b"data: refresh"
            assert events.readline() == b"\n"
            start = time.monotonic()
            alice.call("POST", path, {"enabled": False})
            tail = events.read()
            assert len(tail) < 1024 and b["id"].encode() not in tail
            print(
                f"2A08 session disable to SSE EOF {time.monotonic() - start:.3f}s, reconnect denied",
                flush=True,
            )
    finally:
        stream.close()
    c2.call("GET", API + "/events", status=401)
    c2.call("GET", API + "/me", status=401)
    c2.finish(c2.start("same-1"), False)
    alice.call("POST", path, {"enabled": True})
    c2.call("GET", API + "/me", status=401)
    c2 = s.login("same-1")
    event = {
        "iss": s.issuer.issuer,
        "aud": CLIENT_ID,
        "sub": "same-1",
        "iat": int(time.time()),
        "jti": uid(),
        "events": {"http://schemas.openid.net/event/backchannel-logout": {}},
    }

    def backchannel(payload, status):
        s.anon.call(
            "POST",
            API + "/auth/oidc/backchannel-logout",
            urlencode({"logout_token": s.issuer.sign(payload)}).encode(),
            status,
            {"Content-Type": "application/x-www-form-urlencoded"},
        )

    for bad in [
        dict(event, nonce=uid()),
        dict(event, aud="elsewhere"),
        dict(event, aud=[CLIENT_ID, "elsewhere"]),
        dict(event, sid=""),
        dict(event, sid=["wrong"]),
        dict(event, sub=False, sid=uid()),
        dict(event, iat=0),
        dict(event, events={}),
    ]:
        backchannel(bad, 401)
    c2.call("GET", API + "/me")
    single = s.login("same-1")
    session = single.call("GET", API + "/me")["session"]
    with s.db() as db:
        sid = db.execute(
            "SELECT sid FROM login_sessions WHERE id=?", (session,)
        ).fetchone()[0]
    backchannel(dict(event, jti=uid(), sid=sid, aud=[CLIENT_ID]), 200)
    single.call("GET", API + "/me", status=401)
    c2.call("GET", API + "/me")
    backchannel(event, 200)
    backchannel(event, 409)
    c2.call("GET", API + "/me", status=401)
    room = alice.call(
        "POST", API + "/conversations", {"kind": "group", "name": "Restricted"}
    )
    s.issuer.offline = True
    alice.call("GET", API + "/audit", status=503)
    alice.call("GET", API + "/audit/health", status=503)
    alice.call(
        "PATCH",
        API + "/conversations/" + room["id"],
        {"version": room["version"], "external": "full"},
        503,
    )
    alice.call("POST", API + "/discussions", {}, 503)
    alice.call("POST", API + "/projects", {"name": "must fail"}, 503)
    alice.call("GET", API + "/me")
    s.issuer.offline = False
    alice.call(
        "DELETE",
        API + "/conversations/" + room["id"] + "?version=" + str(room["version"]),
    )
    disabled = s.login("same-0")
    second = s.login("same-0")
    s.issuer.disabled.add("same-0")
    started = time.monotonic()
    disabled.call("POST", API + "/projects", {"name": "must fail"}, 401)
    disabled.call("GET", API + "/me", status=401)
    second.call("GET", API + "/me", status=401)
    print(
        f"2A04 simulated userinfo rejection to session invalidation {time.monotonic() - started:.3f}s",
        flush=True,
    )


def check_projects(s):
    alice, bob = s.alice, s.bob
    aid, bid = [c.call("GET", API + "/me")["id"] for c in (alice, bob)]
    guest = s.login("guest", s.invite("guest"))
    base = API + "/projects"
    legacy = API + "/legacy"
    claim = {"namespace": "default", "thread": "old-root"}
    private = legacy + "/default/old-root"
    assert alice.call("GET", legacy)["threads"] == [
        dict(claim, title="legacy title", claimed=False)
    ]
    assert not bob.call("GET", legacy)["threads"]
    alice.call("GET", private, status=404)
    bob.call("POST", legacy + "/claim", claim, 404)
    for _ in range(2):
        assert alice.call("POST", legacy + "/claim", claim)["claimed"]
    assert [m["id"] for m in alice.call("GET", private)["turns"]] == [
        "old-root",
        "old-last",
    ]
    bob.call("GET", private, status=404)
    alice.call("GET", legacy + "/team/old-root", status=404)
    alice.call("GET", "/api/sessions/old-root/export", status=401)

    def create(name):
        return base + "/" + alice.call("POST", base, {"name": name})["id"]

    p, q = create("confidential"), create("shared")
    guest.call("POST", base, {"name": "not allowed"}, 403)
    guest.call("GET", API + "/members", status=403)
    guest.call("GET", q, status=404)
    assert guest.call("GET", base) == {"projects": []}
    bob.call("GET", p, status=404)
    alice.call("POST", q + "/members", {"user": bid, "role": "developer"})
    assert [v["name"] for v in bob.call("GET", base)["projects"]] == ["shared"]
    bob.call("POST", q + "/members", {"user": aid, "role": "remove"}, 403)
    resource = {
        "machine": "isolated",
        "root": "/srv/repo",
        "actions": ["read", "write"],
    }
    for bad in ("/", "relative", "/srv/../private", "/srv/.git", "/srv//repo"):
        alice.call("POST", q + "/resources", dict(resource, root=bad), 400)
    r = alice.call("POST", q + "/resources", resource)
    alice.call("POST", p + "/resources", resource, 409)
    alice.call(
        "POST", q + "/resources", dict(resource, machine="second", root="/srv/other")
    )
    detail = bob.call("GET", q)
    assert len(detail["resources"]) == 2 and r["token"] not in json.dumps(detail)
    for target in [base, "/api/v1/fleet", "/api/v2/writes"]:
        s.anon.call(
            "GET", target, status=401, headers={"Authorization": "Bearer " + r["token"]}
        )
    alice.call("POST", q + "/resources/" + r["id"] + "/revoke", {})
    alice.call(
        "POST", q + "/transfer", {"user": bid, "version": detail["version"]}, 409
    )
    alice.call(
        "POST",
        q + "/transfer",
        {"user": bid, "version": alice.call("GET", q)["version"]},
    )
    assert bob.call("GET", q)["role"] == "owner"
    bob.call("POST", q + "/members", {"user": bid, "role": "remove"}, 403)
    bob.call("POST", q + "/members", {"user": aid, "role": "remove"})
    alice.call("GET", q, status=404)
    space = alice.call("POST", API + "/spaces", {"name": "other"})["id"]
    header = {"X-FunFleet-Space": space}
    alice.call("GET", p, status=404, headers=header)
    bob.call("GET", base, status=401, headers=header)
    token = alice.call(
        "POST", API + "/invitations", {"role": "member"}, headers=header
    )["invite"]
    new = s.login("only-second-space", token)
    assert new.call("GET", API + "/me")["space"] == space
    new.call("GET", p, status=404)
    old = s.login("alice", problem="old")
    old.call("POST", API + "/projects", {"name": "reauthenticate"}, 403)
    log = json.dumps(alice.call("GET", API + "/audit"))
    for private in [
        s.owner,
        BOOTSTRAP,
        CLIENT_SECRET,
        r["token"],
        token,
        resource["root"],
    ]:
        assert private not in log
    print(
        "2A05–06 project visibility, roots, ownership, roles, spaces and audit verified",
        flush=True,
    )


def main():
    with (
        tempfile.TemporaryDirectory() as temp,
        provider() as issuer,
        team_im.fixture() as model,
        team_channels.fixture() as channels,
    ):
        suite = Suite(Path(temp), issuer, model, channels)
        try:
            if "--browser" in sys.argv:
                web = Path("web").resolve()
                (suite.root / "web").symlink_to(web, target_is_directory=True)
                suite.restart()
                try:
                    subprocess.run(
                        ["node", "test/team-browser.cjs"],
                        check=True,
                        timeout=360,
                        env=dict(
                            os.environ, TEAM_URL=suite.url, TEAM_BOOTSTRAP=BOOTSTRAP
                        ),
                    )
                finally:
                    # Reuse the loopback issuer only after the first Hub stopped.
                    # A failed Flutter flow must not supply identities or bindings.
                    suite.stop()
                    root = Path(temp) / "channel-clients"
                    root.mkdir(mode=0o700)
                    (root / "web").symlink_to(web, target_is_directory=True)
                    suite = Suite(root, issuer, model, channels)
                    suite.restart()
                    team_channels.browser(suite)
                return
            suite.restart()
            # Independent stores prevent a failing scenario or exhausted user
            # quota from masking the remaining release evidence.
            if "--project-grants" in sys.argv or "--agent-grants" in sys.argv:
                suite.alice = suite.login("alice", bootstrap=BOOTSTRAP)
                suite.bob = suite.login("bob", suite.invite())
                if "--project-grants" in sys.argv:
                    team_projects.run(suite)
                else:
                    team_agent_projects.run(suite)
                    team_model_policy.run(suite)
                    team_guest_agent.run(suite)
                    team_engines.run(suite)
                return
            if "--runner" in sys.argv:
                import team_runner

                team_runner.run(suite, BIN, BOOTSTRAP)
                return
            check_migration(suite)
            check_login(suite)
            check_projects(suite)
            team_invitations.run(suite)
            team_documents.run(suite)
            team_im.run(suite)
            if "--collaboration" not in sys.argv:
                team_agent_projects.run(suite)
            print(
                "3A–4A simulated conversations, skills, memory and three-mode assistant checks passed",
                flush=True,
            )
            team_tasks.run(suite)
            team_im.check_task_memory(suite)
            team_channels.run(suite)
            team_revocation.run(suite)
            if "--collaboration" not in sys.argv:
                team_projects.run(suite)
            team_recovery.run(suite)
            print(
                "6A simulated channel pairing, routing, delivery and recovery passed",
                flush=True,
            )
        finally:
            suite.stop()


if __name__ == "__main__":
    main()
