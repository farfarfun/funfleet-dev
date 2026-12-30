"""Casdoor v4.38.0 interoperability. Run only on an isolated Actions loopback network."""

import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from http.client import HTTPConnection
from http.cookies import SimpleCookie
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlencode, urlsplit

from team import (
    API,
    BOOTSTRAP,
    CALLBACK,
    CLIENT_ID,
    CLIENT_SECRET,
    Client,
    Suite,
    query,
)

ORG = "fleet-test"
APP = "fleet-login"


def password():
    return "Ff1-" + secrets.token_hex(20)


def prepare(root, suite, users):
    cfg = root / "conf/app.conf"
    original = cfg.read_text().splitlines()
    settings = {
        "httpport": urlsplit(suite.issuer.issuer).port,
        "runmode": "prod",
        "driverName": "sqlite",
        "dataSourceName": "file:casdoor.db?cache=shared",
        "origin": suite.issuer.issuer,
        "initAdminPassword": password(),
        "ldapServerPort": 0,
        "ldapsServerPort": 0,
        "radiusServerPort": 0,
        "radiusSecret": password(),
        "enableGzip": "false",
        "initDataFile": "./init_data.json",
    }
    keep = [line for line in original if line.split("=")[0].strip() not in settings]
    cfg.write_text("\n".join(keep + [f"{k} = {v}" for k, v in settings.items()]) + "\n")
    # Only a built-in application can send a logout event to loopback.
    # The two users live exclusively in an ordinary organization.
    app = {
        "owner": "admin",
        "name": APP,
        "displayName": "FunFleet",
        "category": "Default",
        "type": "All",
        "organization": "built-in",
        "cert": "cert-built-in",
        "enablePassword": True,
        "enableSigninSession": True,
        "signinMethods": [
            {"name": "Password", "displayName": "Password", "rule": "All"}
        ],
        "externalUsers": [ORG + "/" + user for user in users],
        "clientId": CLIENT_ID,
        "clientSecret": CLIENT_SECRET,
        "tokenFormat": "JWT-Standard",
        "tokenSigningMethod": "RS256",
        "expireInHours": 1,
        "grantTypes": ["authorization_code"],
        "redirectUris": [suite.issuer.redirect],
        "backchannelLogoutUri": suite.url + API + "/auth/oidc/backchannel-logout",
    }
    app_local = dict(
        app,
        organization=ORG,
        name="local-test",
        clientId=secrets.token_hex(10),
        clientSecret=password(),
        externalUsers=[],
        backchannelLogoutUri="",
        redirectUris=[],
    )
    data = {
        "organizations": [
            {
                "owner": "admin",
                "name": ORG,
                "displayName": "Fixture",
                "passwordType": "bcrypt",
                "defaultApplication": "local-test",
            }
        ],
        "applications": [app_local, app],
        "users": [
            {
                "owner": ORG,
                "name": user,
                "displayName": "Team",
                "password": pw,
                "type": "normal-user",
            }
            for user, pw in users.items()
        ],
    }
    (root / "init_data.json").write_text(json.dumps(data))


