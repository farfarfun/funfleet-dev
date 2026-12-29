"""Exercise the independent write lifecycle in a disposable Hub on Actions."""
import hashlib
import json
import os
import sqlite3
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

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
        api(writes, dict(body, scope={k:v for k,v in scope.items() if k!="model"}), status=400)
        for model in (None, "", "--help"):
            api(writes, dict(body, scope=dict(scope, model=model)), status=400)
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
        with sqlite3.connect(Path(root)/"funfleet.sqlite") as db:
            db.executemany("INSERT INTO write_tasks(id,scope,state) VALUES(?,?,'cancelled')",
                           [(unique(),json.dumps(scope)) for _ in range(101)])
        history = api(writes+"?thread="+sid)["tasks"]
        assert len(history) == 101 and history[-1] == approved[0]
        print("Owner-only write approval, immutable scope, expiry, concurrency and restart passed", flush=True)


with tempfile.TemporaryDirectory() as root:
    verify_approval(root)


@contextmanager
def isolated_runner(root, image, processes=None, **env):
    workspace = Path(root)/"workspace"
    if not workspace.exists():
        subprocess.run(["git","init","-q",workspace],check=True)
    private = Path(root)/"copies"
    private.mkdir(mode=0o700,exist_ok=True)
    config = dict(FUNFLEET_WRITE_ROOT=str(private),
                  FUNFLEET_WRITE_MODEL_URL=env.pop("FUNFLEET_WRITE_MODEL_URL","http://127.0.0.1:1/v1/responses"),
                  FUNFLEET_WRITE_MODEL_KEY="relay-fixture", HOME=root, PATH=os.environ["PATH"], FUNFLEET_PROJECT="1",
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
            if processes is not None:
                processes.append(process)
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
                         head="a"*40,digest="b"*64,prompt="fix this file",model="gpt-5.4")
            api(writes,dict(id=unique(),scope=scope),status=409)
    print("Offline Codex isolation and unavailable-image read-only fallback passed", flush=True)



