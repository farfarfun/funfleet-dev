"""Exercise the installed release and team proxy without following the issuer URL."""

import json
import os
import secrets
import ssl
import subprocess
import time
from contextlib import closing
from http.client import HTTPConnection, HTTPSConnection
from http.cookies import SimpleCookie
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlencode, urlsplit

from release import Site, service
from release_https import temporary_https

AUTH = "/api/v2/auth/oidc"
ISSUER = "https://id.farfarfun.com"


def authorization(site, env):
    with closing(
        HTTPSConnection("funfleet.test", 8443, context=site.context, timeout=8)
    ) as client:
        client.request(
            "POST",
            AUTH + "/start",
            json.dumps({"bootstrap": env["FUNFLEET_TEAM_BOOTSTRAP"]}),
            {"Origin": site.tls.url, "Content-Type": "application/json"},
        )
        res = client.getresponse()
        assert res.status == 200 and "no-store" in res.getheader("Cache-Control", "")
        assert res.getheader("Referrer-Policy") == "no-referrer"
        flow = SimpleCookie(res.getheader("Set-Cookie"))["__Host-ff_team_flow"]
        assert flow["secure"] and flow["httponly"] and flow["samesite"] == "Lax"
        assert flow["path"] == "/" and not flow["domain"]
        url = json.load(res)["url"]
        assert url.split("?")[0] == ISSUER + "/login/oauth/authorize"
        fields = parse_qs(urlsplit(url).query)
        assert fields["redirect_uri"] == [site.tls.url + AUTH + "/callback"]
        assert fields["code_challenge_method"] == ["S256"] and fields["nonce"]
        assert fields["prompt"] == ["login"] and fields["max_age"] == ["900"]
        assert env["FUNFLEET_TEAM_BOOTSTRAP"] not in url
        assert env["FUNFLEET_OIDC_CLIENT_SECRET"] not in url
        query = urlencode({"state": fields["state"][0], "error": "access_denied"})
        client.request(
            "GET",
            AUTH + "/callback?" + query,
            headers={"Cookie": flow.OutputString().split(";")[0]},
        )
        res = client.getresponse()
        assert (
            res.status == 302
            and res.getheader("Location") == "/?team=1&error=AUTH_REQUIRED"
        )
        assert "Max-Age=0" in res.getheader("Set-Cookie")
        res.read()
        return (flow.value, fields["state"][0])


def limited(site, path, unauthorized):
    with closing(
        HTTPSConnection("funfleet.test", 8443, context=site.context, timeout=8)
    ) as conn:
        for n in range(18):
            conn.request(
                "POST",
                path,
                '{"bootstrap":"invalid"}' if path == AUTH + "/start" else "{}",
                {
                    "Origin": site.tls.url,
                    "Content-Type": "application/json",
                    "X-Forwarded-For": f"192.0.2.{n}",
                },
            )
            response = conn.getresponse()
            payload = response.read()
            if response.status == 429:
                assert response.getheader("Retry-After") == "60"
                assert json.loads(payload) == {"error": "RATE_LIMITED"} and n > 0
                return
            assert response.status == unauthorized, (path, n, response.status)
    raise AssertionError("Expected a proxy rate limit")


def ready(proc):
    for _ in range(100):
        assert proc.poll() is None
        try:
            with closing(HTTPConnection("127.0.0.1", 8820, timeout=3)) as conn:
                conn.request("GET", "/health")
                assert conn.getresponse().status == 200
                break
        except ConnectionRefusedError:
            time.sleep(0.05)
    else:
        raise TimeoutError("Team Hub did not listen on port 8820")