class Browser:
    def __init__(self, suite):
        self.suite = suite
        self.hub = Client(suite)
        self.cookies = SimpleCookie()

    def casdoor(self, path, data=None):
        conn = HTTPConnection(
            "127.0.0.1", urlsplit(self.suite.issuer.issuer).port, timeout=12
        )
        try:
            headers = {
                "Content-Type": "application/json",
                "Origin": self.suite.issuer.issuer,
                "Cookie": "; ".join(f"{k}={v.value}" for k, v in self.cookies.items()),
            }
            conn.request(
                "GET" if data is None else "POST",
                path,
                None if data is None else json.dumps(data),
                headers,
            )
            response = conn.getresponse()
            assert response.status == 200, (path.split("?")[0], response.status)
            for name, value in response.getheaders():
                if name.lower() == "set-cookie":
                    self.cookies.load(value)
            return json.loads(response.read())
        finally:
            conn.close()

    def login(self, user, pw, allowed=True, **fields):
        request = self.hub.call("POST", API + "/auth/oidc/start", fields)
        target = urlsplit(request["url"])
        assert (
            request["url"].split("?")[0]
            == self.suite.issuer.issuer + "/login/oauth/authorize"
        )
        params = query(target.query)
        assert (
            params["redirect_uri"] == self.suite.issuer.redirect
            and params["code_challenge_method"] == "S256"
        )
        for original, frontend in [
            ("client_id", "clientId"),
            ("redirect_uri", "redirectUri"),
            ("response_type", "responseType"),
        ]:
            params[frontend] = params.pop(original)
        result = self.casdoor(
            "/api/login?" + urlencode(params),
            {
                "application": APP,
                "organization": ORG,
                "username": user,
                "password": pw,
                "type": "code",
                "signinMethod": "Password",
            },
        )
        if (
            result.get("status") != "ok"
            or not isinstance(result.get("data"), str)
            or not result["data"]
        ):
            # Never print a provider body, token, generated password or URL.
            known = (
                "password",
                "organization",
                "application",
                "code challenge",
                "unauthorized",
                "redirect",
                "scope",
                "user",
                "captcha",
                "session",
                "provider",
            )
            reason = str(result.get("msg", "")).lower()
            raise AssertionError(
                ("Casdoor did not issue a code", [k for k in known if k in reason])
            )
        path = (
            CALLBACK
            + "?"
            + urlencode({"code": result["data"], "state": params["state"]})
        )
        self.hub.finish(path, allowed)
        self.hub.finish(path, False)
        if not allowed:
            self.hub.call("GET", API + "/me", status=401)
            return None
        me = self.hub.call("GET", API + "/me")
        # In Casdoor, name is the profile display name, not the login handle.
        assert me["name"] == "Team"
        assert 0 < me["expires_at"] - me["server_time"] <= 900
        return me

    def logout(self, all_sessions):
        started = time.monotonic()
        result = self.casdoor(
            "/api/sso-logout?logoutAll=" + str(all_sessions).lower(), {}
        )
        assert result["status"] == "ok"
        while time.monotonic() - started < 12:
            with self.suite.db() as db:
                count = db.execute(
                    "SELECT count(*) FROM audit_log WHERE action='auth.backchannel'"
                ).fetchone()[0]
            if count >= 1 + int(all_sessions):
                self.hub.call("GET", API + "/me", status=401)
                print(
                    f"Casdoor logout all={all_sessions}, signed event to invalidation {time.monotonic() - started:.3f}s",
                    flush=True,
                )
                return
            time.sleep(0.1)
        raise AssertionError("No verified back-channel logout event")


def suspend_invitee(suite, devices, member):
    # Only the generated application in this disposable Casdoor instance.
    # Keep its administration requests separate from all user cookies.
    assert suite.issuer.issuer == "http://127.0.0.1:18920"
    admin = Browser(suite)
    query_string = urlencode(
        {"clientId": CLIENT_ID, "clientSecret": CLIENT_SECRET, "id": ORG + "/bob"}
    )

    def profile():
        response = admin.casdoor("/api/get-user?" + query_string)
        assert response["status"] == "ok", "Casdoor fixture profile read failed"
        user = response["data"]
        assert user["owner"] == ORG and user["name"] == "bob"
        return user

    user = profile()
    assert not user["isForbidden"]
    user["isForbidden"] = True
    with suite.db() as db:
        baseline = db.execute("SELECT max(seq) FROM audit_log").fetchone()[0]
    start = time.monotonic()
    response = admin.casdoor(
        "/api/update-user?columns=isForbidden&" + query_string, user
    )
    assert response["status"] == "ok", "Casdoor fixture suspension failed"
    assert profile()["isForbidden"]
    # Do not perform a sensitive mutation to force revalidation. If no
    # back-channel event arrives, let both devices refresh normally.
    while time.monotonic() - start < 61:
        with suite.db() as db:
            active = db.execute(
                "SELECT count(*) FROM login_sessions WHERE user=? AND revoked IS NULL",
                (member["id"],),
            ).fetchone()[0]
        if not active:
            break
        time.sleep(0.25)
    for device in devices:
        device.hub.call("GET", API + "/me", status=401)
        device.hub.call("GET", API + "/events", status=401)
    with suite.db() as db:
        actions = [
            row[0]
            for row in db.execute(
                "SELECT action FROM audit_log WHERE seq>? AND action IN "
                "('auth.backchannel','auth.revoked','auth.suspended') ORDER BY seq",
                (baseline,),
            )
        ]
    assert actions, "missing suspension or revocation audit"
    print(
        f"2A04 Casdoor disabled invitee, both devices rejected at "
        f"{time.monotonic() - start:.3f}s, audit {actions}"
    )


