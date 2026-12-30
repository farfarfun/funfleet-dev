"""Exercise a packaged native Hub on the platform that built it."""
import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

binary = Path(sys.argv[1]).resolve()
assert "runner start" in subprocess.check_output([binary, "--help"], text=True)
with tempfile.TemporaryDirectory() as root:
    env = dict(os.environ, FUNFLEET_TOKEN=secrets.token_hex(32),
               FUNFLEET_RUNNERS=json.dumps({"desktop": secrets.token_hex(32)}))
    packaged = (binary.parent / "web/index.html").is_file()
    if packaged:
        (Path(root) / "web").symlink_to(binary.parent / "web", target_is_directory=True)
    started = time.monotonic()
    hub = subprocess.Popen([binary, "hub"], cwd=root, env=env)
    try:
        # The Hub binds its socket before running the SQLite migrations.
        # A connection may succeed while the first response is still pending.
        deadline = started + 15
        while (remaining := deadline - time.monotonic()) > 0:
            assert hub.poll() is None, f"Hub exited during startup ({hub.returncode})"
            try:
                with urllib.request.urlopen("http://127.0.0.1:7310/health", timeout=min(2, remaining)) as result:
                    assert json.load(result)["status"] == "ok"
                    print(f"Native Hub ready after {time.monotonic() - started:.2f}s")
                    break
            except urllib.error.URLError as error:
                if not isinstance(error.reason, (ConnectionRefusedError, TimeoutError)):
                    raise
            except TimeoutError:
                pass
            time.sleep(min(0.2, max(0, deadline - time.monotonic())))
        else:
            raise AssertionError("Hub did not become ready within 15s")
        if packaged:
            with urllib.request.urlopen("http://127.0.0.1:7310/", timeout=5) as result:
                assert result.read() == (binary.parent / "web/index.html").read_bytes()
            fixture = Path(root) / "codex"
            fixture.write_text('#!/bin/sh\n[ "$1" = --version ]\n')
            fixture.chmod(0o700)
            config = dict(PATH=root, HOME=root, FUNFLEET_CODEX_ONLY="1",
                          FUNFLEET_RUNNER_TOKEN=json.loads(env["FUNFLEET_RUNNERS"])["desktop"])
            request = urllib.request.Request("http://127.0.0.1:7310/api/v1/fleet",
                headers={"Authorization": "Bearer " + env["FUNFLEET_TOKEN"]})
            runner = subprocess.Popen([binary, "runner", "start-sync", root], cwd=root, env=config)
            try:
                for _ in range(50):
                    assert runner.poll() is None
                    with urllib.request.urlopen(request, timeout=3) as response:
                        machines = json.load(response)["machines"]
                    if machines:
                        assert machines[0]["agents"] == ["codex"] and not machines[0]["writeIsolation"]
                        break
                    time.sleep(0.2)
                else:
                    raise AssertionError("Runner failed to register")
            finally:
                runner.terminate()
                runner.wait(timeout=10)
        data = subprocess.check_output([binary, "ping-peer", "--list"], env=env, timeout=10)
        assert json.loads(data) == []
        def post(route, body, token):
            req=urllib.request.Request("http://127.0.0.1:7310/api/v1/"+route,
                data=json.dumps(body).encode(),headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=5) as result:
                return json.load(result)
        post("poll",dict(agents=["codex"],busy=False),json.loads(env["FUNFLEET_RUNNERS"])["desktop"])
        thread=str(uuid.uuid4())
        post("sessions",dict(id=thread,agent="codex",machine="desktop",prompt="fixture"),env["FUNFLEET_TOKEN"])
        def jobs():
            return json.loads(subprocess.check_output([binary,"job","list",thread],env=env,timeout=10))["jobs"]
        target=subprocess.Popen([sys.executable,"-c","import time; time.sleep(60)"])
        try:
            watcher=subprocess.Popen([binary,"job","attach",thread,"process","--pid",str(target.pid),
                                      "--progress","unknown","--label","watch"],env=env)
            for _ in range(50):
                assert watcher.poll() is None
                if jobs():
                    break
                time.sleep(0.2)
            assert jobs()[0]["status"]=="running"
        finally:
            target.terminate()
            target.wait(timeout=10)
        assert watcher.wait(timeout=10)==0
        assert jobs()[0]["status"]=="completed"
        log=Path(root)/"detach.log"
        subprocess.run([binary,"job","run",thread,"detached","--progress","unknown","--label","detached",
            "--detach","--detach-log",log,"--",sys.executable,"-c","print('finished')"],env=env,check=True,timeout=20)
        for _ in range(50):
            if any(row["key"]=="detached" and row["status"]=="completed" for row in jobs()):
                break
            time.sleep(0.2)
        else:
            raise AssertionError("detached command did not complete")
        assert "finished" in log.read_text()
    finally:
        hub.terminate()
        hub.wait(timeout=10)