def verify(home, tls):
    def secret():
        return secrets.token_hex(32)

    site = Site(tls)
    env = {
        "FUNFLEET_PORT": "8820",
        "FUNFLEET_TOKEN": secret(),
        "FUNFLEET_RUNNERS": json.dumps({"unused": secret()}),
        "FUNFLEET_TEAM_ORIGIN": tls.url,
        "FUNFLEET_OIDC_CLIENT_ID": "team-release",
        "FUNFLEET_OIDC_CLIENT_SECRET": secret(),
        "FUNFLEET_TEAM_BOOTSTRAP": secret(),
        "FUNFLEET_TEAM_TEST": "1",
        "FUNFLEET_TEAM_MODEL_URL": "https://model.invalid/v1/responses",
        "FUNFLEET_TEAM_CHAT_URL": "https://model.invalid/v1/chat/completions",
        "FUNFLEET_CHANNEL_TEST": secret(),
    }
    for bad in (
        {"FUNFLEET_TEAM_ORIGIN": "http://127.0.0.1:8820"},
        {"FUNFLEET_OIDC_ISSUER": "http://127.0.0.1:8821"},
        {"FUNFLEET_TEAM_BOOTSTRAP": env["FUNFLEET_TOKEN"]},
        {"FUNFLEET_OIDC_CLIENT_SECRET": env["FUNFLEET_TOKEN"]},
        *(
            {"FUNFLEET_TEAM_MODEL_KEY": credential}
            for credential in (
                env["FUNFLEET_TOKEN"],
                json.loads(env["FUNFLEET_RUNNERS"])["unused"],
                env["FUNFLEET_OIDC_CLIENT_SECRET"],
                env["FUNFLEET_TEAM_BOOTSTRAP"],
                env["FUNFLEET_CHANNEL_TEST"],
            )
        ),
    ):
        result = subprocess.run(
            [home / "current/funfleet", "hub"],
            cwd=home,
            env={**env, **bad},
            capture_output=True,
            timeout=6,
            check=False,
        )
        assert result.returncode != 0 and not (home / "funfleet.team.sqlite").exists()
        if "FUNFLEET_TEAM_MODEL_KEY" in bad:
            assert bad["FUNFLEET_TEAM_MODEL_KEY"].encode() not in result.stderr
    log = home / "hub.log"
    with service(home, ["hub"], env, log) as proc:
        ready(proc)
        caps = site.request("/api/v2/capabilities")
        assert caps == {
            "team": True,
            "origin": tls.url,
            "channels": False,
            "discussion": False,
            "engines": ["codex"],
        }
        site.request("/api/v2/capabilities", source="127.0.0.2", status=403)
        for path in [
            "/health",
            "/api/v1/fleet",
            "/api/sessions/old-root/export",
            "/api/auth",
            "/api/v2/writes",
            "/api/v2/runner/writes/claim",
            "/passkey/callback",
            "/api/v2/unknown",
            "/callbacks/wechat/unused",
        ]:
            site.request(path, token=env["FUNFLEET_TOKEN"], status=404)
        for provider in ["telegram", "dingtalk"]:
            site.request(f"/callbacks/{provider}/unused", status=405)
        for path in [
            "/api/v2/me",
            "/api/v2/projects",
            "/api/v2/projects/hidden/model-policy",
            "/api/v2/audit/health",
            "/api/v2/tasks",
            "/api/v2/conversations",
        ]:
            site.request(path, token=env["FUNFLEET_TOKEN"], status=401)
        site.request(
            "/api/v2/runner/team/claim",
            token=env["FUNFLEET_TOKEN"],
            data={"machine": "unused", "root": "/srv/project"},
            status=401,
        )
        site.request(AUTH + "/start", data={}, status=403)
        site.request(
            AUTH + "/start",
            data={},
            headers={"Origin": "https://wrong.test"},
            status=403,
        )
        for name in [
            "index.html",
            "main.dart.js",
            "channels/telegram/index.html",
            "channels/dingtalk/index.html",
            "channels/chat.js",
            "channels/wechat/lib/hub.js",
        ]:
            assert (
                site.request("/" + name, raw=True)
                == (home / "current/web" / name).read_bytes()
            )
        flow, state = authorization(site, env)
        limited(site, AUTH + "/start", 403)
        limited(site, "/api/v2/conversations/hidden/attachments", 401)
        assert site.request("/api/v2/capabilities") == caps
        assert (home / "funfleet.team.sqlite").stat().st_mode & 0o077 == 0
    # Check the installed build's capability flags only. No model calls.
    gateway_key = secret()
    with service(
        home, ["hub"], dict(env, FUNFLEET_TEAM_MODEL_KEY=gateway_key), log
    ) as proc:
        ready(proc)
        assert site.request("/api/v2/capabilities") == dict(
            caps, discussion=True, engines=["codex", "chat"]
        )
    logs = "".join(
        p.read_text()
        for p in [log, tls.ca.parent / "access.log", tls.ca.parent / "error.log"]
    )
    for item in (
        env["FUNFLEET_TOKEN"],
        env["FUNFLEET_OIDC_CLIENT_SECRET"],
        env["FUNFLEET_TEAM_BOOTSTRAP"],
        gateway_key,
        flow,
        state,
    ):
        assert item not in logs
    print(
        "Team release: 8820, restricted HTTPS, secure OIDC start/cancel, dedicated model key, old routes denied, packaged channels and IP limits verified",
        flush=True,
    )
    return site, env, caps


if __name__ == "__main__":
    os.umask(0o077)
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "current").symlink_to(
            Path(os.environ["FUNFLEET_HOME"]) / "current", target_is_directory=True
        )
        with temporary_https(
            root / "nginx", root / "current/web", 8820, team=True
        ) as endpoint:
            previous, env, caps = verify(root, endpoint)
        with temporary_https(
            root / "renewed", root / "current/web", 8820, team=True
        ) as renewed:
            assert renewed.spki != previous.tls.spki
            try:
                previous.request("/api/v2/capabilities")
            except ssl.SSLCertVerificationError:
                pass
            else:
                raise AssertionError("Old team CA still accepted")
            with service(root, ["hub"], env, root / "restart.log") as process:
                ready(process)
                site = Site(renewed)
                assert site.request("/api/v2/capabilities") == caps
                site.request("/api/v1/fleet", status=404)
                authorization(site, env)
            print(
                "Team TLS renewal and restart on the same 8820 Hub verified", flush=True
            )
