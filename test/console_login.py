"""Local OIDC integration with a signed loopback issuer and no real accounts."""

from contextlib import closing, contextmanager
from pathlib import Path
from http.client import HTTPConnection
import sqlite3
import shutil
import subprocess
import tempfile
import time
from types import SimpleNamespace
import uuid

from team import BIN, BOOTSTRAP, Client, Suite, provider

START = "/api/v2/auth/oidc/start"
CAP = "/api/v2/capabilities"
ME = "/api/v2/me"
FLEET = "/api/v1/fleet"
SESSIONS = "/api/v1/sessions"


@contextmanager
def running(s, *, token=False):
    env = dict(s.env)
    if token:
        del env["FUNFLEET_TEAM_ORIGIN"]
    else:
        env["FUNFLEET_LOGIN"] = "casdoor"
    proc = subprocess.Popen([BIN, "hub"], cwd=s.root, env=env)
    try:
        for _ in range(100):
            assert proc.poll() is None
            try:
                Client(s).call("GET", "/health")
                break
            except ConnectionRefusedError:
                time.sleep(0.05)
        else:
            raise TimeoutError("Hub did not start")
        yield
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def fixture(root, issuer):
    s = Suite(root, issuer, SimpleNamespace(env={}))
    del s.env["FUNFLEET_TEAM_LEGACY_GRANTS"], s.env["FUNFLEET_NAMESPACES"]
    return s


def finish(client, path, success=True):
    res, _ = client.request("GET", path, status=302)
    location = res.getheader("Location")
    assert (location == "/") if success else ("error=" in location)


def exercise(s):
    browser = Client(s)
    owner = {"Authorization": "Bearer " + s.owner}
    machine = {"Authorization": "Bearer " + s.worker}
    with running(s, token=True):
        login = browser.call("POST", "/api/auth", {"accessToken": s.owner})
        local = login["user"]["id"]
        assert uuid.UUID(local)
        browser.call(
            "GET", FLEET, headers={"Authorization": "Bearer " + login["token"]}
        )
        browser.call(
            "POST", "/api/v1/poll", dict(agents=["codex"], busy=False), headers=machine
        )
    with running(s):
        assert browser.call("GET", CAP)["bindingRequired"]
        browser.call("POST", "/api/auth", {"accessToken": s.owner}, 405)
        browser.call("POST", "/api/pairing", {}, 405, owner)
        browser.call("GET", FLEET, status=401, headers=owner)
        browser.call("GET", FLEET, status=401, headers=machine)
        browser.call("GET", "/api/v1/runner", status=401, headers=owner)
        browser.call("GET", "/api/v1/runner", headers=machine)
        for data in [{}, {"bootstrap": s.owner}, {"invite": BOOTSTRAP}]:
            browser.call("POST", START, data, 403)
        finish(
            browser,
            browser.start("same-a", problem="nonce", bootstrap=BOOTSTRAP),
            False,
        )
        second = Client(s)
        race = second.start("same-b", bootstrap=BOOTSTRAP)
        finish(browser, browser.start("same-a", bootstrap=BOOTSTRAP))
        finish(second, race, False)
        second.call("GET", ME, status=401)
        assert not browser.call("GET", CAP)["bindingRequired"]
        browser.call("POST", START, {"bootstrap": BOOTSTRAP}, 403)
        profile = browser.call("GET", ME)
        assert (
            profile["id"] == local and profile["role"] == "owner" and profile["console"]
        )
        assert profile["space"] == "default"
        assert len(browser.call("GET", "/api/v2/members")["members"]) == 1
        headers = {"X-FunFleet-Session": profile["session"]}
        browser.call("GET", FLEET, status=401)
        browser.call("GET", FLEET, status=401, headers={"X-FunFleet-Session": "wrong"})
        browser.call(
            "POST", "/api/v1/poll", dict(agents=["codex"], busy=False), headers=machine
        )
        assert (
            browser.call("GET", FLEET, headers=headers)["machines"][0]["name"] == "old"
        )
        data = dict(id=str(uuid.uuid4()), agent="codex", machine="old", prompt="first")
        browser.call(
            "POST", SESSIONS, data, 403, {**headers, "Origin": "https://other.invalid"}
        )
        browser.call("POST", SESSIONS, data, headers=headers)
        assert (
            browser.call("GET", "/api/v1/runner", headers=machine)["tasks"][0]["id"]
            == data["id"]
        )
        old = browser.cookie
        with closing(HTTPConnection("127.0.0.1", s.port, timeout=4)) as stream:
            stream.request("GET", "/api/v1/events", headers={**headers, "Cookie": old})
            with stream.getresponse() as response:
                assert response.status == 200
                assert response.readline().startswith(b"id:")
                browser.call("POST", "/api/v2/auth/logout", {}, headers=headers)
                response.read()
        browser.cookie = old
        browser.call("GET", FLEET, status=401, headers=headers)
    del s.env["FUNFLEET_TEAM_BOOTSTRAP"]
    with running(s):
        assert not browser.call("GET", CAP)["bindingRequired"]
        finish(second, second.start("same-b"), False)
        finish(browser, browser.start("same-a"))
        assert browser.call("GET", ME)["id"] == local
        browser.call("GET", FLEET, status=401, headers=headers)
        invitation = browser.call("POST", "/api/v2/invitations", {"role": "member"})[
            "invite"
        ]
        finish(second, second.start("same-b", invite=invitation))
        other = second.call("GET", ME)["id"]
        assert other != local
        assert len(browser.call("GET", "/api/v2/members")["members"]) == 2
        # No back-channel event or mutation. The normal profile refresh must
        # notice suspension, revoke both devices and preserve the other member.
        third = Client(s)
        finish(third, third.start("same-a"))
        active = {"X-FunFleet-Session": third.call("GET", ME)["session"]}
        third.call("GET", FLEET, headers=active)
        s.issuer.offline = True
        third.call("POST", SESSIONS, data, 503, active)
        s.issuer.offline = False
        s.issuer.disabled.add("same-a")
        start = time.monotonic()
        assert browser.call("GET", ME)["id"] == local
        time.sleep(61)
        browser.call("GET", ME, status=401)
        third.call("GET", ME, status=401)
        third.call("GET", FLEET, status=401, headers=active)
        assert second.call("GET", ME)["id"] == other
        s.issuer.disabled.clear()
        third.call("GET", FLEET, status=401, headers=active)
        print(
            f"2A04 simulated suspension detected by profile refresh at {time.monotonic()-start:.2f}s"
        )
    with sqlite3.connect(s.root / "funfleet.team.sqlite") as db:
        assert db.execute("SELECT count(*) FROM users").fetchone() == (2,)
        assert db.execute(
            "SELECT user FROM oidc_subjects WHERE subject='same-a'"
        ).fetchone() == (local,)
        db.execute("UPDATE users SET enabled=0 WHERE id=?", (local,))
    with running(s):
        finish(second, second.start("same-b"))
        profile = second.call("GET", ME)
        assert (
            profile["id"] == other
            and not profile["console"]
            and profile["role"] == "member"
        )
        second.call(
            "GET", FLEET, status=403, headers={"X-FunFleet-Session": profile["session"]}
        )
        finish(browser, browser.start("same-a"), False)
        browser.call("GET", ME, status=401)
        browser.call("GET", "/api/v1/runner", headers=machine)
    with running(s, token=True):
        browser.call("POST", "/api/auth", {"accessToken": s.owner}, 403)
        browser.call("GET", FLEET, status=401, headers=owner)
    print(
        "Passed local ID, exclusive login, binding race, origin, first message, logout, restart and disabled user"
    )


