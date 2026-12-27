"""Run on GitHub Actions with an isolated mock agent and temporary database."""
import json
import os
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

binary = Path("target/debug/funfleet").resolve()
admin, node, other = (uuid.uuid4().hex for _ in range(3))


def api(path, token=admin, data=None):
    req = urllib.request.Request(
        f"http://127.0.0.1:7310/api/v1/{path}",
        data=json.dumps(data).encode() if data is not None else None,
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=3) as response:
        return json.load(response)


def until(condition):
    for _ in range(80):
        try:
            if condition():
                return
        except urllib.error.URLError:
            pass
        time.sleep(0.25)
    raise AssertionError("condition timed out")


with tempfile.TemporaryDirectory() as directory:
    mock = Path(directory) / "codex"
    mock.write_text("""#!/bin/sh
[ "$1" = --version ] && exit 0
[ -z "$FUNFLEET_RUNNER_TOKEN" ] || exit 1
/bin/cat
""")
    mock.chmod(0o755)
    processes = []
    try:
        processes.append(subprocess.Popen([binary, "hub"], cwd=directory, env={
            "FUNFLEET_TOKEN": admin, "FUNFLEET_RUNNERS": json.dumps({"alpha": node, "beta": other})}))
        until(lambda: api("fleet"))
        try:
            api("fleet", node)
            raise AssertionError("runner read the console")
        except urllib.error.HTTPError as exc:
            assert exc.code == 401
        poll = {"agents": ["codex"], "busy": False}
        assert api("poll", node, poll) is None
        task = dict(id=str(uuid.uuid4()), machine="alpha", agent="codex", prompt="hello 智舰")
        for _ in range(2):
            assert api("sessions", admin, task)["id"] == task["id"]
        assert api("poll", other, poll) is None
        processes.append(subprocess.Popen([binary, "runner", "start", directory],
            cwd=directory, env={"FUNFLEET_RUNNER_TOKEN": node, "PATH": directory}))
        until(lambda: api("fleet")["sessions"][0]["state"] == "done")
        sessions = api("fleet")["sessions"]
        assert len(sessions) == 1 and sessions[0]["output"] == task["prompt"]
    finally:
        for process in reversed(processes):
            process.terminate()
            process.wait(timeout=5)