def run(root, hub):
    assert [name for _, name in socket.if_nameindex()] == ["lo"] and os.geteuid() != 0
    issuer = SimpleNamespace(issuer="http://127.0.0.1:18920")
    suite = Suite(hub, issuer, SimpleNamespace(env={}))
    users = {"alice": password(), "bob": password()}
    prepare(root, suite, users)
    proc = subprocess.Popen(
        [root / "casdoor"],
        cwd=root,
        env={"HOME": str(root), "PATH": "/usr/bin:/bin"},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
    )
    try:
        first, second, invited, third = [Browser(suite) for _ in range(4)]
        for _ in range(600):
            assert proc.poll() is None, "Casdoor could not initialize"
            try:
                info = first.casdoor("/.well-known/openid-configuration")
                break
            except ConnectionRefusedError:
                time.sleep(0.1)
        else:
            raise AssertionError("Casdoor did not start")
        assert (
            info["issuer"] == issuer.issuer
            and info["jwks_uri"] == issuer.issuer + "/.well-known/jwks"
        )
        print("Casdoor v4.38.0 discovery verified", flush=True)
        suite.restart()
        me = first.login("alice", users["alice"], bootstrap=BOOTSTRAP)
        assert me["role"] == "owner"
        suite.alice = first.hub
        Browser(suite).login("bob", users["bob"], allowed=False)
        other = invited.login("bob", users["bob"], invite=suite.invite())
        assert other["role"] == "member" and other["id"] != me["id"]
        for device in [second, third]:
            assert device.login("alice", users["alice"])["id"] == me["id"]
        print(
            "2A02–03 official authorization code, PKCE, signed tokens, invitation, replay and independent devices passed",
            flush=True,
        )
        first.logout(False)
        second.hub.call("GET", API + "/me")
        third.hub.call("GET", API + "/me")
        second.logout(True)
        third.hub.call("GET", API + "/me", status=401)
        invited.hub.call("GET", API + "/me")
        print("2A04 official issuer sid and subject-wide logout passed", flush=True)

        # Repeat against the unified workspace with an empty, independent
        # directory. Keep the registered callback and the issuer unchanged.
        suite.stop()
        suite.root = hub / "unified"
        suite.root.mkdir(mode=0o700)
        del suite.env["FUNFLEET_TEAM_LEGACY_GRANTS"], suite.env["FUNFLEET_NAMESPACES"]
        suite.env["FUNFLEET_LOGIN"] = "casdoor"
        suite.restart()
        first, second, third, invited = [Browser(suite) for _ in range(4)]
        assert suite.anon.call("GET", API + "/capabilities")["bindingRequired"]
        me = first.login("alice", users["alice"], bootstrap=BOOTSTRAP)
        assert (
            me["console"]
            and not suite.anon.call("GET", API + "/capabilities")["bindingRequired"]
        )
        suite.alice = first.hub
        member = invited.login("bob", users["bob"], invite=suite.invite())
        assert not member["console"] and member["id"] != me["id"]
        devices = [first, second, third]
        profiles = [me] + [b.login("alice", users["alice"]) for b in devices[1:]]
        assert {p["id"] for p in profiles} == {me["id"]}
        assert len({p["session"] for p in profiles}) == 3

        def console(browser, profile, status):
            browser.hub.call(
                "GET",
                "/api/v1/fleet",
                status=status,
                headers={"X-FunFleet-Session": profile["session"]},
            )

        for device, profile in zip(devices, profiles):
            console(device, profile, 200)
        console(invited, member, 403)
        first.logout(False)
        console(first, me, 401)
        console(second, profiles[1], 200)
        console(third, profiles[2], 200)
        second.logout(True)
        for device, profile in zip(devices, profiles):
            console(device, profile, 401)
            device.hub.call("GET", API + "/me", status=401)
        assert invited.hub.call("GET", API + "/me")["id"] == member["id"]
        console(invited, member, 403)
        print(
            "2A02–04 unified console and team both followed Casdoor sid and subject logout"
        )
        owner = Browser(suite)
        signed_in = owner.login("alice", users["alice"])
        other = Browser(suite)
        profile = other.login("bob", users["bob"])
        assert profile["id"] == member["id"] and profile["session"] != member["session"]
        assert invited.hub.call("GET", API + "/me")["id"] == member["id"]
        suspend_invitee(suite, [invited, other], member)
        assert owner.hub.call("GET", API + "/me")["id"] == me["id"]
        console(owner, signed_in, 200)
    finally:
        suite.stop()
        proc.terminate()
        proc.wait(timeout=10)


if __name__ == "__main__":
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as temp:
        run(Path(sys.argv[1]).resolve(), Path(temp))
