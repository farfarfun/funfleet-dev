"""Exercise the native Hub and the offline backup lock without contacting Casdoor."""

import errno
import fcntl
import json
import secrets
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlsplit


def run(binary, root):
    db = root / "funfleet.team.sqlite"
    origin = "https://fleet.example.com"
    env = {
        "FUNFLEET_TOKEN": secrets.token_hex(32),
        "FUNFLEET_RUNNERS": json.dumps({"local": secrets.token_hex(32)}),
        "FUNFLEET_TEAM_ORIGIN": origin,
        "FUNFLEET_OIDC_CLIENT_ID": "macos-team",
        "FUNFLEET_OIDC_CLIENT_SECRET": secrets.token_hex(32),
        "FUNFLEET_TEAM_BOOTSTRAP": secrets.token_hex(32),
        "FUNFLEET_PORT": "18871",
    }
    cmd = [binary, "hub"]
    for _ in range(2):
        proc = subprocess.Popen(cmd, cwd=root, env=env)
        try:
            with closing(HTTPConnection("127.0.0.1", 18871, timeout=5)) as client:
                for attempt in range(120):
                    assert proc.poll() is None
                    try:
                        client.request("GET", "/api/v2/capabilities")
                        break
                    except ConnectionRefusedError:
                        client.close()
                        time.sleep(0.05)
                else:
                    raise TimeoutError("Hub startup")
                features = json.load(client.getresponse())
                assert features["team"] and features["origin"] == origin
                client.request(
                    "POST",
                    "/api/v2/auth/oidc/start",
                    json.dumps({"bootstrap": env["FUNFLEET_TEAM_BOOTSTRAP"]}),
                    {"Origin": origin, "Content-Type": "application/json"},
                )
                response = client.getresponse()
                assert response.status == 200
                params = parse_qs(urlsplit(json.load(response)["url"]).query)
                assert params["redirect_uri"] == [origin + "/api/v2/auth/oidc/callback"]
                assert params["code_challenge_method"] == ["S256"]
            duplicate = subprocess.run(
                cmd,
                cwd=root,
                env=dict(env, FUNFLEET_PORT="18872"),
                capture_output=True,
                timeout=8,
            )
            assert duplicate.returncode and b"team database already in use" in duplicate.stderr
            with db.open("rb") as lock:
                try:
                    fcntl.lockf(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
                except OSError as error:
                    assert error.errno in (errno.EACCES, errno.EAGAIN)
                else:
                    raise AssertionError("Offline backup could enter the live database")
        finally:
            proc.terminate()
            proc.wait(timeout=5)
        with closing(sqlite3.connect(db)) as conn:
            assert conn.execute("PRAGMA integrity_check").fetchone() == ("ok",)
            assert conn.execute("PRAGMA user_version").fetchone() == (4,)
    print("macOS team startup, authorization, duplicate refusal, offline lock and restart passed")


if __name__ == "__main__":
    with TemporaryDirectory() as private:
        run(Path(sys.argv[1]).resolve(), Path(private))
