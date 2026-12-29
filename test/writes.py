"""Exercise the independent write lifecycle in a disposable Hub on Actions."""
import json
import os
import sqlite3
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

binary = Path("target/debug/funfleet").resolve()
owner, runner, member, worker = (uuid.uuid4().hex for _ in range(4))
writes = "/api/v2/writes"
poll = dict(agents=["codex"], busy=False, project=True, write_isolation=True, workspaces=["default", "other"])


def unique():
    return str(uuid.uuid4())


def api(path, body=None, who=owner, status=200):
    req = urllib.request.Request(
        "http://127.0.0.1:7310" + path,
        headers={"Authorization": "Bearer " + who, "Content-Type": "application/json"},
        data=json.dumps(body).encode() if body is not None else None,
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            assert response.status == status, (path, response.status, status)
            return json.load(response)
    except urllib.error.HTTPError as error:
        assert error.code == status, (path, error.code, status)


@contextmanager
def hub(root, enabled=True):
    env = dict(FUNFLEET_TOKEN=owner, FUNFLEET_RUNNERS=json.dumps({"alpha": runner}),
               FUNFLEET_NAMESPACES=json.dumps({"member": dict(token=member, runners={"beta": worker})}))
    if enabled:
        env["FUNFLEET_WRITES"] = "1"
    with subprocess.Popen([binary, "hub"], cwd=root, env=env) as process:
        try:
            for _ in range(100):
                assert process.poll() is None
                try:
                    api("/api/v1/fleet")
                    break
                except urllib.error.URLError:
                    time.sleep(0.1)
            else:
                raise AssertionError("Hub did not start")
            yield
        finally:
            process.terminate()


def verify_approval(root):
    with hub(root, False):
        api("/api/v1/poll", poll, runner)
        sid = api("/api/machines/alpha/spawn", dict(agent="codex", directory="default"))["sessionId"]
        scope = dict(thread=sid, machine="alpha", workspace="default", path="src/main.rs",
                     head="a"*40, digest="b"*64, prompt="fix one file", model="gpt-5.4")
        body = dict(id=unique(), scope=scope)
        api(writes, body, status=403)
    with hub(root):
        api("/api/v1/poll", poll, runner)
        for path in ("../secret", "/etc/passwd", ".git/config", ".env", "a//b", "x/.github/ci"):
            api(writes, dict(body, scope=dict(scope, path=path)), status=400)
        for key, value in [("machine","beta"), ("workspace","other")]:
            api(writes, dict(body, scope=dict(scope, **{key:value})), status=409)
        task = api(writes, body)
        path = writes + "/" + task["id"]
        assert task["state"] == "requested" and task["scope"] == scope
        assert api(writes, body) == api(path) == task
        approve = path + "/approve"
        confirm = dict(generation=task["generation"], scope=scope)
        for who, status in ((runner,401), (member,403), (worker,401)):
            api(writes, body, who, status)
            api(path, None, who, status)
            api(approve, confirm, who, status)
        for key, value in [("machine","beta"), ("workspace","other"), ("model","gpt-5"),
                           ("head","f"*40), ("digest","c"*64), ("path","other.rs"), ("prompt","different")]:
            edited = dict(scope, **{key:value})
            api(writes, dict(body, scope=edited), status=409)
            api(approve, dict(confirm, scope=edited), status=409)
        api(approve, dict(confirm, generation=0), status=409)
        api("/api/v1/poll", dict(poll, agents=[]), runner)
        api(approve, confirm, status=409)
        api("/api/v1/poll", poll, runner)
        with ThreadPoolExecutor(4) as pool:
            approved = list(pool.map(lambda _:api(approve, confirm), range(4)))
        assert approved == [dict(task, state="approved")]*4
        assert api("/api/v1/poll", poll, runner) is None
        expired = unique()
        with sqlite3.connect(Path(root)/"funfleet.sqlite") as db:
            assert db.execute("SELECT count(*) FROM write_tasks").fetchone() == (1,)
            db.execute("INSERT INTO write_tasks(id,scope,expires) VALUES(?,?,unixepoch()-1)", (expired,json.dumps(scope)))
            for update in ("scope='{}'", "state='running'"):
                try:
                    db.execute("UPDATE write_tasks SET "+update+" WHERE id=?", (body["id"],))
                    raise AssertionError(update)
                except sqlite3.IntegrityError:
                    pass
        stale = api(writes+"/"+expired)
        assert stale["state"]=="expired"
        api(writes+"/"+expired+"/approve",dict(confirm,generation=stale["generation"]),status=409)
    with hub(root):
        assert api(path) == approved[0] == api(approve, confirm)
        assert api("/api/v1/poll", poll, runner) is None
        print("Owner-only write approval, immutable scope, expiry, concurrency and restart passed", flush=True)


with tempfile.TemporaryDirectory() as root:
    verify_approval(root)


@contextmanager
def isolated_runner(root, image, **env):
    workspace = Path(root)/"workspace"
    if not workspace.exists():
        subprocess.run(["git","init","-q",workspace],check=True)
    config = dict(HOME=root, PATH=os.environ["PATH"], FUNFLEET_PROJECT="1",
                  FUNFLEET_WRITES="1", FUNFLEET_WRITE_IMAGE=image, FUNFLEET_RUNNER_TOKEN=runner,
                  FUNFLEET_CODEX_ONLY="1", **env)
    with subprocess.Popen([binary,"runner","start-sync",workspace],cwd=root,env=config) as process:
        try:
            for _ in range(240):
                assert process.poll() is None
                machines = api("/api/v1/fleet")["machines"]
                if machines:
                    break
                time.sleep(0.2)
            else:
                raise AssertionError("Runner did not connect")
            yield machines[0]
        finally:
            process.terminate()


def verify_isolation(image):
    with tempfile.TemporaryDirectory() as root, hub(root), isolated_runner(root, image) as machine:
        assert machine["writeIsolation"]==1 and machine["agents"]==["codex"],machine
    for invalid in ("latest", "sha256:"+"0"*64):
        with tempfile.TemporaryDirectory() as root, hub(root), isolated_runner(root, invalid) as machine:
            assert machine["writeIsolation"]==0
            sid = api("/api/machines/alpha/spawn", dict(agent="codex",directory="default"))["sessionId"]
            scope = dict(thread=sid,machine="alpha",workspace="default",path="main.rs",
                         head="a"*40,digest="b"*64,prompt="fix this file")
            api(writes,dict(id=unique(),scope=scope),status=409)
    print("Offline Codex isolation and unavailable-image read-only fallback passed", flush=True)


if "FUNFLEET_TEST_IMAGE" in os.environ:
    verify_isolation(os.environ["FUNFLEET_TEST_IMAGE"])