class Model(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        assert self.path=="/v1/responses"
        assert self.headers["Authorization"]=="Bearer relay-fixture"
        raw=self.rfile.read(int(self.headers["Content-Length"]))
        body=json.loads(raw)
        assert body["model"]=="gpt-5.4" and not body["tools"] and not body["store"]
        assert b"preserved edit" in raw and b"unrelated secret" not in raw and runner.encode() not in raw
        self.server.calls+=1
        if b"wait for stop" in raw:
            self.server.blocked.set()
            self.server.release.wait(90)
            return
        text=json.dumps({"content":"# preserved edit\nanswer = 42\n"})
        item=dict(id="msg_1",type="message",role="assistant",content=[
            dict(type="output_text",text=text,annotations=[])])
        response=dict(id="resp_1",object="response",status="in_progress")
        self.send_response(200)
        self.send_header("Content-Type","text/event-stream")
        self.end_headers()
        def event(kind,**data):
            self.wfile.write(f"event: {kind}\ndata: {json.dumps(dict(type=kind,**data))}\n\n".encode())
        event("response.created",response=response)
        event("response.output_item.done",output_index=0,item=item)
        event("response.completed",response=dict(response,status="completed",output=[item],
            usage=dict(input_tokens=10,output_tokens=8,total_tokens=18)))


def wait_state(task, *states, recovering=False):
    for _ in range(320):
        current=api(writes+"/"+task["id"])
        if current["state"] in states:
            return current
        if current["state"]=="unknown" and recovering:
            time.sleep(0.25)
            continue
        if current["state"] in ("failed","unknown","expired","cancelled"):
            raise AssertionError(current["state"])
        time.sleep(0.25)
    raise AssertionError(current["state"])


def verify_edit(root,image,model):
    repo=Path(root)/"workspace"
    subprocess.run(["git","init","-q",repo],check=True)
    def git(*args):
        return subprocess.check_output(["git",*args],cwd=repo)
    tracked=repo/"test.py"
    tracked.write_text("answer = 41\n")
    (repo/"secret.txt").write_text("unrelated secret")
    (repo/"linked.py").symlink_to("secret.txt")
    git("add",".")
    git("-c","user.name=CI","-c","user.email=ci@example.org","commit","-qm","first")
    original="# preserved edit\nanswer = 41\n"
    tracked.write_text(original)
    processes=[]
    url=f"http://127.0.0.1:{model.server_port}/v1/responses"
    with hub(root),isolated_runner(root,image,processes,FUNFLEET_WRITE_MODEL_URL=url) as machine:
        assert machine["writeIsolation"]==1
        sid=api("/api/machines/alpha/spawn",dict(agent="codex",directory="default"))["sessionId"]
        spec=dict(thread=sid,path="test.py",prompt="correct the answer",model="gpt-5.4")
        api(writes+"/prepare",dict(spec,path="linked.py"),status=409)
        prepared=api(writes+"/prepare",spec)
        scope=prepared["scope"]
        assert prepared["dirty"] and scope["head"]==git("rev-parse","HEAD").decode().strip()
        assert scope["digest"]==hashlib.sha256(original.encode()).hexdigest()
        def approve(scope):
            task=api(writes,dict(id=unique(),scope=scope))
            return api(writes+"/"+task["id"]+"/approve",dict(generation=task["generation"],scope=scope))
        stale=approve(dict(scope,digest="0"*64))
        wait_state(stale,"failed")
        assert model.calls==0
        task=approve(scope)
        result=wait_state(task,"review")
        assert model.calls==1 and result["dirty"]==1
        api("/api/sessions/"+sid+"/archive",{},status=409)
        copy=Path(root)/"copies"/task["id"]
        assert (copy/"base").read_text()==original and (copy/"candidate").read_text()==original.replace("41","42")
        assert tracked.read_text()==original and git("status","--porcelain")==b" M test.py\n"
        assert not (copy/"model.sock").exists()
        print("Real isolated Codex changed only the authorized copy, refused stale input and preserved the dirty source",flush=True)
        saved=writes+"/"+task["id"]
        change=api(saved+"/diff")
        assert change["copyId"]==task["id"] and change["path"]=="test.py" and not change["drift"]
        assert "-answer = 41" in change["diff"] and "+answer = 42" in change["diff"]
        tracked.write_text("independent later edit")
        assert api(saved+"/diff")["drift"]
        keep=dict(action="keep",generation=task["generation"])
        api(saved+"/resolve",keep,runner,401)
        api(saved+"/resolve",dict(keep,generation=0),status=409)
        for _ in range(2):
            assert api(saved+"/resolve",keep)["state"]=="kept"
        api(saved+"/resolve",dict(keep,action="discard"),status=409)
        assert tracked.read_text()=="independent later edit" and (copy/"candidate").exists()
        tracked.write_text(original)
        discarded=approve(scope)
        wait_state(discarded,"review")
        discarded_path=writes+"/"+discarded["id"]
        extra=copy.parent/discarded["id"]/"unexpected"
        extra.write_text("preserve")
        discard=dict(action="discard",generation=discarded["generation"])
        api(discarded_path+"/resolve",discard,status=409)
        assert extra.read_text()=="preserve" and (extra.parent/"candidate").exists()
        assert api(discarded_path)["decision"]=="discard"
        assert api(writes+"?thread="+sid)["tasks"][0]["decision"]=="discard"
        api(discarded_path+"/resolve",dict(discard,action="keep"),status=409)
        extra.unlink()
        for _ in range(2):
            assert api(discarded_path+"/resolve",discard)["state"]=="discarded"
        assert not (copy.parent/discarded["id"]).exists() and (copy/"candidate").exists()
        assert tracked.read_text()==original
        print("Diff, source drift, retained copy and idempotent scoped discard passed",flush=True)
        pending=api(writes,dict(id=unique(),scope=scope))
        stop=writes+"/"+pending["id"]+"/stop"
        assert api(stop,dict(generation=pending["generation"]))["state"]=="cancelled"
        api(writes+"/"+pending["id"]+"/approve",dict(generation=pending["generation"],scope=scope),status=409)
        live=approve(dict(scope,prompt="wait for stop"))
        assert model.blocked.wait(30)
        live_path=writes+"/"+live["id"]
        assert api(live_path+"/stop",dict(generation=live["generation"]))["state"]=="stopping"
        wait_state(live,"review",recovering=True)
        assert api(live_path+"/diff")["diff"]==""
        assert api(live_path+"/resolve",dict(action="discard",generation=live["generation"]))["state"]=="discarded"
        assert not subprocess.check_output(["docker","ps","-aq","--filter","label=funfleet.run"]).strip()
        model.release.set()
        model.blocked.clear()
        model.release=threading.Event()
        active=approve(dict(scope,prompt="wait for stop"))
        assert model.blocked.wait(30)
        processes[0].kill()
        processes[0].wait(timeout=5)
        path=writes+"/"+active["id"]
        with sqlite3.connect(Path(root)/"funfleet.sqlite") as db:
            lease=db.execute("SELECT lease FROM write_runs WHERE id=?",(active["id"],)).fetchone()[0]
        generation=active["generation"]
        api(path+"/stop",dict(generation=generation+1),status=409)
        assert api(path+"/stop",dict(generation=generation))["state"]=="stopping"
        report="/api/v2/runner/writes/"+active["id"]+"/report"
        for key,gen in ((lease,generation),(unique(),generation),(lease,generation+1)):
            api(report,dict(state="review",lease=key,generation=gen),runner,409)
        assert api(path)["state"]=="stopping"
        api(path+"/resolve",dict(action="discard",generation=generation),status=409)
    with hub(root), ExitStack() as stack:
        assert wait_state(active,"unknown")["state"]=="unknown"
        api("/api/sessions/"+sid+"/archive",{},status=409)
        api(path+"/resolve",dict(action="discard",generation=generation),status=409)
        assert api(writes+"?thread="+sid)["tasks"][0]["id"]==active["id"]
        tls = None
        runner_env, browser_env = {}, {}
        if os.environ.get("FUNFLEET_TEST_TLS") == "1":
            from release_https import temporary_https
            tls = stack.enter_context(temporary_https(Path(root)/"entry", Path(os.environ["FUNFLEET_TEST_WEB"])))
            runner_env = dict(FUNFLEET_URL=tls.url, FUNFLEET_CA_CERT=str(tls.ca))
            browser_env = dict(FUNFLEET_URL=tls.url, FUNFLEET_SPKI=tls.spki)
        with isolated_runner(root,image,FUNFLEET_WRITE_MODEL_URL=url,**runner_env):
            wait_state(active,"review",recovering=True)
            model.release.set()
            assert model.calls==4
            assert (Path(root)/"copies"/active["id"]/"base").read_text()==original
            assert tracked.read_text()==original
            assert not subprocess.check_output(["docker","ps","-aq","--filter","label=funfleet.run"]).strip()
            api(report,dict(state="running",lease=lease,generation=generation,dirty=True),runner,409)
            assert api(path)["state"]=="review"
            assert api(saved)["state"]=="kept" and api(saved+"/diff")==change
            assert api(path+"/diff")["diff"]==""
            assert api(path+"/resolve",dict(action="discard",generation=generation))["state"]=="discarded"
            print("Stopped write and retained non-empty diff survived Runner loss and Hub restart, no stale completion or duplicate dispatch",flush=True)
            from write_cli import verify_write_cli
            stopped, rejected, retained = verify_write_cli(binary, owner, sid, tls)
            assert model.calls==6 and tracked.read_text()==original
            assert not (copy.parent/stopped["id"]).exists() and not (copy.parent/rejected["id"]).exists()
            assert (copy.parent/retained["id"]/"candidate").read_text()==original.replace("41","42")
            if "FUNFLEET_TEST_WEB" in os.environ:
                (Path(root)/"web").symlink_to(Path(os.environ["FUNFLEET_TEST_WEB"]).resolve())
                subprocess.run(["node","test/browser-writes.cjs"],check=True,timeout=300,
                    env=dict(os.environ,FUNFLEET_TOKEN=owner,FUNFLEET_WRITE_THREAD=sid,**browser_env))
                assert model.calls==10 and tracked.read_text()==original
                rows=api(writes+"?thread="+sid)["tasks"][:6]
                assert [r["state"] for r in rows]==["kept","discarded","cancelled"]*2
                for row in rows:
                    folder=copy.parent/row["id"]
                    if row["state"]=="kept":
                        assert (folder/"candidate").read_text()==original.replace("41","42")
                    else:
                        assert not folder.exists()


if "FUNFLEET_TEST_IMAGE" in os.environ:
    image=os.environ["FUNFLEET_TEST_IMAGE"]
    verify_isolation(image)
    with tempfile.TemporaryDirectory() as root, ThreadingHTTPServer(("127.0.0.1",0),Model) as model:
        model.calls=0
        model.blocked=threading.Event()
        model.release=threading.Event()
        threading.Thread(target=model.serve_forever,daemon=True).start()
        try:
            verify_edit(root,image,model)
        finally:
            model.release.set()
            model.shutdown()