def paired_restore(root, issuer):
    """Only synthetic, idle Hubs. Never start a real backup in this fixture."""

    def workspace(label):
        directory = root / label
        directory.mkdir(mode=0o700)
        return fixture(directory, issuer)

    console = "funfleet.sqlite"
    team = "funfleet.team.sqlite"
    source = workspace("source")
    original = Client(source)
    with running(source):
        finish(original, original.start("restore-owner", bootstrap=BOOTSTRAP))
        before = original.call("GET", ME)
        assert before["console"]
        room = original.call(
            "POST", "/api/v2/conversations", {"kind": "group", "name": "saved"}
        )
        thread = "/api/v2/conversations/" + room["id"] + "/messages"
        saved = original.call(
            "POST", thread, {"client_msg_id": str(uuid.uuid4()), "text": "saved"}
        )

    # Bind the same external subject to a different installation. Even the
    # same issuer and subject must not authorize mixing internal account IDs.
    other = workspace("other")
    with running(other):
        client = Client(other)
        finish(client, client.start("restore-owner", bootstrap=BOOTSTRAP))
        assert client.call("GET", ME)["id"] != before["id"]
    mixed = workspace("mixed")
    shutil.copy2(source.root / console, mixed.root / console)
    shutil.copy2(other.root / team, mixed.root / team)
    result = subprocess.run(
        [BIN, "hub"],
        cwd=mixed.root,
        env=dict(mixed.env, FUNFLEET_LOGIN="casdoor"),
        capture_output=True,
        timeout=6,
    )
    assert (
        result.returncode != 0
        and b"console and team databases do not match" in result.stderr
    )

    restored = workspace("restored")
    for name in (console, team):
        path = source.root / name
        assert not list(source.root.glob(name + "-*"))
        shutil.copy2(path, restored.root / name)
        with closing(sqlite3.connect(restored.root / name)) as db:
            assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    del restored.env["FUNFLEET_TEAM_BOOTSTRAP"]
    with running(restored):
        client = Client(restored)
        assert not client.call("GET", CAP)["bindingRequired"]
        client.cookie = original.cookie
        client.call("GET", ME, status=401)
        client.call(
            "GET", FLEET, status=401, headers={"X-FunFleet-Session": before["session"]}
        )
        finish(client, client.start("restore-owner"))
        after = client.call("GET", ME)
        assert after["id"] == before["id"] and after["session"] != before["session"]
        client.call("GET", FLEET, headers={"X-FunFleet-Session": after["session"]})
        assert client.call("GET", thread)["messages"][0]["id"] == saved["id"]
    print(
        "6A08 offline pair, cross-install mismatch refusal, login renewal and history verified"
    )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, provider() as issuer:
        exercise(fixture(Path(tmp), issuer))
        paired_restore(Path(tmp), issuer)
