"""Run on GitHub Actions with an isolated mock agent and temporary database."""
import base64
import hmac
import urllib.parse
import json
import os
import sqlite3
import sys
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from contextlib import contextmanager
from pathlib import Path

binary = Path("target/debug/funfleet").resolve()
admin, node, other, team, runner, peers, worker = (uuid.uuid4().hex for _ in range(7))


def api(path, token=admin, data=None, method=None, timeout=3, headers=None):
    req = urllib.request.Request(
        method=method,
        url="http://127.0.0.1:7310" + (path if path.startswith("/") else "/api/v1/" + path),
        data=json.dumps(data, ensure_ascii=False).encode() if data is not None else None,
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json", **(headers or {})},
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:
        if path=="/api/hub-settings" and method is None:
            assert response.headers.get("Cache-Control")=="no-store"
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


def check_codex_cli(root,poll):
    import pty, socket
    env=dict(FUNFLEET_TOKEN=admin,FUNFLEET_RUNNER_TOKEN=node)
    def cli(*args,code=0,config=env):
        result=subprocess.run([binary,"codex",*args],env=config,cwd=root,capture_output=True,
                              text=True,stdin=subprocess.DEVNULL,timeout=12)
        assert result.returncode==code,(args,result.returncode,result.stderr)
        if code:
            assert not result.stdout
        return result.stdout
    assert "--last" in cli("--help",config={})
    cli(code=2)
    cli("--json",config={"FUNFLEET_TOKEN":admin},code=2)
    cli("--dir","outside","--json",code=2)
    cli("resume","--all","--json",code=2)
    cli("--model","one","--model","two","--json",code=2)
    with socket.socket() as silent:
        silent.bind(("127.0.0.1",0))
        silent.listen()
        cli("--json",config=dict(env,FUNFLEET_URL=f"http://127.0.0.1:{silent.getsockname()[1]}"),code=4)
    assert api("poll",node,poll) is None
    receipt=json.loads(cli("--dir","docs","--model","gpt-5.4","--effort","high","--prompt","from CLI","--json"))
    job=api("poll",node,poll)
    assert job["id"]==receipt["id"] and job["prompt"]=="from CLI"
    assert (job["workspace"],job["model"],job["effort"])==("docs","gpt-5.4","high")
    native=str(uuid.uuid4())
    report=dict(id=job["id"],success=True,resume=native,output="done")
    assert api("poll",node,dict(poll,report=report)) is None
    sid=receipt["thread"]
    assert json.loads(cli("resume",native,"--json"))=={"sessionId":sid}
    assert json.loads(cli("resume","--last","--all","--json"))=={"sessionId":sid}
    master,slave=pty.openpty()
    try:
        os.write(master,b"/exit\n")
        result=subprocess.run([binary,"codex","resume",native],stdin=slave,stdout=slave,
                              stderr=subprocess.PIPE,cwd=root,env=env,timeout=12)
        assert result.returncode==0 and sid.encode() in result.stderr and b"Terminal connected" in result.stderr
    finally:
        os.close(slave)
        os.close(master)
    follow=json.loads(cli("resume",native,"--prompt","next","--json"))
    cli("resume",native,"--json",code=3)
    job=api("poll",node,poll)
    assert job["id"]==follow["id"] and follow["thread"]==sid and job["resume"]==native
    assert api("poll",node,dict(poll,report=dict(report,id=job["id"]))) is None


def check_codex_sessions(root):
    env=dict(FUNFLEET_TOKEN=admin,FUNFLEET_RUNNERS=json.dumps({"alpha":node,"beta":other}))
    auth={"x-funfleet-runner":node,"idempotency-key":str(uuid.uuid4())}
    body=dict(agent="codex",directory="default")
    poll=dict(agents=["codex"],busy=False,workspaces=["default","docs"])

    def reject(code,path,data=None,headers=auth):
        try:
            api(path,admin,data,headers=headers)
            raise AssertionError(path)
        except urllib.error.HTTPError as exc:
            assert exc.code==code,(path,exc.code)

    def resolve(query):
        return api("codex/resume?"+query,headers=auth)["sessionId"]

    with subprocess.Popen([binary,"hub"],cwd=root,env=env) as process:
        try:
            until(lambda:api("fleet"))
            assert api("poll",node,poll) is None
            reject(403,"codex",body,{})
            reject(400,"codex",body,{"x-funfleet-runner":node})
            reject(400,"codex",dict(body,agent="claude"))
            assert api("codex",admin,dict(body,directory="../"),headers=auth)["code"]=="outside_workspace_roots"
            started=api("codex",admin,body,headers=auth)
            sid=started["sessionId"]
            assert api("codex",admin,body,headers=auth)==started
            reject(409,"codex",dict(body,directory="docs"))
            assert api("poll",node,poll) is None
            assert api(f"sessions/{sid}/terminal",admin,{},headers=auth)["control"]
            reject(409,f"sessions/{sid}/terminal",{})
            assert api(f"/api/sessions/{sid}/switch",admin,{})["ok"]
            for q in ("","native=bad","last=true&native="+sid,"all=true","all=true&native="+sid):
                reject(400,"codex/resume?"+q)
            reject(404,"codex/resume?last=true")
            with sqlite3.connect(Path(root)/"funfleet.sqlite") as db:
                def seed(workspace="default",archived=0):
                    thread,native=str(uuid.uuid4()),str(uuid.uuid4())
                    db.execute("INSERT INTO sessions(id,thread,machine,workspace,agent,prompt,state,native,archived) VALUES(?,?,'alpha',?,'codex','fixture','done',?,?)",
                               (thread,thread,workspace,native,archived))
                    return thread,native
                first,native=seed()
                second,extra=seed("docs")
                _,archived=seed(archived=1)
                desktop,readonly=seed()
                db.execute("INSERT INTO desktop_views VALUES(?,'alpha',?)",(desktop,readonly))
                db.commit()
                assert resolve("native="+native)==resolve("last=true")==first
                assert resolve("native="+extra)==resolve("last=true&all=true")==second
                reject(404,"codex/resume?native="+native,headers={"x-funfleet-runner":other})
                reject(404,"codex/resume?native="+archived)
                reject(404,"codex/resume?native="+readonly)
                reject(409,f"sessions/{desktop}/terminal",{})
                assert api(f"sessions/{first}/terminal",admin,{},headers=auth)["control"]
                reject(409,"codex/resume?native="+native)
                assert api(f"/api/sessions/{first}/switch",admin,{})["ok"]
                db.execute("INSERT INTO codex_continuations VALUES(?,'alpha',?)",(second,native))
                db.commit()
                reject(409,"codex/resume?native="+native)
                assert api("poll",node,dict(poll,workspaces=["default"])) is None
                reject(409,"codex/resume?last=true&all=true")
            check_codex_cli(root,poll)
        finally:
            process.terminate()


with tempfile.TemporaryDirectory() as codex_root:
    check_codex_sessions(codex_root)


def check_codex_policy(root):
    mixed=dict(agents=["codex","claude","pi"],busy=False,project=True,claude_models=True,quotas=True)
    task=dict(machine="alpha",agent="claude",prompt="old queue",id=str(uuid.uuid4()))
    history=str(uuid.uuid4())
    env=dict(FUNFLEET_TOKEN=admin,FUNFLEET_RUNNERS=json.dumps({"alpha":node}))

    @contextmanager
    def hub(mode):
        with subprocess.Popen([binary,"hub"],cwd=root,env=dict(env,FUNFLEET_CODEX_ONLY=mode)) as process:
            try:
                until(lambda:api("fleet"))
                yield
            finally:
                process.terminate()

    settings="/api/hub-settings"
    with hub("0"):
        api(settings,admin,dict(sessionSummaryContract=True,piSummaryContract=True,
            peerSpawnDefaults=dict(agent="claude",permissionMode="plan",models={"claude":"sonnet"})),method="PUT")
        for name in ("codex","claude"):
            cli=Path(root)/name
            cli.write_text(f'#!/bin/sh\necho "$1" >> "{root}/{name}.calls"\n')
            cli.chmod(0o700)
        local=dict(FUNFLEET_RUNNER_TOKEN=node,PATH=root,FUNFLEET_CODEX_ONLY="1")
        with subprocess.Popen([binary,"runner","start-sync",root],cwd=root,env=local) as process:
            try:
                until(lambda:api("fleet")["machines"])
                assert api("fleet")["machines"][0]["agents"]==["codex"]
                assert not (Path(root)/"claude.calls").exists()
                diagnosis=json.loads(subprocess.check_output([binary,"doctor"],cwd=root,env=local,timeout=10))
                assert diagnosis["agents"]==["codex","claude"]
            finally:
                process.terminate()
        assert api("poll",node,mixed) is None
        api("sessions",admin,task)
        with sqlite3.connect(Path(root)/"funfleet.sqlite") as db:
            db.execute("INSERT INTO sessions(id,thread,machine,agent,prompt,state,native) VALUES(?,?,'alpha','claude','old','done',?)",
                       (history,history,str(uuid.uuid4())))
            db.execute("INSERT INTO job_wakes VALUES(?,'fixture','run','wake',0)",(history,))

    with hub("1"):
        assert api("poll",node,mixed) is None
        view=api(settings)
        assert view["sessionSummaryContract"] is None and view["piSummaryContract"] is None
        assert view["peerSpawnDefaults"]==dict(agent="codex",permissionMode="default",models={})
        for invalid in (dict(sessionSummaryContract=True), dict(piSummaryContract=True),
                        dict(peerSpawnDefaults=dict(agent="claude")),
                        dict(peerSpawnDefaults=dict(models={"pi":"unsupported"}))):
            try:
                api(settings,admin,invalid,method="PUT")
                raise AssertionError("restricted settings changed")
            except urllib.error.HTTPError as exc:
                assert exc.code==400
        api(settings,admin,dict(peerSpawnDefaults=dict(models={"codex":"gpt-5.4"})),method="PUT")
        machine=api("fleet")["machines"][0]
        assert machine["agents"]==["codex"] and not machine["toolApprovalAgents"]
        base="/api/machines/alpha"
        implicit=api(base+"/spawn",admin,dict(directory="default"))["sessionId"]
        assert api("/api/sessions/"+implicit)["session"]["model"]=="gpt-5.4"
        available=api(base+"/agent-availability")["agents"]
        assert all(a["reason"]=="disabled_by_policy" for a in available if a["agent"]!="codex")
        assert api(base+"/spawn",admin,dict(directory="default",agent="claude"))["code"]=="agent_unavailable"
        for thread in (None,history):
            try:
                api("sessions",admin,dict(task,id=str(uuid.uuid4()),thread=thread))
                raise AssertionError("non-Codex turn accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code==409
        current=dict(task,id=str(uuid.uuid4()),agent="codex")
        api("sessions",admin,current)
        assert api("poll",node,mixed)["id"]==current["id"]
        report=dict(id=current["id"],success=True,resume=str(uuid.uuid4()),output="ok")
        assert api("poll",node,dict(mixed,report=report)) is None
        with sqlite3.connect(Path(root)/"funfleet.sqlite") as db:
            assert db.execute("SELECT settled FROM job_wakes").fetchone()==(0,)
        try:
            api(f'/api/sessions/{current["id"]}/branch',admin,
                dict(requestId=str(uuid.uuid4()),agent="claude",workspace="current",instruction="blocked"))
            raise AssertionError("non-Codex branch accepted")
        except urllib.error.HTTPError as exc:
            assert exc.code==409

    with hub("0"):
        restored=api(settings)
        assert restored["sessionSummaryContract"] and restored["piSummaryContract"]
        assert restored["peerSpawnDefaults"]==dict(agent="claude",permissionMode="plan",
            models={"claude":"sonnet","codex":"gpt-5.4"})
        job=api("poll",node,mixed)
        assert job["id"]==task["id"] and job["agent"]=="claude"
        with sqlite3.connect(Path(root)/"funfleet.sqlite") as db:
            assert db.execute("SELECT settled FROM job_wakes").fetchone()==(1,)


with tempfile.TemporaryDirectory() as policy_root:
    check_codex_policy(policy_root)


with tempfile.TemporaryDirectory() as directory:
    (Path(directory) / "docs").mkdir()
    mock = Path(directory) / "codex"
    mock.write_text("""#!/usr/bin/python3
import json, os, sys, time
if sys.argv[1] == "--version":
    sys.exit()
assert "FUNFLEET_RUNNER_TOKEN" not in os.environ
assert "FUNFLEET_GITHUB_KEY" not in os.environ
assert not any(k.endswith(("TRANSCRIPTION_KEY","TRANSLATION_KEY","TITLE_KEY","KIMI_QUOTA_KEY")) for k in os.environ)
if sys.argv[1:] == ["app-server"]:
    def read():
        return json.loads(sys.stdin.readline())
    def emit(**fields):
        print(json.dumps(fields),flush=True)
    init=read()
    assert init["method"] == "initialize"
    emit(id=1,result={})
    assert read()["method"] == "initialized"
    request=read()
    if request["method"]=="account/rateLimits/read":
        flag=os.path.join(os.path.dirname(__file__),"quota-mode")
        if os.path.exists(flag):
            mode=open(flag).read()
            if mode=="broken":
                sys.exit(1)
            if mode=="limits-error":
                emit(id=2,error=dict(code=-32000,message="private quota error"))
            elif mode in ("pace","account-error"):
                emit(id=2,result=dict(rateLimits=dict(primary=dict(usedPercent=75,windowDurationMins=300,resetsAt=int(time.time())+9000))))
            else:
                emit(id=2,result={})
            assert read()["method"]=="account/read"
            if mode=="account-error":
                emit(id=3,error=dict(code=-32000,message="private account error"))
                sys.exit()
            account=dict(type="apiKey",email="private",planType="private") if mode in ("key","limits-error") else dict(type="chatgpt") if mode=="pace" else None
            emit(id=3,result=dict(account=account,requiresOpenaiAuth=True))
            sys.exit()
        emit(id=2,result=dict(rateLimits=dict(spendControlReached=True,primary=dict(usedPercent=25,windowDurationMins=300,resetsAt=1900000000),
            secondary=dict(usedPercent=110),credits=dict(hasCredits=True,balance="1234.50",token="private")),
            rateLimitResetCredits=dict(availableCount=2),
            rateLimitsByLimitId={"codex":dict(primary=dict(used_percent=25,window_duration_mins=300,resets_at=1900000000000)),
                "extra":dict(limitName="Review",primary=dict(used_percent=12,window_duration_mins=1440,resets_at=0),email="private"),
                "private/token":dict(primary=dict(usedPercent=17))}))
        req=read()
        assert req["method"]=="account/read" and req["params"]=={"refreshToken":False}
        emit(id=3,result=dict(account=dict(type="chatgpt",planType="plus",email="private")))
        sys.exit()
    if request["method"]=="model/list":
        assert "capabilities" not in init["params"]
        emit(id=2,result=dict(data=[dict(model="gpt-5.4",displayName="GPT 5.4",isDefault=True,
            supportedReasoningEfforts=[dict(reasoningEffort=e) for e in ("minimal","medium","xhigh")],serviceTiers=[dict(id="priority",name="Fast")],
            defaultReasoningEffort="medium",credentials="private"),dict(model="invalid argument"),dict(model="hidden",hidden=True)]))
        sys.exit()
    if request["method"]=="thread/resume":
        assert request["params"]["sandbox"]=="read-only" and request["params"]["approvalPolicy"]=="never"
        if os.path.exists(os.path.join(os.path.dirname(__file__),"missing-thread")):
            emit(id=2,error=dict(code=-32000,message="Codex thread not found"))
            sys.exit()
        assert request["params"]["serviceTier"] is None
        assert "capabilities" not in init["params"]
        thread=request["params"]["threadId"]
        answer=dict(questionItemId=json.dumps(["request_user_input_async","native",0],separators=(",",":")),answer="other terminal")
        message="<send_user_message_question_reply>"+json.dumps(answer)+"</send_user_message_question_reply>"
        turns=[dict(items=[dict(type="userMessage",content=[dict(type="text",text=message)])])]
        emit(id=2,result=dict(thread=dict(id=thread,turns=turns),model="gpt-5.4"))
        start=read()
        assert start["method"]=="turn/start" and "collaborationMode" not in start["params"]
        emit(id=3,result=dict(turn=dict(id="fresh")))
        info=dict(threadId=thread,turnId="fresh")
        emit(method="item/completed",params=dict(info,item=dict(type="agentMessage",id="native",delivery="async",questions=[dict(title="Elsewhere?")])))
        emit(method="item/completed",params=dict(info,item=dict(type="agentMessage",text="resumed")))
        emit(method="turn/completed",params=dict(threadId=thread,turn=dict(id="fresh",status="completed")))
        sys.exit()
    assert init["params"]["capabilities"]==dict(experimentalApi=True)
    assert request["params"]["serviceTier"]=="fast"
    assert request["params"]["sandbox"]=="read-only" and request["params"]["approvalPolicy"]=="never"
    thread="12345678-1234-1234-1234-123456789abc"
    emit(id=2,result=dict(thread=dict(id=thread),model="gpt-5.4"))
    start=read()
    assert start["method"]=="turn/start"
    assert start["params"]["collaborationMode"]==dict(mode="plan",settings=dict(model="gpt-5.4",reasoning_effort="minimal",developer_instructions=None))
    emit(id=3,result=dict(turn=dict(id="turn")))
    info=dict(threadId=thread,turnId="turn")
    emit(method="item/agentMessage/delta",params=dict(info,delta="partial"))
    emit(method="item/started",params=dict(info,item=dict(type="commandExecution",id="cmd",command="pwd")))
    for delta in ["/fi","xt"]:
        emit(method="item/commandExecution/outputDelta",params=dict(info,itemId="cmd",delta=delta))
    emit(method="item/commandExecution/outputDelta",params=dict(info,itemId="unknown",delta="private"))
    emit(method="item/commandExecution/outputDelta",params=dict(info,turnId="old",itemId="cmd",delta="private"))
    emit(id=10,method="item/commandExecution/requestApproval",params=info)
    assert read()["result"]["decision"]=="decline"
    emit(id=11,method="item/tool/requestUserInput",params=dict(info,questions=[
        dict(id="secret",isSecret=True,question="password"),
        dict(id="color",question="Choose a color",options=[dict(label="Blue")])]))
    assert read()==dict(id=11,result=dict(answers=dict(color=dict(answers=["Blue"]))))
    emit(method="item/completed",params=dict(info,item=dict(type="commandExecution",id="cmd",aggregatedOutput="/fixture",durationMs=153,exitCode=0)))
    emit(method="item/commandExecution/outputDelta",params=dict(info,itemId="cmd",delta="too late"))
    optional=dict(type="agentMessage",id="optional",delivery="async",questions=[
        dict(title="Secret",isSecret=True),dict(title="Material?",options=["Oak","Steel"],prefill="Steel",header="Finish",placeholder="Choose"),dict(title="Skip?")])
    for _ in range(2):
        emit(method="item/completed",params=dict(info,item=optional))
    emit(method="item/agentMessage/delta",params=dict(info,delta=" still running"))
    reply=read()
    assert reply["method"]=="turn/steer" and reply["params"]["expectedTurnId"]=="turn"
    lines=reply["params"]["input"][0]["text"].splitlines()
    assert lines[0]=="<send_user_message_question_reply>" and lines[-1]=="</send_user_message_question_reply>"
    assert json.loads(lines[1])==[dict(questionItemId='["request_user_input_async","optional",1]',question="Material?",answer="Oak")]
    emit(id=reply["id"],result=dict(turnId="turn"))
    # Split the notification across a client write to verify cancellation-safe framing.
    frame=json.dumps(dict(method="item/agentMessage/delta",params=dict(info,delta=" progress")))
    print(frame[:10],end="",flush=True)
    steer=read()
    assert steer["method"]=="turn/steer" and steer["params"]["expectedTurnId"]=="turn"
    assert steer["params"]["input"]==[dict(type="text",text="focus on blue")]
    print(frame[10:],flush=True)
    emit(id=steer["id"],result=dict(turnId="turn"))
    emit(method="item/completed",params=dict(info,item=dict(type="agentMessage",id="late",delivery="async",questions=[dict(title="Ask later?")])))
    emit(method="item/completed",params=dict(info,item=dict(type="agentMessage",id="native",delivery="async",questions=[dict(title="Elsewhere?")])))
    emit(method="item/completed",params=dict(info,item=dict(type="plan",text="done blue")))
    emit(method="item/completed",params=dict(info,item=dict(type="imageGeneration",result="iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")))
    emit(method="turn/completed",params=dict(threadId=thread,turn=dict(id="turn",status="completed")))
    sys.exit()
if sys.argv[0].endswith("claude") and "--strict-mcp-config" in sys.argv:
    assert json.loads(sys.argv[sys.argv.index("--settings")+1])=={"disableAllHooks":True}
    assert sys.argv[sys.argv.index("--setting-sources")+1]=="user"
    init=json.loads(sys.stdin.readline())
    assert init["request"]["subtype"]=="initialize"
    if init["request_id"]=="models":
        models=[dict(value="opus[1m]",supportsEffort=True,supportedEffortLevels=["max","unknown"],secret="private"),
                dict(value="haiku"),dict(value="--bad")]
        print(json.dumps(dict(type="control_response",response=dict(request_id="models",subtype="success",response=dict(models=models)))),flush=True)
        sys.exit()
    req=json.loads(sys.stdin.readline())
    assert req["request"]==dict(subtype="get_status")
    status_id=req["request_id"]
    req=json.loads(sys.stdin.readline())
    assert req["request"]==dict(subtype="get_usage",skip_behaviors=True)
    flag=os.path.join(os.path.dirname(__file__),"quota-mode")
    mode=open(flag).read() if os.path.exists(flag) else None
    limits=dict(five_hour=dict(utilization=1.5),seven_day=dict(utilization=77,resets_at="2030-01-01T00:00:00Z"))
    response=dict(request_id=req["request_id"],subtype="success",response=dict(rate_limits={} if mode=="key" else limits,account="private"))
    print(json.dumps(dict(type="control_response",response=response)),flush=True)
    if mode:
        rows=[dict(label="Gateway URL",value="https://private"),dict(label="Email",value="private")]
        if mode=="none":
            rows.append(dict(label="Login",value="Expired private"))
        status=dict(request_id=status_id,subtype="success",response=dict(sections=[dict(rows=rows)]))
        print(json.dumps(dict(type="control_response",response=status)),flush=True)
    sys.exit()
prompt = sys.stdin.read()
key = "12345678-1234-1234-1234-123456789abc"
if prompt in ("parallel-root","parallel-docs"):
    from pathlib import Path
    expected = Path(sys.argv[0]).parent
    if prompt == "parallel-docs":
        expected /= "docs"
    assert Path.cwd() == expected
    (expected / "active").touch()
    for _ in range(50):
        if (Path(sys.argv[0]).parent / "complete").exists():
            break
        time.sleep(0.2)
    else:
        sys.exit(1)
if prompt == "second":
    assert sys.argv[-3:] == ["resume", key, "-"]
if sys.argv[0].endswith("claude"):
    assert "--tools" in sys.argv
    if prompt=="spawn-planned":
        assert sys.argv[sys.argv.index("--permission-mode")+1]=="plan"
        assert sys.argv[sys.argv.index("--tools")+1]==""
    if prompt=="spawn-normal":
        assert "--permission-mode" not in sys.argv
    if prompt.startswith("claude-mode-"):
        assert sys.argv[sys.argv.index("--permission-mode")+1]==prompt.split("-")[-1]
        assert sys.argv[sys.argv.index("--resume")+1]==key
        assert sys.argv[sys.argv.index("--model")+1]=="claude-sonnet-4-6"
        assert sys.argv[sys.argv.index("--effort")+1]=="high"
        assert sys.argv[sys.argv.index("--tools")+1]==""
    print(json.dumps(dict(type="assistant",message=dict(content=[dict(type="tool_use",id="agent",name="Agent")]))))
    print(json.dumps(dict(type="assistant",parent_tool_use_id="agent",message=dict(content=[dict(type="tool_use",id="a",name="Read")]))))
    print(json.dumps(dict(type="user",message=dict(content=[dict(type="tool_result",tool_use_id="a",is_error=False)]))))
    print(json.dumps(dict(type="user",message=dict(content=[dict(type="tool_result",tool_use_id="agent",is_error=False)]))))
    print(json.dumps(dict(type="result", session_id=key, result=prompt, is_error=False, usage=dict(input_tokens=7, cache_read_input_tokens=3, output_tokens=2))))
else:
    assert "read-only" in sys.argv
    if prompt=="wrong-thread":
        assert sys.argv[-3:] == ["resume", key, "-"]
        key = "12345678-1234-1234-1234-123456789abd"
    print(json.dumps(dict(type="thread.started", thread_id=key)))
    for phase in ("started","completed"):
        print(json.dumps(dict(type="item."+phase,item=dict(type="command_execution",id="item_2",command="omit"))))
    print(json.dumps(dict(type="item.completed", item=dict(type="agent_message", text=prompt))), flush=True)
    n = 2 if "resume" in sys.argv else 1
    print(json.dumps(dict(type="turn.completed",usage=dict(input_tokens=10*n,cached_input_tokens=3*n,output_tokens=2*n))))
    if prompt == "slow":
        time.sleep(60)
""")
    (Path(directory) / "claude").symlink_to(mock)
    with sqlite3.connect(Path(directory) / "funfleet.sqlite") as db:
        db.execute("CREATE TABLE sessions(id TEXT PRIMARY KEY,machine TEXT,agent TEXT,prompt TEXT,"
                   "state TEXT DEFAULT 'queued',created INTEGER DEFAULT(unixepoch()),started INTEGER,output TEXT DEFAULT '')")
        db.execute("INSERT INTO sessions(id,machine,agent,prompt,state) VALUES('legacy','alpha','codex','old','done')")
    # v5 was the first schema with inline files. Reuse the default space's ID to check isolation.
    archive_token = uuid.uuid4().hex
    archive_path = Path(directory) / "funfleet-archive.sqlite"
    archive_files = [dict(name="note.txt", mime="text/plain", data="aGVsbG8=")]
    with sqlite3.connect(archive_path) as db:
        db.executescript("""
            CREATE TABLE sessions(id TEXT PRIMARY KEY, machine TEXT, agent TEXT, prompt TEXT,
                state TEXT DEFAULT 'queued', created INTEGER DEFAULT(unixepoch()), started INTEGER,
                output TEXT DEFAULT '', thread TEXT, native TEXT, title TEXT,
                archived INTEGER NOT NULL DEFAULT 0, pinned INTEGER NOT NULL DEFAULT 0, scheduled INTEGER,
                unread INTEGER NOT NULL DEFAULT 0, model TEXT, effort TEXT, ended INTEGER,
                priority INTEGER NOT NULL DEFAULT 0, files TEXT NOT NULL DEFAULT '[]');
            CREATE TABLE waits(task TEXT, key TEXT, start INTEGER, finish INTEGER, tool TEXT, PRIMARY KEY(task,key));
            PRAGMA user_version=5;
        """)
        db.execute("INSERT INTO sessions(id,thread,machine,agent,prompt,state,output,files) "
                   "VALUES('legacy','legacy','alpha','codex','archive','done','saved',?)",
                   (json.dumps(archive_files),))

    def check_archive():
        message, = api("fleet?thread=legacy", archive_token)["messages"]
        assert (message["prompt"], message["output"], message["files"]) == ("archive", "saved", ["note.txt"])
        assert api("fleet?thread=legacy")["messages"][0]["files"] == []
        with sqlite3.connect(archive_path) as db:
            assert db.execute("PRAGMA user_version").fetchone()[0] >= 30
            files, = db.execute("SELECT files FROM sessions WHERE id='legacy'").fetchone()
            assert json.loads(files) == archive_files

    acp = Path(directory) / "opencode"
    acp.write_bytes(Path("test/acp_fixture.py").read_bytes())
    acp.chmod(0o755)
    mock.chmod(0o755)
    processes = []
    try:
        keyfile = Path(directory)/"cf-fixture.key"
        subprocess.run(["openssl","genrsa","-out",keyfile,"2048"],check=True,capture_output=True)
        modulus=subprocess.check_output(["openssl","rsa","-in",keyfile,"-noout","-modulus"],text=True)
        def b64(data):
            return base64.urlsafe_b64encode(data).decode().rstrip("=")
        keyset=dict(keys=[dict(kty="RSA",kid="one",alg="RS256",use="sig",e="AQAB",
            n=b64(bytes.fromhex(modulus.split("=")[1].strip())))])
        def assertion(**overrides):
            now=int(time.time())
            claims=dict(email="Owner@example.com",iss="https://team.cloudflareaccess.com",aud=["fleet"],exp=now+600)
            claims.update(overrides)
            data=(b64(b'{"alg":"RS256","kid":"one"}')+"."+b64(json.dumps(claims).encode())).encode()
            sig=subprocess.check_output(["openssl","dgst","-sha256","-sign",keyfile],input=data)
            return data.decode()+"."+b64(sig)
        bot_token="123:"+uuid.uuid4().hex
        import threading
        from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
        translated_inputs=[]
        title_inputs=[]
        bot_notices=[]
        bot_edits=[]
        recordings=[]
        class Translator(BaseHTTPRequestHandler):
            def do_POST(self):
                if self.path in ("/bot"+bot_token+"/sendMessage","/bot"+bot_token+"/editMessageText"):
                    (bot_notices if self.path.endswith("/sendMessage") else bot_edits).append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(b'{"ok":true}')
                    return
                if self.path.startswith("/speech/"):
                    provider=urllib.parse.urlsplit(self.path).path.split("/")[-1]
                    raw=self.rfile.read(int(self.headers["Content-Length"]))
                    recordings.append(raw)
                    result=dict(text="录音草稿",language_code="zh")
                    if provider=="deepgram":
                        assert self.headers["Authorization"]=="Token fixture-deepgram"
                        assert raw==b"recording" and self.headers["Content-Type"]=="audio/wav"
                        assert urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)==dict(model=["voice-model"],smart_format=["true"],language=["zh-CN"])
                        result=dict(results=dict(channels=[dict(alternatives=[dict(transcript="录音草稿")])]))
                    elif provider=="elevenlabs":
                        assert self.headers["xi-api-key"]=="fixture-elevenlabs" and not self.headers.get("Authorization")
                        assert b'name="model_id"' in raw and b'name="language_code"' in raw and b"zh-CN" not in raw
                    else:
                        assert self.headers["Authorization"]=="Bearer fixture-"+provider
                        if provider=="openai":
                            assert b'name="languages[]"' in raw and b"zh-cn" in raw
                        else:
                            assert b'name="language"' in raw and b"zh-CN" not in raw
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(json.dumps(result).encode())
                    return
                if self.path=="/title":
                    assert self.headers["Authorization"]=="Bearer title-fixture"
                    payload=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                    assert payload["max_tokens"]==64 and payload["model"]=="title"
                    title_inputs.append(payload["messages"][-1]["content"])
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(json.dumps(dict(choices=[dict(message=dict(content='Title: “建议”\nignore'))])).encode())
                    return
                if self.path=="/v1/audio/transcriptions":
                    assert self.headers["Authorization"]=="Bearer voice-fixture"
                    raw=self.rfile.read(int(self.headers["Content-Length"]))
                    recordings.append(raw)
                    assert b"private.wav" not in raw and b"audio.wav" in raw and b"voice-model" in raw
                    assert b"zh-CN" in raw and b"recording" in raw
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(json.dumps(dict(text="录音草稿",language="zh",private="secret")).encode())
                    return
                assert self.headers["Authorization"]=="Bearer fixture"
                payload=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                text=payload["messages"][-1]["content"]
                translated_inputs.append(text)
                if text=="服务失败":
                    self.send_error(503)
                    return
                self.send_response(200)
                self.end_headers()
                result="/build" if text=="命令注入" else "translated"
                self.wfile.write(json.dumps(dict(choices=[dict(message=dict(content=result))])).encode())
        translator=ThreadingHTTPServer(("127.0.0.1",0),Translator)
        threading.Thread(target=translator.serve_forever,daemon=True).start()
        hub_env={
            "FUNFLEET_TRANSCRIPTION_URL":f"http://127.0.0.1:{translator.server_port}/v1/audio/transcriptions",
            "FUNFLEET_TRANSCRIPTION_MODEL":"voice-model","FUNFLEET_TRANSCRIPTION_KEY":"voice-fixture",
            "FUNFLEET_TRANSLATION_URL":f"http://127.0.0.1:{translator.server_port}/v1/chat/completions",
            "FUNFLEET_TRANSLATION_MODEL":"fixture","FUNFLEET_TRANSLATION_KEY":"fixture",
            "FUNFLEET_TITLE_URL":f"http://127.0.0.1:{translator.server_port}/title",
            "FUNFLEET_TITLE_MODEL":"title","FUNFLEET_TITLE_KEY":"title-fixture",
            "FUNFLEET_MAX_UPLOAD_BYTES":"5242880",
            "FUNFLEET_TOOL_DETAILS":"1",
            "TELEGRAM_BOT_TOKEN":bot_token,
            "FUNFLEET_TELEGRAM_WEBHOOK_SECRET":uuid.uuid4().hex,
            "FUNFLEET_TELEGRAM_APPROVALS":"1",
            "FUNFLEET_TELEGRAM_NOTIFICATIONS":"1","FUNFLEET_TELEGRAM_EDIT_REVIEWS":"1",
            "FUNFLEET_TELEGRAM_LOCAL_PORT":str(translator.server_port),
            "FUNFLEET_TELEGRAM_WEBAPP_URL":"https://hub.example/",
            "CF_ACCESS_TEAM_DOMAIN":"team.cloudflareaccess.com","CF_ACCESS_AUD":"fleet",
            "CF_ACCESS_ALLOWED_EMAILS":"owner@example.com","CF_ACCESS_JWKS":json.dumps(keyset),
            "FUNFLEET_NAMESPACES": json.dumps({"peers":{"token":peers,"runners":{"alpha":worker}}, "team":{"token":team,"runners":{"alpha":runner}},
                                              "archive":{"token":archive_token,"runners":{"alpha":uuid.uuid4().hex}}}),
            "FUNFLEET_TOKEN": admin, "FUNFLEET_RUNNERS": json.dumps({"alpha": node, "beta": other})}
        extra_services=["openai","deepgram","groq","elevenlabs"]
        for service in extra_services:
            prefix=f"FUNFLEET_{service.upper()}_TRANSCRIPTION"
            hub_env[prefix+"_URL"]=f"http://127.0.0.1:{translator.server_port}/speech/{service}"
            hub_env[prefix+"_KEY"]="fixture-"+service
            hub_env[prefix+"_MODEL"]="voice-model"
        def start_hub():
            processes.append(subprocess.Popen([binary,"hub"],cwd=directory,env=hub_env))
            until(lambda:api("fleet"))
            return processes[-1]
        hub=start_hub()
        check_archive()
        voice="/api/voice/transcription"
        assert api(voice+"/providers")["providers"][0]["id"]=="openai-compatible"
        assert api(voice+"/providers",team)["providers"]==[]
        def transcribe(who,status,lang="zh-CN",mime="audio/wav",mode="standard",provider="openai-compatible"):
            boundary=uuid.uuid4().hex
            parts=[f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'
                    for key,value in [("provider",provider),("mode",mode),("language",lang)]]
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="private.wav"\r\nContent-Type: {mime}\r\n\r\nrecording\r\n--{boundary}--\r\n')
            request=urllib.request.Request("http://127.0.0.1:7310"+voice,data="".join(parts).encode(),
                headers={"Authorization":"Bearer "+who,"Content-Type":"multipart/form-data; boundary="+boundary})
            try:
                with urllib.request.urlopen(request,timeout=5) as res:
                    assert res.status==status and res.headers["cache-control"]=="no-store"
                    assert json.load(res)==(dict(text="录音草稿") if provider=="deepgram" else dict(text="录音草稿",language="zh"))
            except urllib.error.HTTPError as exc:
                assert exc.code==status and b"voice-fixture" not in exc.read(),exc.code
        transcribe(node,401)
        transcribe(team,403)
        transcribe(admin,400,lang="zh_CN")
        transcribe(admin,400,mime="text/html")
        transcribe(admin,400,mode="realtime")
        transcribe(admin,400,provider="unknown")
        assert not recordings
        transcribe(admin,200)
        assert len(recordings)==1
        assert {p["id"] for p in api(voice+"/providers")["providers"]}==set(extra_services+["openai-compatible"])
        for service in extra_services:
            transcribe(admin,200,provider=service)
        assert len(recordings)==5
        legacy=api("fleet?thread=legacy")
        assert legacy["messages"][0]["prompt"]=="old"
        assert legacy["sessions"][0]["title"]=="old" and legacy["sessions"][0]["metadata"]["summary"] is None
        assert api("/api/sessions/legacy/summary",admin,dict(text="Legacy note",titleLocked=True),method="PATCH")["ok"]
        legacy_summary=api("/api/sessions/legacy")["session"]["metadata"]["summary"]
        assert legacy_summary["text"]=="Legacy note" and legacy_summary["updatedAt"]>0
        legacy=api("fleet?thread=legacy")
        assert legacy["sessions"][0]["title"]=="Legacy note" and legacy["sessions"][0]["metadata"]["titleLocked"]
        assert legacy["messages"][0]["prompt"]=="old"
        with urllib.request.urlopen("http://127.0.0.1:7310/health", timeout=3) as response:
            health = json.load(response)
            hub_id=str(uuid.UUID(health["hubId"]))
            assert health == dict(status="ok", protocolVersion=1, capabilities={},hubId=hub_id)
        try:
            api("fleet", node)
            raise AssertionError("runner read the console")
        except urllib.error.HTTPError as exc:
            assert exc.code == 401
        def cf(jwt):
            req=urllib.request.Request("http://127.0.0.1:7310/api/auth",
                data=b'{"cloudflareAccess":true}',headers={"Content-Type":"application/json","Cf-Access-Jwt-Assertion":jwt})
            with urllib.request.urlopen(req,timeout=3) as response:
                return json.load(response)["token"]
        deadline=int(time.time())+300
        valid=assertion(exp=deadline)
        for jwt,limit in [(valid,deadline),(assertion(exp=deadline+86400),None)]:
            issued=cf(jwt)
            payload=issued.split(".")[1]
            decoded=json.loads(base64.urlsafe_b64decode(payload+"=="))
            assert decoded["exp"]==(limit or decoded["iat"]+14400)
            assert api("fleet",issued)["owner"]
        import http.client
        duplicate=http.client.HTTPConnection("127.0.0.1",7310,timeout=3)
        try:
            body=b'{"cloudflareAccess":true}'
            duplicate.putrequest("POST","/api/auth")
            duplicate.putheader("Content-Type","application/json")
            duplicate.putheader("Content-Length",str(len(body)))
            duplicate.putheader("Cf-Access-Jwt-Assertion",valid)
            duplicate.putheader("Cf-Access-Jwt-Assertion",valid)
            duplicate.endheaders(body)
            assert duplicate.getresponse().status==401
        finally:
            duplicate.close()
        for jwt,status in [(valid[:-6]+"AAAAAA",401),("",401),(assertion(exp=1),401),
                (assertion(aud="wrong"),401),(assertion(iss="wrong"),401),
                (assertion(nbf=int(time.time())+600),401),(assertion(email="other@example.com"),403)]:
            try:
                cf(jwt)
                raise AssertionError("invalid assertion allowed")
            except urllib.error.HTTPError as exc:
                assert exc.code==status
        def exchange(access):
            req=urllib.request.Request("http://127.0.0.1:7310/api/auth",
                data=json.dumps({"accessToken":access}).encode(),headers={"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=3) as res:
                assert res.headers["cache-control"]=="no-store"
                return json.load(res)["token"]
        owner_jwt,team_jwt=exchange(admin),exchange(team)
        old=api("/api/pairing",team,{})["code"]
        invitation=api("/api/pairing",team,{})
        code=invitation["code"]
        assert invitation["expiresIn"]==300 and code.startswith("ffpair1.") and team not in code
        paired=api("/api/auth",data=dict(pairingCode=code))["token"]
        assert not api("fleet",paired)["owner"]
        for path,who,data,status in [
            ("/api/pairing",paired,{},401),("/api/pairing",node,{},401),
            ("/api/auth",admin,dict(pairingCode=old),401),
            ("/api/auth",admin,dict(pairingCode=code),401),
            ("/api/auth",admin,dict(pairingCode=code,accessToken=admin),400),
            ("fleet",code,None,401)]:
            try:
                api(path,who,data)
                raise AssertionError("unexpected pairing access")
            except urllib.error.HTTPError as exc:
                assert exc.code==status
        devices="/api/devices/register"
        install=dict(deviceId="fixture",token="abc",platform="phone")
        push_key=base64.b64encode(bytes(range(32))).decode()
        for who,payload,code in [
            (node,install,401),(owner_jwt,dict(install,platform="ios"),400),
            (owner_jwt,dict(install,platform="web"),400),(owner_jwt,dict(install,pushKey="not base64"),400),
            (owner_jwt,dict(install,deviceId="x"*129),400),(owner_jwt,dict(install,preferences={"ready":1}),400),
            (owner_jwt,dict(install,pushKey=push_key,preferences={"ready":False}),200),
            (team_jwt,install,200),(owner_jwt,dict(install,token="new"),200),
            (owner_jwt,dict(install,platform="ios",token="ios",pushKey=push_key.rstrip("=")),200),
            (owner_jwt,dict(install,platform="wear",token="wear",pushKey="ignored"),200)]:
            try:
                assert api(devices,who,payload)==dict(ok=True,hubId=hub_id)
                assert code==200
            except urllib.error.HTTPError as exc:
                assert exc.code==code
        def registry_rows():
            with sqlite3.connect(Path(directory)/"funfleet.sqlite") as db:
                return db.execute("SELECT token,push_key,preferences FROM devices ORDER BY platform").fetchall()
        rows=registry_rows()
        assert len(rows)==3 and rows[0][1]==push_key and rows[2][1] is None
        assert rows[1][0]=="new" and json.loads(rows[1][2])==dict(ready=False,permissionRequest=True,inputRequest=True,modelError=True)
        assert api(devices,team_jwt,dict(token="new"),method="DELETE")==dict(ok=True)
        assert len(registry_rows())==3
        for device in ("new","new","ios","wear"):
            assert api(devices,owner_jwt,dict(token=device),method="DELETE")==dict(ok=True)
        assert not registry_rows()
        hook="/api/telegram/webhook"
        header="X-Telegram-Bot-Api-Secret-Token"
        hook_headers={header:hub_env["FUNFLEET_TELEGRAM_WEBHOOK_SECRET"]}
        chat=dict(id=12345,type="private")
        telegram_message={"chat":chat,"from":dict(id=12345,is_bot=False),"text":"/start fixture"}
        update=dict(update_id=1,message=telegram_message)
        for headers in [{},{header:"x"*32}]:
            try:
                api(hook,admin,update,headers=headers)
                raise AssertionError("Hub credentials substituted for Telegram secret")
            except urllib.error.HTTPError as exc:
                assert exc.code==401
        for edit in [dict(chat=dict(chat,type="group")),dict(chat=dict(chat,id=3)),
                     {"from":dict(id=12345,is_bot=True)},dict(text="/unknown")]:
            assert api(hook,"unused",dict(update,message=dict(telegram_message,**edit)),headers=hook_headers)=={}
        for number,command in [(1,"/start fixture"),(2,"/app")]:
            update=dict(update_id=number,message=dict(telegram_message,text=command))
            response=api(hook,"unused",update,headers=hook_headers)
            assert response["method"]=="sendMessage" and response["chat_id"]==12345
            assert response["reply_markup"]["inline_keyboard"][0][0]["web_app"]==dict(url="https://hub.example/")
            assert bot_token not in str(response) and "fixture" not in str(response)
            assert api(hook,"unused",update,headers=hook_headers)=={}
        def telegram_pending(number,identity=12345):
            message={"chat":dict(chat,id=identity),"from":dict(id=identity,is_bot=False),"text":"/pending"}
            return api(hook,"unused",dict(update_id=number,message=message),headers=hook_headers)["text"]
        assert "绑定" in telegram_pending(3)
        def telegram_data(age=0,identity=12345):
            fields=dict(auth_date=str(int(time.time())-age),query_id="test+space",user=json.dumps(dict(id=identity,first_name="Fixture")))
            message="\n".join(f"{k}={v}" for k,v in sorted(fields.items()))
            secret=hmac.digest(b"WebAppData",bot_token.encode(),"sha256")
            fields["hash"]=hmac.digest(secret,message.encode(),"sha256").hex()
            return urllib.parse.urlencode(fields)
        launch=telegram_data()
        for raw in (launch,telegram_data(86460),telegram_data(-600),launch+"&user=duplicate",launch.replace("12345","12346")):
            try:
                api("/api/auth",data=dict(initData=raw))
                raise AssertionError("unbound or invalid Telegram identity accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code==401
                if raw==launch:
                    assert json.load(exc)["error"]=="not_bound"
                else:
                    assert b"not_bound" not in exc.read()
        for who,code in [(runner,401),(team,200),(team,200),(admin,409)]:
            try:
                bound=api("/api/bind",data=dict(initData=launch,accessToken=who))
                assert code==200 and not api("fleet",bound["token"])["owner"]
            except urllib.error.HTTPError as exc:
                assert exc.code==code
        assert api("/api/bind",data=dict(initData=telegram_data(identity=12346),accessToken=admin))["token"]
        signed=api("/api/auth",data=dict(initData=launch))
        assert signed["user"]["firstName"]=="Fixture"
        assert api("fleet",signed["token"])["readScope"]==api("fleet",team_jwt)["readScope"]
        for encoded,namespace in [(owner_jwt,"default"),(team_jwt,"team")]:
            claims=json.loads(base64.urlsafe_b64decode(encoded.split(".")[1]+"=="))
            assert claims["ns"]==namespace and claims["exp"]-claims["iat"]==14400
        assert api("fleet",owner_jwt)["readScope"]==api("fleet",admin)["readScope"]
        assert api("fleet",team_jwt)["readScope"]!=api("fleet",admin)["readScope"]
        assert len(api("fleet",owner_jwt)["sessions"])==1
        assert not api("fleet",team_jwt)["sessions"]
        assert api("fleet",owner_jwt)["owner"] and not api("fleet",team_jwt)["owner"]
        for url in ["/api/usage/summary","/api/storage/sqlite"]:
            assert api(url,owner_jwt)
            try:
                api(url,team_jwt)
                raise AssertionError("member accessed owner data")
            except urllib.error.HTTPError as exc:
                assert exc.code==403
        for invalid in [lambda:exchange(node),lambda:exchange("invalid"),
                        lambda:api("fleet",owner_jwt+"x"),lambda:api("poll",owner_jwt,{"agents":[],"busy":False})]:
            try:
                invalid()
                raise AssertionError("invalid credential accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code==401
        poll = {"agents": ["codex"], "busy": False}
        def read_event(stream):
            lines = []
            while line := stream.readline().strip():
                lines.append(line)
            assert b"data: refresh" in lines and lines[0].startswith(b"id:")
            return lines[0]

        events = urllib.request.Request("http://127.0.0.1:7310/api/v1/events",
                                        headers={"Authorization": "Bearer " + admin})
        with urllib.request.urlopen(events, timeout=5) as stream:
            first = read_event(stream)
            assert api("poll", node, poll) is None
            second_event = read_event(stream)
            assert first != second_event
        events.add_header("Last-Event-ID", first.decode().split(": ", 1)[1])
        task = dict(id=str(uuid.uuid4()), machine="alpha", agent="codex", prompt="hello 智舰")
        file = dict(name="example.txt",mime="text/plain",data="YQ==")
        for invalid in [dict(files=[dict(file,name="../secret")]),dict(files=[dict(file,data="bad!")]),
                        dict(files=[file],scheduled=1),dict(files=[file]*9)]:
            try:
                api("sessions",admin,dict(task,**invalid))
                raise AssertionError("invalid upload accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code==400
        def subscribe(query,who=owner_jwt,cursor=None):
            headers={"Authorization":"Bearer "+who}
            if cursor:
                headers["Last-Event-ID"]=cursor
            return urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:7310/api/events?"+query,headers=headers),timeout=5)
        def read_sync(stream):
            fields={}
            while line:=stream.readline().strip():
                key,value=line.decode().split(": ",1)
                fields[key]=value
            return fields.get("id"),json.loads(fields["data"])
        with subscribe("all=true") as stream:
            event_id,hello=read_sync(stream)
            assert event_id is None and hello["type"]=="connection-changed" and hello["data"]["resume"]=="gap"
            visibility=dict(subscriptionId=hello["data"]["subscriptionId"],visibility="visible")
            assert api("/api/visibility",owner_jwt,visibility)["ok"]
            for _ in range(2):
                assert api("sessions", admin, task)["id"] == task["id"]
            checkpoint,created=read_sync(stream)
            assert created==dict(type="session-added",sessionId=task["id"])
            assert api("poll", other, poll) is None
            next_cursor,changed=read_sync(stream)
            assert changed==dict(type="machine-updated",machineId="beta")
        with subscribe("all=1&lastEventId=invalid",cursor=checkpoint) as stream:
            assert read_sync(stream)[1]["data"]["resume"]=="ok"
            assert read_sync(stream)==(next_cursor,changed)
        with subscribe("all=true",team_jwt,checkpoint) as stream:
            assert read_sync(stream)[1]["data"]["resume"]=="gap"
        for who in (team_jwt,owner_jwt):
            try:
                api("/api/visibility",who,visibility)
                raise AssertionError("stale or foreign subscription")
            except urllib.error.HTTPError as exc:
                assert exc.code==404
        try:
            subscribe("sessionId="+task["id"],team_jwt)
            raise AssertionError("foreign session stream")
        except urllib.error.HTTPError as exc:
            assert exc.code==404
        with urllib.request.urlopen(events,timeout=5) as stream:
            assert read_event(stream) == second_event
            assert read_event(stream) != second_event
        events.add_header("Last-Event-ID","stale:77")
        with urllib.request.urlopen(events,timeout=5) as stream:
            assert read_event(stream) != second_event
        assert not api("fleet", team)["machines"]
        assert api("poll", runner, poll) is None
        assert not api("fleet?thread=" + task["id"], team)["messages"]
        api("sessions", team, dict(task, prompt="isolated"))
        assert api("poll", runner, poll)["prompt"] == "isolated"
        def review(number):
            return api(hook,"unused",dict(update_id=number,message=dict(telegram_message,text="/review")),headers=hook_headers)
        def callback(number,data,identity=12345):
            query={"id":str(number),"from":dict(id=identity,is_bot=False),"data":data,
                   "message":{"message_id":number,"chat":dict(chat,id=identity),"from":dict(id=123,is_bot=True)}}
            return api(hook,"unused",dict(update_id=number,callback_query=query),headers=hook_headers)
        def notices(number,identity=12345,enabled=True,age=0):
            message={"chat":dict(chat,id=identity),"from":dict(id=identity,is_bot=False),
                     "date":int(time.time())-age,"text":"/notify_on" if enabled else "/notify_off"}
            return api(hook,"unused",dict(update_id=number,message=message),headers=hook_headers)
        assert notices(130,age=300)=={}
        assert "开启" in notices(131)["text"] and notices(131)=={}
        assert "开启" in notices(132,12346)["text"]
        for number,question in [(120,True),(121,False)]:
            ask=dict(key=str(uuid.uuid4()),details='{"targetUnspecified":true,"title":"hidden fixture"}',question=question)
            progress=dict(poll,busy=True,progress=dict(id=task["id"],output="",ask=ask))
            assert api("poll",runner,progress)["allow"] is None
            reply=review(number)
            assert "reply_markup" not in reply and "hidden fixture" not in reply["text"]
            assert ("暂无" if question else "未提供读取路径") in reply["text"]
        for number,allow in [(100,True),(110,False)]:
            ask=dict(key=str(uuid.uuid4()),details='{"title":"read local fixture"}')
            progress=dict(poll,busy=True,progress=dict(id=task["id"],output="",ask=ask))
            assert api("poll",runner,progress)["allow"] is None
            first=review(number)
            assert first["protect_content"] and "read local fixture" in first["text"]
            assert ask["key"] not in str(first) and first["chat_id"]==12345
            old=first["reply_markup"]["inline_keyboard"][0][0]["callback_data"]
            if allow:
                api("sessions/"+task["id"]+"/terminal",team,{},headers={"x-funfleet-runner":runner})
                assert "reply_markup" not in review(122)
                assert api("/api/sessions/"+task["id"]+"/switch",team,{})["ok"]
                assert "失效" in callback(123,old)["text"]
            buttons=review(number+1)["reply_markup"]["inline_keyboard"][0]
            data=buttons[0 if allow else 1]["callback_data"]
            assert len(data)<=64 and data!=old
            assert "失效" in callback(number+2,old)["text"]
            assert "失效" in callback(number+3,data,12346)["text"]
            assert "失效" in callback(number+4,"bad:"+data)["text"]
            assert api("poll",runner,progress)["allow"] is None
            result=callback(number+5,data)
            assert result["method"]=="answerCallbackQuery" and result["text"]==("已允许一次" if allow else "已拒绝")
            assert callback(number+5,data)=={}
            assert "失效" in callback(number+6,buttons[1 if allow else 0]["callback_data"])["text"]
            assert api("poll",runner,progress)["allow"]==allow
        until(lambda:len(bot_edits)>=2)
        assert sorted(bot_edits,key=lambda m:m["message_id"])==[
            dict(chat_id=12345,message_id=mid,text=text,reply_markup=dict(inline_keyboard=[]))
            for mid,text in [(105,"已允许一次"),(115,"已拒绝")]]
        until(lambda:len(bot_notices)>=4)
        assert len(bot_notices)==4 and all(m["chat_id"]==12345 and m["protect_content"] for m in bot_notices)
        assert all(m["reply_markup"]["inline_keyboard"][0][0]["web_app"]["url"]=="https://hub.example/" for m in bot_notices)
        assert sum("审批" in m["text"] for m in bot_notices)==3
        assert sum("回答" in m["text"] for m in bot_notices)==1
        assert all(value not in str(bot_notices) for value in ("fixture",task["id"],bot_token))
        assert "关闭" in notices(133,enabled=False)["text"]
        assert notices(136,age=15)=={}  # delayed opt-in must not undo the opt-out
        assert api("poll",runner,dict(poll,busy=True,progress=dict(id=task["id"],output=""))) is None
        assert api("fleet")["sessions"][0]["prompt"] == task["prompt"]
        service_keys={k:v for k,v in hub_env.items() if k.endswith(("TRANSCRIPTION_KEY","TRANSLATION_KEY","TITLE_KEY","KIMI_QUOTA_KEY"))}
        service_keys["FUNFLEET_KIMI_QUOTA_KEY"]="quota-fixture"
        processes.append(subprocess.Popen([binary, "runner", "start-sync", directory],
            cwd=directory, env={**service_keys,"FUNFLEET_RUNNER_TOKEN": node, "FUNFLEET_GITHUB_KEY":"fixture", "PATH": directory, "FUNFLEET_PARALLEL":"2",
                "FUNFLEET_WORKSPACES":json.dumps({"docs":str(Path(directory)/"docs")}), "FUNFLEET_ACP": '["opencode"]'}))
        until(lambda: api("fleet")["sessions"][0]["state"] == "done")
        until(lambda:len(bot_notices)>=5)
        assert len(bot_notices)==5 and bot_notices[-1]["chat_id"]==12346 and "完成" in bot_notices[-1]["text"]
        assert "关闭" in notices(134,12346,False)["text"]
        suggest=f"/api/sessions/{task['id']}/title-suggestion"
        original_title=api("fleet")["sessions"][0]["title"]
        for _ in range(5):
            assert api(suggest,admin,{})==dict(title="建议")
        for who,code in [(admin,429),(node,401),(team,422),(peers,404)]:
            try:
                api(suggest,who,{})
                raise AssertionError("unexpected title generation")
            except urllib.error.HTTPError as exc:
                assert exc.code==code,exc.code
        assert title_inputs==["User: "+task["prompt"]+"\nAssistant: "+task["prompt"]]*5,title_inputs
        assert api("fleet")["sessions"][0]["title"]==original_title
        machines_url="/api/machines"
        machine_url=machines_url+"/alpha"
        def machine_details(who=admin):
            return next(m for m in api(machines_url,who)["machines"] if m["id"]=="alpha")
        details=machine_details()
        assert not details["metadata"]["supervisedRestart"]
        for machine_id,who,code in [("alpha",admin,500),("missing",admin,404),("alpha",node,401)]:
            try:
                api("/api/machines/"+machine_id+"/restart-runner",who,{})
                raise AssertionError("unsafe restart accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code==code
                if code==500:
                    assert json.load(exc)["code"]=="restart_unsupported"
        assert details["metadata"]["platform"]=="linux" and details["metadata"]["happyCliVersion"]!="unknown"
        assert machine_details(team)["metadata"]["platform"]=="unknown"
        availability=api(machine_url+"/agent-availability")["agents"]
        assert {row["agent"] for row in availability if row["available"]}=={"codex","claude","opencode"}
        assert api(machine_url,admin,dict(displayName="  Build machine  "),"PATCH")["ok"]
        assert machine_details()["metadata"]["displayName"]=="Build machine"
        assert "displayName" not in machine_details(team)["metadata"]
        for who,label,code in [(admin,"a"*65,400),(node,"bad",401)]:
            try:
                api(machine_url,who,dict(displayName=label),"PATCH")
                raise AssertionError("unexpected machine rename")
            except urllib.error.HTTPError as exc:
                assert exc.code==code,exc
        assert api(machine_url,admin,dict(displayName="  "),"PATCH")["ok"]
        assert "displayName" not in machine_details()["metadata"]
        sessions = api("fleet")["sessions"]
        assert len(sessions) == 2 and sessions[0]["output"] == task["prompt"]
        assert sessions[1]["thread"] == "legacy"
        assert sessions[1]["contentRevision"]==0 and not sessions[1]["unread"]
        assert api("fleet?thread="+task["id"])["messages"][0]["tools"] == [dict(id="item_2",title="command_execution",status="completed")]
        assert api("fleet?unread=true")["sessions"][0]["thread"] == task["id"]
        root = task["id"]
        path = "sessions/" + root
        receipt=f"/api/sessions/{root}/read-state"
        page=api("fleet?thread="+root)["page"]
        rev=page["readThroughRevision"]
        assert rev>=1 and page["version"]==0
        transcript=f"/api/sessions/{root}/messages"
        window=api(transcript)
        assert window["page"]["readThroughRevision"]==rev
        assert window["page"]["totalCount"]==4
        assert window["page"]["nextAfterSeq"] is window["page"]["nextAfterAt"] is None
        user,call_row,result_row,reply=window["messages"]
        tool=call_row["content"]["content"]["data"]
        result_data=result_row["content"]["content"]["data"]
        assert tool["type"]=="tool-call" and tool["input"]=={}
        assert result_data["type"]=="tool-call-result" and not result_data["is_error"]
        assert result_data["callId"]==tool["callId"]=="item_2"
        assert call_row["contentRevision"]==result_row["contentRevision"]==0
        assert api(transcript+"/tool-call:item_2/context")["targetMessageId"]==call_row["id"]
        assert user["contentRevision"]==0 and reply["contentRevision"]==rev
        assert api(transcript+"/"+reply["id"]+"/context")["targetMessageId"]==reply["id"]
        assert reply["content"]["content"]["data"]["message"]==task["prompt"]
        start=f'?afterAt={user["invokedAt"]}&afterSeq={user["seq"]}'
        assert api(transcript+start)["page"]["readThroughRevision"]==rev
        cap=f'&untilAt={user["invokedAt"]}&untilSeq={user["seq"]}'
        assert "readThroughRevision" not in api(transcript+start+cap)["page"]
        partial=api(transcript+"?afterAt=0&afterSeq=1&limit=1")["page"]
        assert "readThroughRevision" not in partial and partial["hasMore"]
        assert partial["totalCount"]==4 and partial["nextAfterSeq"]==user["seq"]
        assert partial["nextBeforeSeq"] is partial["nextBeforeAt"] is None
        end=f'?afterAt={reply["createdAt"]}&afterSeq={reply["seq"]}'
        empty=api(transcript+end)
        assert empty["messages"]==[] and not empty["page"]["hasMore"]
        assert empty["page"]["nextAfterSeq"]==reply["seq"] and empty["page"]["readThroughRevision"]==rev
        gap=api(transcript+"?afterAt=0&afterSeq=1&untilAt=1&untilSeq=2")
        assert gap["messages"]==[] and gap["page"]["nextAfterAt"]==1 and gap["page"]["nextAfterSeq"]==2
        assert "readThroughRevision" not in gap["page"]
        assert "readThroughRevision" not in api(transcript+f'?beforeAt={reply["createdAt"]}&beforeSeq={reply["seq"]}')["page"]
        assert api("fleet?thread="+root+"&before=999")["page"] is None
        def mark(body):
            return api(receipt,admin,body,method="PUT")
        manual=dict(type="unread",expectedVersion=0)
        from concurrent.futures import ThreadPoolExecutor
        def device(token):
            try:
                return 200, api(receipt,token,manual,method="PUT")
            except urllib.error.HTTPError as exc:
                return exc.code,json.load(exc)
        with ThreadPoolExecutor(max_workers=2) as executor:
            results=sorted(executor.map(device,[owner_jwt,exchange(admin)]), key=lambda r:r[0])
        assert [code for code,_ in results]==[200,409]
        assert results[0][1]["readState"]==results[1][1]["readState"]
        assert results[0][1]["readState"]["manualUnread"]
        try:
            api("/api/sessions/legacy/read-state",team_jwt,manual,method="PUT")
            raise AssertionError("cross-namespace acknowledgement")
        except urllib.error.HTTPError as exc:
            assert exc.code==404
        # Both namespaces intentionally have the same root ID. Only the owner saw output.
        assert not api("fleet?thread="+root,team_jwt)["page"]["manualUnread"]
        assert api(receipt,team_jwt,manual,method="PUT")["contentRevision"]==0
        for body,code in [(manual,409),(dict(type="read",readRevision=rev+1,expectedVersion=1),400)]:
            try:
                mark(body)
                raise AssertionError("invalid read accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code==code
        stale=mark(dict(type="read",readRevision=rev,expectedVersion=0))
        assert stale["readState"]["manualUnread"] and stale["readState"]["readRevision"]==rev
        assert not mark(dict(type="read",readRevision=rev,expectedVersion=stale["readState"]["version"]))["readState"]["manualUnread"]
        assert not api("fleet?unread=true")["sessions"]
        assert api("fleet?thread="+root,team_jwt)["page"]["manualUnread"]
        notes = f"/api/sessions/{root}/scratchlist"
        assert api(notes+"/limits")["limits"]["maxAttachmentsPerEntry"]==8
        draft_file=dict(filename="draft.txt",mimeType="text/plain",content=base64.b64encode(b"private").decode())
        meta=api(notes+"/upload",admin,draft_file)["attachment"]
        file_url=notes+"/attachments/"+meta["id"]
        assert meta["size"]==7
        req=urllib.request.Request("http://127.0.0.1:7310"+file_url,headers={"Authorization":"Bearer "+admin})
        with urllib.request.urlopen(req,timeout=3) as response:
            assert response.read()==b"private" and response.headers["Content-Type"]=="text/plain"
            assert "no-store" in response.headers["Cache-Control"]
        draft=dict(entryId="attachment",createdAt=12345,attachments=[meta])
        for _ in range(2):
            entry=api(notes,admin,draft)["entry"]
            assert entry["attachments"]==[meta] and entry["createdAt"]==12345 and not entry["text"]
        builtins=api(f"/api/sessions/{root}/slash-commands")["commands"]
        assert {cmd["name"] for cmd in builtins}=={"help","status","permissions","permission","model","reasoning","effort","plan","default","execute","fast"}
        assert all(cmd["source"]=="builtin" and cmd["description"] for cmd in builtins)
        inventory="/api/sessions/search"
        ranked=api(inventory,admin,dict(q=" HELLO   智舰 ",limit="1"))
        assert ranked["q"]=="hello   智舰" and [row["id"] for row in ranked["sessions"]]==[root]
        assert not api(inventory,team,dict(q="hello"))["sessions"]
        assert api(inventory,admin,dict(q=root.upper()))["sessions"][0]["id"]==root
        search_url="/api/sessions/content-search"
        scoped=api(search_url+"?"+urllib.parse.urlencode(dict(query="HELLO 智舰",sessionId=["missing",root]),doseq=True))
        assert scoped==api(search_url,admin,dict(query="hello 智舰",sessionIds=[root]))
        hit,=scoped["results"]
        assert hit["session"]["id"]==root and hit["match"]["messageId"]==reply["id"]
        assert hit["match"]["role"]=="assistant" and "智舰" in hit["match"]["snippet"]
        assert not api(search_url,admin,dict(query="hello",sessionIds=[]))["results"]
        assert not api(search_url+"?query=hello",team)["results"]
        inside=api(f"/api/sessions/{root}/content-search?query=hello&limit=1")
        assert inside["total"]==2 and inside["matches"]==[hit["match"]]
        assert not api(f"/api/sessions/{root}/content-search?query=fixture")["matches"]
        assert api("/api/sessions/scratchlist-status")["sessionIds"]==[root]
        assert not api("/api/sessions/scratchlist-status",team)["sessionIds"]
        detail_url=f"/api/sessions/{root}"
        session=api(detail_url)["session"]
        for row in (session,next(s for s in api("/api/sessions")["sessions"] if s["id"]==root)):
            assert "permissionMode" not in row and "summary" not in row["metadata"]
        assert session["id"]==root and session["metadata"]["machineId"]=="alpha" and not session["thinking"]
        for suffix in ("","?force=true"):
            archive=api(detail_url+"/export"+suffix)
            assert archive["schemaVersion"]==2 and archive["session"]==session
            assert archive["messages"]==api(transcript)["messages"]
            assert archive["scratchlist"]==[entry] and draft_file["content"] not in json.dumps(archive)
        isolated_archive=api(detail_url+"/export",team)
        assert isolated_archive["session"]==api(detail_url,team)["session"]
        assert isolated_archive["session"]["namespace"]!=session["namespace"]
        assert isolated_archive["messages"]==api(transcript,team)["messages"]
        assert isolated_archive["messages"][0]["content"]["content"]["text"]=="isolated"
        assert not isolated_archive["scratchlist"]
        for who,url,data,method,status in [
            (team,"/api/sessions/legacy",None,"GET",404),
            (team,"/api/sessions/legacy/export",None,"GET",404),
            (team,file_url,None,"GET",404),
            (admin,notes,dict(entryId="bad",attachments=[dict(meta,size=5)]),"POST",400),
            (admin,notes,dict(entryId="bad",attachments=[meta,meta]),"POST",400),
            (admin,file_url,None,"DELETE",409),
            (admin,notes+"/attachment",dict(attachments=[]),"PUT",400),
        ]:
            try:
                api(url,who,data,method)
                raise AssertionError("unexpected scratch attachment access")
            except urllib.error.HTTPError as exc:
                assert exc.code==status
                if status==409:
                    assert json.load(exc)["code"]=="scratchlist_attachment_in_use"
        revised=api(notes+"/attachment",admin,dict(text="changed"),method="PUT")["entry"]
        assert revised["attachments"]==[meta]
        detached=api(notes+"/attachment",admin,dict(attachments=[]),method="PUT")["entry"]
        assert detached["text"]=="changed" and not detached["attachments"]
        assert api(file_url,method="DELETE")=={"ok":True}
        api(notes+"/attachment",method="DELETE")
        for idx in range(200):
            api(notes,admin,dict(entryId=f"cap-{idx}",text="limit"))
        assert api(notes,admin,dict(entryId="cap-0",text="retry"))["entry"]["text"]=="limit"
        try:
            api(notes,admin,dict(text="overflow"))
            raise AssertionError("scratch overflow accepted")
        except urllib.error.HTTPError as exc:
            assert exc.code==409 and json.load(exc)["code"]=="scratchlist_at_cap"
        for idx in range(200):
            api(notes+f"/cap-{idx}",method="DELETE")
        note = dict(entryId="one",text="not sent")
        for _ in range(2):
            assert api(notes,admin,note)["entry"]["text"] == "not sent"
        assert len(api(notes)["entries"]) == 1
        assert not api(notes,team)["entries"]
        api(notes + "/one",admin,dict(text="revised"),method="PUT")
        assert api("fleet?notes=true&thread="+root)["notes"][0]["text"] == "revised"
        api(notes + "/one",method="DELETE")
        assert not api(notes)["entries"]
        api(notes,admin,note)
        api(path, admin, dict(unread=False))
        assert not api("fleet?unread=true")["sessions"]
        try:
            api(path, method="DELETE")
            raise AssertionError("deleted unarchived session")
        except urllib.error.HTTPError as exc:
            assert exc.code == 409
        history = "fleet?thread=" + root
        second = dict(task, thread=root, id=str(uuid.uuid4()), prompt="second")
        try:
            api("sessions", admin, dict(second, machine="beta"))
            raise AssertionError("cross-machine resume")
        except urllib.error.HTTPError as exc:
            assert exc.code == 409
        api("sessions", admin, second)
        until(lambda: api(history)["messages"][0]["state"] == "done")
        assert [m["output"] for m in api(history)["messages"]] == ["second", task["prompt"]]
        late=mark(dict(type="read",readRevision=rev,expectedVersion=0))
        assert late["contentRevision"]>rev and api("fleet?unread=true")["sessions"]
        branch_url=f"/api/sessions/{root}/branch"
        branch=dict(requestId=str(uuid.uuid4()),messageId=second["id"],boundary="before",agent="claude",instruction="branch task")
        for who,body,code in [(team,branch,409),(admin,dict(branch,messageLocalId=second["id"]),400)]:
            try:
                api(branch_url,who,body)
                raise AssertionError("invalid branch accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code==code
        child=api(branch_url,admin,branch)["sessionId"]
        assert not api(f"/api/sessions/{child}/scratchlist")["entries"]
        assert api(branch_url,admin,branch)["sessionId"]==child
        try:
            api(branch_url,admin,dict(branch,instruction="different"))
            raise AssertionError("accepted inconsistent branch retry")
        except urllib.error.HTTPError as exc:
            assert exc.code==409 and json.load(exc)["error"]=="Request ID already used with different options"
        child_url="fleet?thread="+child+"&exact="+child
        until(lambda:api(child_url)["messages"][0]["state"]=="done")
        fork=api(child_url)
        assert fork["sessions"][0]["metadata"]["forkedFrom"]==root
        meta=api("/api/sessions/"+child)["session"]["metadata"]
        assert meta["forkedFrom"]==root
        origin=meta["conversationBranch"]
        assert origin==next(s for s in api("/api/sessions")["sessions"] if s["id"]==child)["metadata"]["conversationBranch"]
        assert origin["sourceSessionId"]==root and origin["state"]=="started"
        assert origin["messageId"]==second["id"] and origin["boundary"]=="before"
        assert origin["workspace"]=="current" and origin["mode"]=="visible-text" and origin["messageCount"]==2
        assert len(origin["requestFingerprint"])==64 and origin["createdAt"]>0
        assert "instruction" not in origin and "requestId" not in origin
        ref=fork["messages"][0]["prompt"]
        assert task["prompt"] in ref and "second" not in ref and "branch task" in ref
        api("sessions/"+child,admin,dict(archived=True))
        api("sessions/"+child,method="DELETE")
        assert len(api(history)["messages"])==2
        assert api("poll",other,poll) is None
        move=dict(branch,requestId=str(uuid.uuid4()),targetMachine="beta",targetWorkspace="default",agent="codex",copyScratch=True)
        for wrong,status in [(dict(move,targetWorkspace="missing"),409),(dict(move,targetWorkspace=None),400)]:
            try:
                api(branch_url,admin,wrong)
                raise AssertionError("invalid migration destination")
            except urllib.error.HTTPError as exc:
                assert exc.code==status
        attached=api(notes+"/upload",admin,draft_file)["attachment"]
        unused=api(notes+"/upload",admin,draft_file)["attachment"]
        api(notes,admin,dict(entryId="portable",text="private scratch",attachments=[attached]))
        copy=api(branch_url,admin,move)["sessionId"]
        moved_notes=f"/api/sessions/{copy}/scratchlist"
        assert api(moved_notes)==api(notes)
        api(notes+"/portable",method="DELETE")
        api(notes+"/attachments/"+attached["id"],method="DELETE")
        assert api(branch_url,admin,move)["sessionId"]==copy
        assert api(moved_notes)["entries"][0]["text"]=="private scratch"
        req=urllib.request.Request("http://127.0.0.1:7310"+moved_notes+"/attachments/"+attached["id"],headers={"Authorization":"Bearer "+admin})
        with urllib.request.urlopen(req,timeout=3) as response:
            assert response.read()==b"private"
        try:
            api(moved_notes+"/attachments/"+unused["id"])
            raise AssertionError("unreferenced draft copied")
        except urllib.error.HTTPError as exc:
            assert exc.code==404
        api(notes+"/attachments/"+unused["id"],method="DELETE")
        assert api("/api/sessions/"+copy)["session"]["metadata"]["conversationBranch"]["state"]=="launching"
        remote=api("poll",other,poll)
        assert "private scratch" not in str(remote) and attached["id"] not in str(remote)
        assert remote["id"]==copy and remote["resume"] is None and task["prompt"] in remote["prompt"]
        snapshot_poll=dict(poll,project=True,pinned_fork=True)
        native_id=str(uuid.uuid4())
        turn_id=str(uuid.uuid4())
        report=dict(id=copy,success=True,output="remote",resume=native_id,codex_turn=turn_id)
        api("poll",other,dict(snapshot_poll,report=report))
        try:
            api("/api/machines/beta/paths/exists",admin,dict(paths=["default"]))
            raise AssertionError("old Runner accepted path queries")
        except urllib.error.HTTPError as exc:
            assert exc.code==409
        base=f"/api/sessions/{copy}"
        preview=api(base+"/fork-preview",admin,dict(intent="current"))
        assert preview["boundary"]["nativeTurnId"]==turn_id
        assert preview["counts"]==dict(kept=2,excluded=0)
        for token in [node,team]:
            try:
                api(base+"/fork-preview",token,dict(intent="current"))
                raise AssertionError("unauthorized preview")
            except urllib.error.HTTPError as exc:
                assert exc.code in (401,404,409)
        def snapshot_job():
            incoming=api("poll",other,snapshot_poll)
            if not incoming:
                return False
            job=incoming["project"]
            assert job["view"]==dict(action="forksnapshot",native=native_id,turn=turn_id,workspace="default"),job
            # A new message in flight must invalidate a reviewed snapshot.
            api(base+"/messages",admin,dict(text="concurrent",localId="added"))
            result=dict(id=job["id"],success=True,output=str(uuid.uuid4()))
            active=api("poll",other,dict(snapshot_poll,result=result))
            assert active["resume"]==native_id and active["prompt"]=="concurrent"
            api("poll",other,dict(snapshot_poll,report=dict(report,id=active["id"],codex_turn=str(uuid.uuid4()))))
            return True
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending=pool.submit(api,base+"/fork",admin,dict(latestCompleted=True,boundary=preview["boundary"]),timeout=15)
            until(snapshot_job)
            try:
                pending.result()
                raise AssertionError("source changed while forking")
            except urllib.error.HTTPError as exc:
                assert exc.code==409 and json.load(exc)["code"]=="boundary_moved"
        latest=api("fleet?thread="+copy)["messages"][0]
        assert latest["canRewind"] and latest["canForkLatest"]
        older=api(f'fleet?thread={copy}&before={latest["seq"]+1}')["messages"]
        assert older[0]["canForkBefore"] and older[0]["canRewind"] and "canForkLatest" not in older[0]
        assert "canForkBefore" not in older[1] and "canRewind" not in older[1]
        api("poll",other,poll)
        assert "canForkLatest" not in api("fleet?thread="+copy)["messages"][0]
        collab=base+"/collaboration-mode"
        for who,mode,code in [(node,"plan",401),(team,"plan",404),(admin,"bad",400),(admin,"plan",409)]:
            try:
                api(collab,who,dict(mode=mode))
                raise AssertionError("invalid collaboration change")
            except urllib.error.HTTPError as exc:
                assert exc.code==code
        capable=dict(poll,codex_models=["gpt-5.4"],codex_plan=True,codex_tiers=True)
        api("poll",other,capable)
        def verify_empty_spawn():
            spawn="/api/machines/beta/spawn"
            options=dict(directory="default",agent="codex",model="gpt-5.4",modelReasoningEffort="high",
                         serviceTier="standard",collaborationMode="plan",startingMode="remote")
            for patch,code in [(dict(directory="/tmp"),"outside_workspace_roots"),
                    (dict(sessionType="worktree"),"runner_upgrade_required")]:
                rejected=api(spawn,admin,dict(options,**patch))
                assert rejected["type"]=="error" and rejected["code"]==code
            unavailable=api(spawn,admin,dict(agent="agy",directory="default"))
            assert unavailable["code"]=="agent_unavailable" and unavailable["agent"]=="agy"
            for who,patch,code in [(node,{},401),
                    (admin,dict(yolo=True),400),(admin,dict(startingMode="pty"),400)]:
                try:
                    api(spawn,who,dict(options,**patch))
                    raise AssertionError("unsafe spawn")
                except urllib.error.HTTPError as exc:
                    assert exc.code==code,exc
            created=api(spawn,admin,options)
            assert created["type"]=="success"
            blank=created["sessionId"]
            messages=f"/api/sessions/{blank}/messages"
            assert not api(messages)["messages"] and not api("fleet?thread="+blank)["messages"]
            assert api("poll",other,capable) is None
            for local in ("first","first","second"):
                api(messages,admin,dict(localId=local,text=local))
            first=api("poll",other,capable)
            assert first["prompt"]=="first" and first["resume"] is None and first["plan"]
            assert first["model"]=="gpt-5.4" and first["effort"]=="high" and first["standard_tier"]
            assert api("poll",other,dict(capable,parallel=2)) is None
            resume=str(uuid.uuid4())
            api("poll",other,dict(capable,report=dict(id=first["id"],success=True,output="one",resume=resume)))
            second=api("poll",other,capable)
            assert second["prompt"]=="second" and second["resume"]==resume
            api("poll",other,dict(capable,report=dict(id=second["id"],success=True,output="two",resume=resume)))
            assert len(api(messages)["messages"])==4 and len(api("fleet?thread="+blank)["messages"])==2
            archive=f"/api/sessions/{blank}/archive"
            restore=f"/api/sessions/{blank}/resume"
            reopen=f"/api/sessions/{blank}/reopen"
            for endpoint,who,body,status in [(archive,node,{},401),(archive,team,{},404),
                    (restore,team,{},404),(restore,node,{},401),(restore,admin,dict(permissionMode="yolo"),400)]:
                try:
                    api(endpoint,who,body)
                    raise AssertionError("unauthorized lifecycle request")
                except urllib.error.HTTPError as exc:
                    assert exc.code==status,exc
            assert api(archive,method="POST")==dict(ok=True)
            assert api(archive,admin,{})==dict(ok=True,alreadyArchived=True)
            assert api("poll",other,poll) is None
            for who,code in [(admin,409),(team,404),(node,401)]:
                try:
                    api(reopen,who,{})
                    raise AssertionError("incompatible Runner or unauthorized reopen")
                except urllib.error.HTTPError as exc:
                    assert exc.code==code,exc
            assert api("fleet?exact="+blank)["sessions"][0]["archived"]==1
            api("poll",other,capable)
            for resumed in (True,False):
                assert api(reopen,admin,{})==dict(ok=True,sessionId=blank,resumed=resumed)
            assert api("poll",other,capable) is None
            assert api(archive,admin,{})==dict(ok=True)
            try:
                api(restore,admin,dict(permissionMode="plan"))
                raise AssertionError("Claude permission mode applied to Codex")
            except urllib.error.HTTPError as exc:
                assert exc.code==400
            assert api("fleet?exact="+blank)["sessions"][0]["archived"]==1
            for body in (None,{}):
                assert api(restore,admin,body,method="POST")==dict(type="success",sessionId=blank)
            assert api("poll",other,capable) is None
            api(messages,admin,dict(localId="third",text="third"))
            try:
                api(archive,admin,{})
                raise AssertionError("archived queued turn")
            except urllib.error.HTTPError as exc:
                assert exc.code==409
            assert not api(reopen,admin,{})["resumed"]
            third=api("poll",other,capable)
            assert third["resume"]==resume and third["prompt"]=="third"
            api("poll",other,dict(capable,report=dict(id=third["id"],success=True,output="three",resume=resume)))
            api("sessions/"+blank,admin,dict(archived=True))
            api("sessions/"+blank,method="DELETE")
        verify_empty_spawn()
        assert api(collab,admin,dict(mode="plan"))==dict(ok=True)
        assert api(base)["session"]["collaborationMode"]=="plan"
        try:
            api("sessions",admin,dict(task,id=str(uuid.uuid4()),machine="beta",thread=copy,allowPeerWrites=True))
            raise AssertionError("peer writes enabled in persistent plan")
        except urllib.error.HTTPError as exc:
            assert exc.code==400
        for who,route,body,code in [(node,"model",dict(model="fast"),401),(team,"model",dict(model="fast"),404),
                (admin,"model",dict(model="--bad"),400),(admin,"model",dict(model="gpt-5.4",effort="high"),400),
                (admin,"service-tier",dict(serviceTier=None),400),(admin,"effort",dict(effort="low"),400),(admin,"model-reasoning-effort",dict(modelReasoningEffort="bad"),400)]:
            try:
                api(base+"/"+route,who,body)
                raise AssertionError("invalid session configuration")
            except urllib.error.HTTPError as exc:
                assert exc.code==code
        assert api(base+"/model",admin,dict(model="gpt-5.4"))["ok"]
        assert api(base+"/service-tier",admin,dict(serviceTier="fast"))["ok"]
        assert api("fleet?thread="+copy)["serviceTier"]=="fast"
        reasoning=base+"/model-reasoning-effort"
        assert api(reasoning,admin,dict(modelReasoningEffort="xhigh"))["ok"]
        assert api(base)["session"]["modelReasoningEffort"]=="xhigh"
        def defaults_for_copy():
            return api("fleet?exact="+copy)["sessions"][0]["sessionDefaults"]
        assert defaults_for_copy()==dict(model="gpt-5.4",effort="xhigh")
        api(base+"/messages",admin,dict(localId="plan-test",text="planned continuation"))
        assert defaults_for_copy() is None
        try:
            api(base+"/model",admin,dict(model=None))
            raise AssertionError("changed model during queued work")
        except urllib.error.HTTPError as exc:
            assert exc.code==409
        try:
            api(collab,admin,dict(mode="default"))
            raise AssertionError("changed plan with queued work")
        except urllib.error.HTTPError as exc:
            assert exc.code==409
        assert api("poll",other,poll) is None
        assert api("poll",other,dict(capable,codex_tiers=False)) is None
        planned=api("poll",other,capable)
        assert planned["fast"] and "standard_tier" not in planned
        assert planned["plan"] and planned["resume"]==native_id
        assert planned["model"]=="gpt-5.4" and planned["effort"]=="xhigh"
        api("poll",other,dict(capable,report=dict(report,id=planned["id"],codex_turn=str(uuid.uuid4()))))
        assert api(collab,admin,dict(mode="default"))==dict(ok=True)
        api(reasoning,admin,dict(modelReasoningEffort=None))
        api(base+"/model",admin,dict(model=None))
        assert api(base)["session"]["model"] is None and api(base)["session"]["modelReasoningEffort"] is None
        api("sessions/"+copy,admin,dict(archived=True))
        api("sessions/"+copy,method="DELETE")
        assert len(api(history)["messages"])==2
        api(path, admin, dict(title="Rename", pinned=True))
        assert api("fleet?q=rename")["sessions"][0]["pinned"] == 1
        pin=f"/api/sessions/{root}/pin"
        for mode in ("global","project","none","global"):
            assert api(pin,admin,dict(mode=mode),method="PUT")==dict(ok=True)
            entry=api(detail_url)["session"]
            assert entry["globalPinned"]==(mode=="global") and entry["pinned"]==(mode=="project")
            assert not api(detail_url,team)["session"]["globalPinned"]
        assert api("fleet")["sessions"][0]["globalPinned"]==1
        try:
            api(pin,admin,dict(mode="all"),method="PUT")
            raise AssertionError("unknown pin mode")
        except urllib.error.HTTPError as exc:
            assert exc.code==400
        api(path, admin, dict(archived=True))
        assert api("fleet?archived=true")["sessions"][0]["thread"] == root
        api(path, admin, dict(archived=False, pinned=False))
        slow = dict(second, id=str(uuid.uuid4()), prompt="slow")
        api("sessions", admin, slow)
        until(lambda: api(history)["messages"][0]["output"] == "slow")
        assert api(history)["messages"][0]["state"] == "running"
        def manage(*args):
            raw=subprocess.check_output([binary,*args],cwd=directory,env={
                "FUNFLEET_RUNNER_TOKEN":node,"PATH":directory},text=True,timeout=10)
            assert node not in raw and "slow" not in raw
            return json.loads(raw)
        diagnosis=manage("doctor")
        assert diagnosis["hubHealthy"] and diagnosis["runnerAuthenticated"]
        assert "codex" in diagnosis["agents"]
        assert manage("runner","status")["machine"]=="alpha"
        assert manage("runner","list")[0]["id"]==slow["id"]
        for who,code in [(other,404),(owner_jwt,401)]:
            try:
                api("runner/sessions/"+root+"/stop",who,{},method="POST")
                raise AssertionError("stopped a session with the wrong identity")
            except urllib.error.HTTPError as exc:
                assert exc.code==code
        assert manage("runner","stop-session",root)["state"]=="cancelled"
        assert not manage("runner","list")
        assert api(history)["messages"][0]["state"] == "cancelled"
        rest_session=f"/api/sessions/{root}"
        another=dict(slow,id=str(uuid.uuid4()))
        api("sessions",admin,another)
        until(lambda: api(history)["messages"][0]["state"]=="running")
        for who,method,endpoint,code in [(peers,"POST",rest_session+"/abort",404),(peers,"DELETE",rest_session,404),
                                         (node,"POST",rest_session+"/abort",401),(admin,"DELETE",rest_session,409)]:
            try:
                api(endpoint,who,method=method)
                raise AssertionError("unexpected lifecycle mutation")
            except urllib.error.HTTPError as exc:
                assert exc.code==code,(endpoint,exc.code)
        later = dict(second, id=str(uuid.uuid4()), scheduled=int(time.time()) + 3600)
        api("sessions", admin, later)
        assert api(rest_session+"/abort",admin,{})==dict(ok=True)
        assert api(history,team)["messages"][0]["state"]=="running"
        assert [r["state"] for r in api(history)["messages"][:2]]==["queued","cancelled"]
        try:
            api(rest_session+"/abort",admin,{})
            raise AssertionError("aborted a future message")
        except urllib.error.HTTPError as exc:
            assert exc.code==409
        listing=api("/api/sessions?active=true&order=updatedAt")
        summary=next(s for s in listing["sessions"] if s["id"]==root)
        assert summary["active"] and summary["futureScheduledMessageCount"]==1
        assert listing["serverTime"]<summary["nextScheduledAt"]==later["scheduled"]*1000
        api("sessions", admin, dict(task, id=str(uuid.uuid4()), agent="claude", prompt="claude reply"))
        until(lambda: api("fleet")["sessions"][0]["output"] == "claude reply")
        claude_id=api("fleet")["sessions"][0]["thread"]
        assert api("fleet?thread="+claude_id)["messages"][0]["tools"]==[dict(id="agent",title="Agent",status="completed"),dict(id="a",parentId="agent",title="Read",status="completed")]
        claude_base=f"/api/sessions/{claude_id}"
        api(claude_base+"/model",admin,dict(model="claude-sonnet-4-6",effort="medium"))
        assert api(claude_base)["session"]["effort"]=="medium"
        api(claude_base+"/effort",admin,dict(effort="high"))
        for mode in ("plan","default"):
            subprocess.run([binary,"set-mode",claude_id[:8],mode],env={"FUNFLEET_TOKEN":admin},check=True,timeout=8)
            assert api("fleet?exact="+claude_id)["sessions"][0]["permissionMode"]==mode
            continuation=dict(task,id=str(uuid.uuid4()),agent="claude",thread=claude_id,prompt="claude-mode-"+mode)
            if mode=="plan":
                try:
                    api("sessions",admin,dict(continuation,allowPeerWrites=True))
                    raise AssertionError("allowed delegation in Claude plan mode")
                except urllib.error.HTTPError as exc:
                    assert exc.code==400
            api("sessions",admin,continuation)
            until(lambda:api("fleet?thread="+claude_id)["messages"][0]["output"]==continuation["prompt"])
        assert api(history)["messages"][0]["state"] == "queued"
        api("sessions/" + later["id"] + "/cancel", admin, {})
        api(path, admin, dict(archived=True))
        assert api(rest_session,method="DELETE")==dict(ok=True)
        assert not api(history)["messages"]
        assert not api(notes)["entries"]
        def terminal_decide(thread,runner,request,action,user=admin):
            key=request["key"]
            outcome=subprocess.run([binary,"resume",thread],
                input=f"/allow wrong-key\n{action.format(key=key)}\n/exit\n",
                env={"FUNFLEET_TOKEN":user,"FUNFLEET_RUNNER_TOKEN":runner},
                capture_output=True,text=True,timeout=12)
            assert outcome.returncode==0 and "does not match" in outcome.stderr and "Decision rejected" not in outcome.stderr,outcome
            pending=[json.loads(line)["approval"] for line in outcome.stdout.splitlines() if '"approval"' in line]
            assert pending and pending[0]["key"]==key
            assert not api("fleet?thread="+thread,user)["terminalControlled"]
        for agent, effort in [("opencode","xhigh"),("claude","xhigh"),("codex","invalid")]:
            try:
                api("sessions",admin,dict(task,id=str(uuid.uuid4()),agent=agent,effort=effort))
                raise AssertionError("unsupported effort accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code==400
        for invalid in ("fixture//model","fixture/../model","/model","fixture/","fixture/-option"):
            try:
                api("sessions",admin,dict(task,id=str(uuid.uuid4()),agent="opencode",model=invalid))
                raise AssertionError("unsafe ACP model accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code==400
        png="iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
        unsupported=str(uuid.uuid4())
        api("sessions",admin,dict(task,id=unsupported,agent="opencode",files=[dict(name="photo.png",mime="image/png",data=png)]))
        until(lambda:api("fleet?thread="+unsupported)["messages"][0]["state"]=="failed")
        assert "does not advertise image prompts" in api("fleet?thread="+unsupported)["messages"][0]["output"]
        acp_root = str(uuid.uuid4())
        mode_route=f"/api/sessions/{acp_root}/permission-mode"
        def set_mode(mode,code=0):
            result=subprocess.run([binary,"set-mode",acp_root[:8],mode],env={"FUNFLEET_TOKEN":admin},capture_output=True,text=True,timeout=8)
            assert result.returncode==code and (code or acp_root in result.stdout),result
        for allow in [True, False]:
            msg = dict(task,id=acp_root,agent="opencode",model="fixture/test-v2",effort="medium")
            if not allow:
                set_mode("yolo",2)
                set_mode("plan")
                assert api(f"/api/sessions/{acp_root}")["session"]["permissionMode"]=="plan"
                settings_url=f"/api/sessions/{acp_root}/"
                for route,body in [("model",dict(model="provider/../bad")),("effort",dict(effort="high")),
                                    ("model-reasoning-effort",dict(modelReasoningEffort="xhigh"))]:
                    try:
                        api(settings_url+route,admin,body)
                        raise AssertionError("invalid OpenCode default accepted")
                    except urllib.error.HTTPError as exc:
                        assert exc.code==400
                assert api(settings_url+"model",admin,dict(model="legacy"))["ok"]
                assert api(settings_url+"model-reasoning-effort",admin,dict(modelReasoningEffort="medium"))["ok"]
                assert api("fleet?exact="+acp_root)["sessions"][0]["sessionDefaults"]==dict(model="legacy",effort="medium")
                assert api(settings_url.rstrip("/"))["session"]["modelReasoningEffort"]=="medium"
                assert api(settings_url+"model-reasoning-effort",admin,dict(modelReasoningEffort=None))["ok"]
                msg.update(id=str(uuid.uuid4()), thread=acp_root, prompt="follow",model=None,effort=None)
            api("sessions", admin, msg)
            until(lambda: api("fleet")["approvals"])
            request = api("fleet")["approvals"][0]
            options_url=f"/api/sessions/{acp_root}/opencode-reasoning-effort-options"
            choices=api(options_url)
            if allow:
                assert choices==dict(success=True,currentValue="medium",options=[dict(value="low"),dict(value="medium")],
                                    currentModelId="fixture/test-v2",targetModelId="fixture/test-v2"),choices
            else:
                assert not choices["success"] and "options" not in choices
            for who,path,status in [(team,options_url,404),(node,options_url,401),(admin,options_url.replace("opencode","kimi"),400)]:
                try:
                    api(path,who)
                    raise AssertionError("unauthorized effort options")
                except urllib.error.HTTPError as exc:
                    assert exc.code==status
            summary=next(s for s in api("/api/sessions")["sessions"] if s["id"]==request["thread"])
            assert summary["pendingRequestsCount"]==1 and summary["pendingRequestKinds"]==["permission"]
            assert summary["pendingRequests"][0]["id"]==request["key"]
            assert api("fleet?thread="+acp_root)["messages"][0]["tools"]==[dict(id="7",title="read fixture",status="pending")]
            assert request["task"] == msg["id"] and "read fixture" in request["details"]
            if allow:
                assert telegram_pending(4).startswith("待审批 0 · 待回答 0")
                pending_text=telegram_pending(5,12346)
                assert pending_text.startswith("待审批 1 · 待回答 0")
                assert "fixture" not in pending_text and request["task"] not in pending_text
            set_mode("default",4)
            for token,mode,status in [(admin,"default",409),(admin,"yolo",400),(team,"plan",404),(node,"plan",401)]:
                try:
                    api(mode_route,token,dict(mode=mode))
                    raise AssertionError("unsafe mode switch accepted")
                except urllib.error.HTTPError as exc:
                    assert exc.code==status
            assert json.loads(request["details"]).get("targetUnspecified",False) == (not allow)
            route = "sessions/" + msg["id"] + "/decision"
            decision = dict(key=request["key"], allow=allow)
            for who, body, status in [(node, decision, 401), (admin, dict(decision, key="wrong"), 409)]:
                try:
                    api(route, who, body)
                    raise AssertionError("accepted unauthorized or stale approval")
                except urllib.error.HTTPError as exc:
                    assert exc.code == status
            terminal_decide(acp_root,node,request,"/allow {key}" if allow else "/deny {key}")
            until(lambda: api("fleet")["sessions"][0]["state"] == "done")
            assert api("fleet")["sessions"][0]["output"] == ("selected" if allow else "cancelled")
            try:
                api(options_url)
                raise AssertionError("stale effort options")
            except urllib.error.HTTPError as exc:
                assert exc.code==409 and json.load(exc)["code"]=="session_inactive"
            assert api("fleet?thread="+acp_root)["messages"][0]["tools"]==[dict(id="7",title="read fixture",status="completed" if allow else "failed")]
            usage=api("fleet?thread="+acp_root)["messages"][0]["usage"]
            assert usage["turns"]==2 and usage["generationMs"] is not None
            assert (usage["inputTokens"],usage["outputTokens"],usage["cacheReadTokens"])==(10,2,3)
            assert (usage["contextUsed"],usage["contextWindow"])==(800,1000)
        assert "opencode" in api("fleet")["machines"][0]["toolApprovalAgents"]
        denied=dict(msg,id=str(uuid.uuid4()),denyToolRequests=True)
        api("sessions",admin,denied)
        api("sessions",admin,denied)
        for override,code in [({"denyToolRequests":False},409),({"agent":"codex"},400),({"allowPeerWrites":True},400)]:
            try:
                api("sessions",admin,dict(denied,**override))
                raise AssertionError("invalid tool policy accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code==code
        until(lambda:api("fleet?thread="+acp_root)["messages"][0]["state"]=="done")
        latest=api("fleet?thread="+acp_root)
        assert not latest["approvals"] and latest["messages"][0]["denyToolRequests"]
        assert latest["messages"][0]["output"]=="cancelled"
        set_mode("default")
        assert api(f"/api/sessions/{acp_root}")["session"]["permissionMode"]=="default"
        back=dict(denied,id=str(uuid.uuid4()),prompt="back to build")
        api("sessions",admin,back)
        until(lambda:api("fleet?thread="+acp_root)["messages"][0]["state"]=="done")
        assert api("fleet?thread="+acp_root)["messages"][0]["output"]=="cancelled"
        rejected=str(uuid.uuid4())
        api("sessions",admin,dict(task,id=rejected,agent="opencode",model="fixture/test-v2",effort="high"))
        until(lambda:api("fleet?thread="+rejected)["messages"][0]["state"]=="failed")
        assert "unsupported ACP configuration choice" in api("fleet?thread="+rejected)["messages"][0]["output"]
        github = "/api/settings/github-credential"
        assert api(github)["revision"] == 0 and not api(github)["configured"]
        for who, method, path, data, code in [
            (team,"GET",github,None,403),
            (team,"PUT",github,{},403),
            (team,"DELETE",github+"?expectedRevision=0",None,403),
            (team,"POST",github+"/recheck",{},403),
            (admin,"DELETE",github+"?expectedRevision=",None,400),
            (admin,"PUT",github,dict(token="x"*4096,expectedRevision=0),413),
            (admin,"PUT",github,dict(token="fixture"),400),
            (admin,"PUT",github,dict(token="fixture-secret-no-key",expectedRevision=0),503),
            (admin,"DELETE",github+"?expectedRevision=2",None,409),
        ]:
            try:
                api(path,who,data,method)
                raise AssertionError("unexpected GitHub settings access")
            except urllib.error.HTTPError as exc:
                assert exc.code==code and b"fixture-secret" not in exc.read()
                assert exc.headers["cache-control"]=="no-store" and exc.headers["referrer-policy"]=="no-referrer"
        assert api(github+"?expectedRevision=0",method="DELETE")["revision"]==1
        def cli(*args, text=None):
            return json.loads(subprocess.check_output([binary, *args], cwd=directory,
                env={"FUNFLEET_TOKEN": admin}, input=text, text=True, timeout=10))

        class EmptyPeer(BaseHTTPRequestHandler):
            created=[]
            def reply(self,body):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(body).encode())
            def do_POST(self):
                task=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                self.created.append(task["id"])
                self.reply(dict(thread=task["id"]))
            def do_GET(self):
                if self.path=="/api/hub-settings":
                    self.reply(dict(peerSpawnDefaults=dict(agent="codex")))
                else:
                    self.reply(dict(sessions=[dict(thread=self.created[0])],messages=[]))
        with ThreadingHTTPServer(("127.0.0.1",0),EmptyPeer) as fake:
            threading.Thread(target=fake.serve_forever,daemon=True).start()
            timeout=subprocess.run([binary,"spawn-peer","--machine","alpha","--name","missing","message"],
                env={"FUNFLEET_TOKEN":admin,"FUNFLEET_URL":f"http://127.0.0.1:{fake.server_port}",
                     "HAPI_WAIT_ACTIVE_SECS":"0.4"},capture_output=True,text=True,timeout=5)
            fake.shutdown()
            assert timeout.returncode==4 and len(EmptyPeer.created)==1 and EmptyPeer.created[0] in timeout.stderr
        peer = cli("spawn-peer", "--name=peer-fixture", "--agent=codex", "--machine=alpha", "--wait=3.5",
                   "--message-file=-", text="peer message")["thread"]
        assert cli("search-peers", "peer-fixture")[0]["thread"] == peer
        status_env={"FUNFLEET_URL":"https://alice:private@hub.example/private?key=private",
                    "FUNFLEET_TOKEN":"private","FUNFLEET_RUNNER_TOKEN":"private"}
        report=subprocess.check_output([binary,"auth","status"],env=status_env,text=True,timeout=5)
        assert "https://hub.example" in report and "private" not in report and "alice" not in report
        assert report.count("set (environment)")==2 and "FUNFLEET_PEER_TOKEN: missing" in report
        for retired in ("notify","connect"):
            result=subprocess.run([binary,retired],env={},capture_output=True,text=True,timeout=5)
            assert result.returncode==1 and "direct-connect" in result.stderr
        for command in ["auth","ping-peer","inspect-peer","search-peers","spawn-peer","runner","terminal","job","hub","doctor","resume","import","mcp","attach","detach"]:
            assert command in subprocess.check_output([binary,command,"--help"],env={},text=True,timeout=5)
        for flag in ("-h", "--help"):
            assert "runner team <workspace>" in subprocess.check_output(
                [binary, "runner", "team", flag], env={}, text=True, timeout=5
            )
        assert cli("inspect-peer","--limit=1",peer[:8])["session"]["thread"]==peer
        assert cli("search-peers","--limit=1","--","--unknown","words")==[]
        assert cli("inspect-peer",peer[:8])["session"]["thread"]==peer
        assert cli("inspect-peer",f'[other title](/sessions/{peer})')["session"]["thread"]==peer
        until(lambda: cli("inspect-peer", peer)["session"]["state"] == "done")
        assert not cli("ping-peer","--list")
        assert not api("fleet?active=true")["sessions"]
        assert cli("ping-peer","--list","--all")[0]["thread"] == peer
        message_file = Path(directory) / "msg.txt"
        message_file.write_text("second")
        cli("ping-peer","--wake","--delivery-mode=queue",peer,"--message-file="+str(message_file))
        until(lambda: cli("inspect-peer", peer)["messages"][0]["output"] == "second")
        assert len(cli("inspect-peer", peer)["messages"]) == 2
        limited = cli("inspect-peer", peer, "--limit", "1")["messages"]
        assert len(limited) == 1 and limited[0]["output"] == "second"
        activity = cli("usage", "--since", "7d", "--json")
        assert activity["schema"] == "hapi.activity.v1" and activity["localMachineId"] is None
        assert activity["hubUrl"] == "http://127.0.0.1:7310"
        assert activity["until"] - activity["since"] == 7 * 86400000
        historic = cli("usage", "--since=2020-01-01", "--until", "2020-01-02T01:00:00+01:00", "--json")
        assert historic["since"] == 1577836800000 and historic["until"] == 1577923200000
        assert subprocess.check_output([binary, "usage"], cwd=directory, env={"FUNFLEET_TOKEN":admin}, text=True).startswith("Agents worked ")
        for args, code in [(["--since","32d"],2), (["--until"],2), (["--since=bad"],2), ([],3)]:
            result = subprocess.run([binary,"usage","--json",*args], cwd=directory,
                                    env={"FUNFLEET_TOKEN":"wrong"}, capture_output=True, timeout=10)
            assert result.returncode == code and not result.stdout and result.stderr, result
        assert subprocess.check_output([binary,"-v"]) == subprocess.check_output([binary,"--version"])
        by_id = {s["id"]: s for s in activity["sessions"]}
        assert len(by_id[peer]["turns"]) == 2
        assert len(by_id[acp_root]["waits"]) == 2
        assert all(w["end"] >= w["start"] for w in by_id[acp_root]["waits"])

        def stats(path, who):
            req = urllib.request.Request("http://127.0.0.1:7310/api/" + path,
                headers={"Authorization":"Bearer " + who})
            with urllib.request.urlopen(req, timeout=5) as response:
                return json.load(response)

        storage=stats("storage/sqlite",admin)
        assert storage["databaseBytes"]>0 and storage["path"]=="funfleet.sqlite"
        assert storage["totalBytes"]==sum(storage[key] for key in ("databaseBytes","walBytes","shmBytes"))
        assert len(stats("activity",team)["sessions"]) == 1
        for period in ("7d","30d","all"):
            summary=stats("usage/summary?timeZone=UTC&range="+period,admin)
            totals=summary["totals"]
            assert totals["requests"] >= 2 and totals["totalTokens"] == totals["requests"]*12, totals
            assert totals["uncachedTokens"] == totals["requests"]*9
            for group in ("byModel","byAgent","daily"):
                assert sum(row["totalTokens"] for row in summary[group]) == totals["totalTokens"]
            assert {row["key"] for row in summary["byAgent"]} == {"codex","claude","opencode"}
        from datetime import datetime, timedelta
        from zoneinfo import ZoneInfo
        with sqlite3.connect(Path(directory)/"funfleet.sqlite") as db:
            latest=db.execute("SELECT max(ended) FROM sessions WHERE usage IS NOT NULL").fetchone()[0]
        for zone in ("Asia/Shanghai","America/New_York","Asia/Kathmandu"):
            page=stats("usage/summary?range=7d&timeZone="+zone,admin)
            assert page["timeZone"]==zone
            today=datetime.fromtimestamp(page["range"]["to"]/1000,ZoneInfo(zone))
            start=today.replace(hour=0,minute=0,second=0,microsecond=0)-timedelta(days=6)
            assert page["range"]["from"]==int(start.timestamp()*1000)
            assert page["daily"][-1]["key"]==datetime.fromtimestamp(latest,ZoneInfo(zone)).date().isoformat()
        for url, who, expected in [("usage/summary",team,403),("usage/summary?range=2d",admin,400),
                                    ("usage/summary?timeZone=bad",admin,400),("storage/sqlite", team, 403),("activity?since=1",admin,400)]:
            try:
                stats(url,who)
                raise AssertionError("invalid stats request accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code == expected
        assert api("fleet?q=peer%20message")["sessions"][0]["thread"] == peer
        assert api("fleet?q=" + peer)["sessions"][0]["thread"] == peer

        local_env=dict(FUNFLEET_TOKEN=admin,FUNFLEET_RUNNER_TOKEN=node)
        listed=subprocess.run([binary,"resume"],env=local_env,input="",capture_output=True,text=True,timeout=10)
        assert listed.returncode==1 and "funfleet resume <session-id>" in listed.stderr
        assert listed.stdout.startswith("1. ") and any(line.endswith("  "+peer) for line in listed.stdout.splitlines())
        assert not api("fleet?thread="+peer)["terminalControlled"]
        available=subprocess.check_output([binary,"resume","--json"],env=local_env,text=True,timeout=10)
        assert peer in [json.loads(line)["id"] for line in available.splitlines()]
        import pty, select, termios
        with tempfile.TemporaryDirectory() as home:
            auth_env={"HOME":home}
            saved=Path(home)/".funfleet/console-auth.json"
            denied_login=subprocess.run([binary,"auth","login"],input="fake",text=True,env=auth_env,capture_output=True,timeout=5)
            assert denied_login.returncode!=0 and not saved.exists()
            master,slave=pty.openpty()
            login=subprocess.Popen([binary,"auth","login"],env=auth_env,stdin=slave,stderr=slave,stdout=slave)
            try:
                prompt=b""
                while b"Enter token:" not in prompt:
                    assert select.select([master],[],[],5)[0]
                    prompt+=os.read(master,2048)
                assert not termios.tcgetattr(slave)[3]&termios.ECHO
                os.write(master,admin.encode()+b"\n")
                assert login.wait(timeout=5)==0
                assert termios.tcgetattr(slave)[3]&termios.ECHO
                assert admin.encode() not in os.read(master,2048)
            finally:
                if login.poll() is None:
                    login.kill()
                    login.wait()
                os.close(master)
                os.close(slave)
            assert saved.stat().st_mode&0o777==0o600 and saved.parent.stat().st_mode&0o777==0o700
            def auth_status(**extra):
                result=subprocess.check_output([binary,"auth","status"],env=dict(auth_env,**extra),text=True,timeout=5)
                assert admin not in result
                return result
            assert "set (saved)" in auth_status()
            assert "set (saved)" not in auth_status(FUNFLEET_URL="https://other.example")
            assert "set (saved)" not in auth_status(FUNFLEET_NO_SAVED_AUTH="1")
            assert "set (environment)" in auth_status(FUNFLEET_TOKEN="fixture")
            assert peer in subprocess.check_output([binary,"inspect-peer",peer],env=auth_env,text=True,timeout=5)
            saved.chmod(0o644)
            assert subprocess.run([binary,"auth","status"],env=auth_env,capture_output=True,timeout=5).returncode!=0
            subprocess.run([binary,"auth","logout"],env=auth_env,check=True,timeout=5)
            assert not saved.exists() and "set (saved)" not in auth_status()
        master,slave=pty.openpty()
        picker=subprocess.Popen([binary,"resume"],env=local_env,stdin=slave,stdout=slave)
        os.close(slave)
        try:
            os.write(master,b"/peer-fixture\n1\n")
            until(lambda:api("fleet?thread="+peer)["terminalControlled"])
            os.write(master,b"/exit\n")
            assert picker.wait(timeout=10)==0
            assert not api("fleet?thread="+peer)["terminalControlled"]
        finally:
            os.close(master)
            if picker.poll() is None:
                picker.kill()
                picker.wait()
        wrong=subprocess.run([binary,"resume",peer],input="/exit\n",text=True,env=dict(local_env,FUNFLEET_RUNNER_TOKEN=other),timeout=10)
        assert wrong.returncode!=0
        terminal=subprocess.Popen([binary,"resume",peer],env=local_env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        try:
            until(lambda:api("fleet?thread="+peer)["terminalControlled"])
            try:
                api("sessions",admin,dict(task,id=str(uuid.uuid4()),thread=peer,prompt="blocked"))
                raise AssertionError("remote input accepted during terminal control")
            except urllib.error.HTTPError as exc:
                assert exc.code==409
            terminal.stdin.write("terminal input\n")
            terminal.stdin.flush()
            until(lambda:cli("inspect-peer",peer)["messages"][0]["output"]=="terminal input")
            assert api(f"/api/sessions/{peer}/switch",owner_jwt,{})["ok"]
            assert terminal.wait(timeout=10)==0
            assert not api("fleet?thread="+peer)["terminalControlled"]
            assert not any(m["prompt"]=="blocked" for m in cli("inspect-peer",peer)["messages"])
        finally:
            if terminal.poll() is None:
                terminal.kill()
                terminal.wait()
        import signal
        pane=Path(directory)/"tmux"
        pane.write_text("""#!/usr/bin/python3
import os,sys
assert sys.argv[1:]==['display-message','-p','-t','%42','#{pane_width}x#{pane_height}',';','capture-pane','-pe','-t','%42']
assert not any(k.startswith('FUNFLEET_') for k in os.environ)
print('80x24')
print('visible text')
""")
        pane.chmod(0o700)
        sharing=subprocess.Popen([binary,"terminal",peer,"--share-tmux","%42"],env=dict(local_env,PATH=directory))
        screen=f"sessions/{peer}/screen"
        try:
            until(lambda:api(screen,owner_jwt)==dict(readOnly=True,cols=80,rows=24,text="visible text\n"))
            for who,code in [(team,404),(node,401)]:
                try:
                    api(screen,who)
                    raise AssertionError("unauthorized terminal screen")
                except urllib.error.HTTPError as exc:
                    assert exc.code==code
            sharing.send_signal(signal.SIGINT)
            assert sharing.wait(timeout=10)==0
        finally:
            if sharing.poll() is None:
                sharing.kill()
                sharing.wait()
        try:
            api(screen)
            raise AssertionError("terminal screen retained after disconnect")
        except urllib.error.HTTPError as exc:
            assert exc.code==404
        legacy=dict(share=str(uuid.uuid4()),text="legacy")
        auth={"x-funfleet-runner":node}
        for size in ("-1x1","0x1","80x10001","80"):
            try:
                api(screen,admin,legacy,"PUT",headers={**auth,"x-funfleet-size":size})
                raise AssertionError("invalid pane size")
            except urllib.error.HTTPError as exc:
                assert exc.code==400
        for run in [dict(text="different",bold=True),dict(text="legacy",fg=16777216,bold=False)]:
            try:
                api(screen,admin,dict(legacy,runs=[run]),"PUT",headers=auth)
                raise AssertionError("invalid screen styling")
            except urllib.error.HTTPError as exc:
                assert exc.code==400
        api(screen,admin,legacy,"PUT",headers=auth)
        assert api(screen)==dict(readOnly=True,text="legacy")
        try:
            api(screen+"/input",admin,dict(code=legacy["share"],challenge="guess",input=dict(key="Enter")))
            raise AssertionError("read-only input accepted")
        except urllib.error.HTTPError as exc:
            assert exc.code==403
        api(screen,admin,dict(legacy,text=None),"PUT",headers=auth)
        interactive=dict(legacy,interactive=True)
        with ThreadPoolExecutor(max_workers=1) as executor:
            waiting=executor.submit(api,screen,admin,interactive,"PUT",headers={**auth,"x-funfleet-wait-input":"1"})
            until(lambda:api(screen).get("challenge"))
            before=api(screen)["challenge"]
            assert not waiting.done()
            key=dict(code=legacy["share"],challenge=before,input=dict(text="wake"))
            assert api(screen+"/input",admin,key)["queued"]
            assert waiting.result(timeout=2)["input"]==key["input"]
            assert api(screen)["challenge"]!=before
            assert "input" not in api(screen,admin,interactive,"PUT",headers=auth)
        def queue_terminal_input():
            assert "input" not in api(screen,admin,interactive,"PUT",headers=auth)
            challenge=api(screen)["challenge"]
            assert api(screen+"/input",admin,dict(code=legacy["share"],challenge=challenge,input=dict(key="Enter")))["queued"]
        def check_terminal_reset():
            try:
                api(screen)
                raise AssertionError("stale terminal frame survived lifecycle change")
            except urllib.error.HTTPError as exc:
                assert exc.code==404
            assert "input" not in api(screen,admin,interactive,"PUT",headers=auth)
            api(screen,admin,dict(legacy,text=None),"PUT",headers=auth)
        second_screen=screen+"s/2"
        alternate=dict(interactive,share=str(uuid.uuid4()),text="second")
        for slot in ("0","5"):
            try:
                api(screen+"s/"+slot,admin,alternate,"PUT",headers=auth)
                raise AssertionError("invalid terminal number")
            except urllib.error.HTTPError as exc:
                assert exc.code==400
        queue_terminal_input()
        api(second_screen,admin,alternate,"PUT",headers=auth)
        assert api(second_screen)["text"]=="second" and api(screen+"s/1")==api(screen)
        try:
            api(second_screen+"/input",admin,dict(code=legacy["share"],challenge=api(second_screen)["challenge"],input=dict(key="Enter")))
            raise AssertionError("terminal code accepted across slots")
        except urllib.error.HTTPError as exc:
            assert exc.code==403
        assert "input" not in api(second_screen,admin,alternate,"PUT",headers=auth)
        api("sessions/"+peer+"/terminal",admin,{},headers=auth)
        try:
            api(screen,admin,interactive,"PUT",headers=auth)
            raise AssertionError("queued input delivered under local control")
        except urllib.error.HTTPError as exc:
            assert exc.code==409
        assert api(f"/api/sessions/{peer}/switch",owner_jwt,{})["ok"]
        check_terminal_reset()
        try:
            api(second_screen)
            raise AssertionError("second terminal survived local takeover")
        except urllib.error.HTTPError as exc:
            assert exc.code==404
        queue_terminal_input()
        api(f"/api/sessions/{peer}/archive",admin,{})
        api("sessions/"+peer,admin,dict(archived=False))
        check_terminal_reset()
        # Keep the real server separate from any existing tmux server on the runner.
        tmux_env=dict(PATH="/usr/bin:/bin",HOME=directory,TMUX_TMPDIR=directory,LANG="C.UTF-8")
        target=subprocess.check_output(["tmux","-f","/dev/null","new-session","-d","-P","-F","#{pane_id}",
            "-x","80","-y","10","printf 'old-history\\n'; seq 1 20; printf '\\033[1;3;4;31mvisible-终端\\033[0m\\n'; exec cat"],
            env=tmux_env,text=True,timeout=8).strip()
        sharing=subprocess.Popen([binary,"terminal",peer,"--share-tmux",target,"--color"],env=dict(tmux_env,**local_env))
        try:
            until(lambda:"visible-终端" in api(screen,owner_jwt)["text"])
            frame=api(screen,owner_jwt)
            assert frame["readOnly"] and "old-history" not in frame["text"]
            assert (frame["cols"],frame["rows"])==(80,10)
            assert "\x1b" not in frame["text"] and "".join(r["text"] for r in frame["runs"])==frame["text"]
            assert any("visible-终端" in r["text"] and r["fg"]==0x800000 and r["bold"] and r["italic"] and r["underline"] for r in frame["runs"])
            subprocess.run(["tmux","resize-window","-x","92","-y","12"],env=tmux_env,check=True,timeout=5)
            subprocess.run(["tmux","send-keys","-t",target,"refresh-line","Enter"],env=tmux_env,check=True,timeout=5)
            until(lambda:"refresh-line" in api(screen,owner_jwt)["text"])
            frame=api(screen,owner_jwt)
            assert (frame["cols"],frame["rows"])==(92,12)
            sharing.kill()
            sharing.wait(timeout=5)
            def frame_expired():
                try:
                    api(screen,owner_jwt)
                except urllib.error.HTTPError as exc:
                    assert exc.code==404
                    return True
                return False
            until(frame_expired)
            sharing=subprocess.Popen([binary,"terminal",peer,"--share-tmux",target,"--allow-input"],
                env=dict(tmux_env,**local_env),stderr=subprocess.PIPE,text=True)
            def input_code(process):
                for _ in range(3):
                    line=process.stderr.readline()
                    if line.startswith("Input code: "):
                        return line.split()[-1]
                raise AssertionError("interactive terminal did not start")
            code=input_code(sharing)
            def interactive_frame():
                frame=api(screen,owner_jwt)
                assert not frame["readOnly"] and code not in str(frame)
                return frame
            until(interactive_frame)
            challenge=interactive_frame()["challenge"]
            request=dict(code=code,challenge=challenge,input=dict(text="interactive-中文"))
            for who,patch,status in [(team,{},404),(node,{},401),(admin,dict(code="wrong"),403),
                                     (admin,dict(input=dict(text="bad\n")),400),
                                     (admin,dict(input=dict(resize=[0,24])),400),
                                     (admin,dict(input=dict(key="unknown")),400)]:
                try:
                    api(screen+"/input",who,dict(request,**patch))
                    raise AssertionError("unauthorized or unsafe terminal input")
                except urllib.error.HTTPError as exc:
                    assert exc.code==status,exc
            assert api(screen+"/input",owner_jwt,request)==dict(queued=True)
            try:
                api(screen+"/input",owner_jwt,request)
                raise AssertionError("input replay")
            except urllib.error.HTTPError as exc:
                assert exc.code==409
            until(lambda:"interactive-中文" in interactive_frame()["text"])
            request.update(challenge=interactive_frame()["challenge"],input=dict(key="Enter"))
            assert api(screen+"/input",admin,request)["queued"]
            until(lambda:interactive_frame()["text"].count("interactive-中文")==2)
            subprocess.run(["tmux","set-window-option","synchronize-panes","on"],env=tmux_env,check=True,timeout=5)
            assert sharing.wait(timeout=8)!=0
            until(frame_expired)
            subprocess.run(["tmux","set-window-option","synchronize-panes","off"],env=tmux_env,check=True,timeout=5)
            sharing=subprocess.Popen([binary,"terminal",peer,"--share-tmux",target,"--allow-input"],
                env=dict(tmux_env,**local_env),stderr=subprocess.PIPE,text=True)
            code=input_code(sharing)
            until(interactive_frame)
            old_input=dict(code=code,challenge=interactive_frame()["challenge"],input=dict(text="old process"))
            subprocess.run(["tmux","respawn-pane","-k","-t",target,"exec cat"],env=tmux_env,check=True,timeout=5)
            assert sharing.wait(timeout=8)!=0
            until(frame_expired)
            try:
                api(screen+"/input",owner_jwt,old_input)
                raise AssertionError("input accepted after pane process changed")
            except urllib.error.HTTPError as exc:
                assert exc.code==404
            screen=second_screen
            sharing=subprocess.Popen([binary,"terminal",peer,"--new-tmux","--allow-input"],cwd=directory,
                env=dict(tmux_env,**local_env,FUNFLEET_TERMINAL_SLOT="2",
                         FUNFLEET_WRITE_MODEL_KEY="fixture",FUNFLEET_WRITE_ROOT=directory),stderr=subprocess.PIPE,text=True)
            code=input_code(sharing)
            until(interactive_frame)
            def deliver_terminal(**action):
                current=interactive_frame()["challenge"]
                assert api(screen+"/input",owner_jwt,dict(code=code,challenge=current,input=action))["queued"]
            deliver_terminal(resize=[80,24])
            until(lambda:interactive_frame()["cols"]==80 and interactive_frame()["rows"]==24)
            deliver_terminal(text='test -z "$(env | grep ^FUNFLEET_)" && echo isolated-$$')
            until(lambda:"echo isolated-" in interactive_frame()["text"])
            deliver_terminal(key="Enter")
            until(lambda:any(line.startswith("isolated-") and line[9:].isdigit() for line in interactive_frame()["text"].splitlines()))
            deliver_terminal(key="Disconnect")
            assert sharing.wait(timeout=10)==0
            until(frame_expired)
            screen=f"sessions/{peer}/screen"
        finally:
            if sharing.poll() is None:
                sharing.kill()
                sharing.wait()
            subprocess.run(["tmux","kill-server"],env=tmux_env,timeout=5)
        jobs=f"/api/sessions/{peer}/jobs"
        entry=jobs+"/build-fixture"
        generation=str(uuid.uuid4())
        assert api(entry,admin,dict(label="sample",runId=generation,total=10,done=1),method="PUT")["job"]["status"]=="running"
        assert cli("job","list",peer)["jobs"][0]["stale"] is False
        assert cli("inspect-peer",peer)["session"]["attachedJob"]["done"]==1
        previous_order=[s["thread"] for s in api("fleet?progress=off")["sessions"]]
        earlier=next(s for s in reversed(previous_order) if s!=peer)
        pin_job=f"/api/sessions/{earlier}/jobs/pin"
        api(pin_job,admin,dict(label="priority"),method="PUT")
        assert earlier in [s["thread"] for s in api("fleet?progress=jobs")["sessions"][:2]]
        assert [s["thread"] for s in api("fleet?progress=off")["sessions"]]==previous_order
        api(pin_job,method="DELETE")
        for body,verb,code in [(dict(label="replacement",runId="other"),"PUT",409),
                               (dict(done=-1),"PATCH",400),(dict(expectedRunId="old"),"PATCH",409),
                               (dict(startedAt=1),"PATCH",400)]:
            try:
                api(entry,admin,body,method=verb)
                raise AssertionError("invalid job write accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code==code
        assert api(entry,admin,dict(expectedRunId=generation,done=9),method="PATCH")["job"]["done"]==9
        try:
            api(jobs,team)
            raise AssertionError("cross-namespace job read")
        except urllib.error.HTTPError as exc:
            assert exc.code==404
        api(entry,admin,dict(expectedRunId=generation,status="completed"),method="PATCH")
        assert cli("inspect-peer",peer)["session"]["attachedJob"] is None
        api(entry+"?expectedRunId="+generation,method="DELETE")
        assert not api(jobs)["jobs"]
        created=cli("job","set",peer,"batch","--label","import","--progress","fraction","--done","1","--remaining","7","--total","8")["job"]
        assert created["remaining"]==7 and created["done"]==1
        run_id=created["runId"]
        updated=cli("job","update",peer,"batch","--expected-run-id",run_id,"--done","3")["job"]
        assert updated["done"]==3 and updated["total"]==8
        stale_route=jobs+"/batch/clear-stale"
        observed={k:updated[k] for k in ("startedAt","heartbeatAt","runId")}
        try:
            api(stale_route,admin,observed)
            raise AssertionError("cleared fresh job")
        except urllib.error.HTTPError as exc:
            assert exc.code==409
        with sqlite3.connect(Path(directory)/"funfleet.sqlite") as db:
            db.execute("UPDATE session_jobs SET body=json_set(body,'$.heartbeatAt',1) WHERE thread=? AND name='batch'",(peer,))
        assert api(jobs)["jobs"][0]["stale"]
        assert api(stale_route,admin,dict(observed,heartbeatAt=1))["ok"]
        cli("job","set",peer,"progress","--label","sync","--run-id","x")
        assert cli("job","clear",peer,"progress","--expected-run-id","x")["ok"]
        subprocess.run([binary,"job","run",peer,"fixture","--label","key isolation","--progress","unknown","--","/usr/bin/python3","-c",
            'import os; assert not any(k.endswith(("TRANSCRIPTION_KEY","TRANSLATION_KEY","TITLE_KEY","KIMI_QUOTA_KEY")) for k in os.environ)'],
            cwd=directory,env={**service_keys,"FUNFLEET_TOKEN":admin},check=True,timeout=10)
        for command,expected in [("/bin/true","completed"),("/bin/false","failed")]:
            job=subprocess.run([binary,"job","run",peer,"fixture","--label","runtime","--progress","unknown","--",command],
                cwd=directory,env={"FUNFLEET_TOKEN":admin},timeout=10)
            assert (job.returncode==0)==(expected=="completed")
            assert api(jobs)["jobs"][0]["status"]==expected
        cancelled=subprocess.run([binary,"job","supervise",peer,"cancelled","--label","cancelled",
            "--progress","unknown","--","/bin/sh","-c","touch unexpected"],input=b"",capture_output=True,
            env={"FUNFLEET_TOKEN":admin},cwd=directory,timeout=15)
        assert cancelled.returncode and cancelled.stdout==b"registered\n" and not (Path(directory)/"unexpected").exists()
        assert next(j for j in api(jobs)["jobs"] if j["key"]=="cancelled")["status"]=="failed"
        log=Path(directory)/"supervisor.log"
        def detached(path,command):
            return subprocess.run([binary,"job","run",peer,"background","--label","background",
                "--progress","unknown","--detach","--detach-log",path,"--","/bin/sh","-c",command],
                cwd=directory,env={"FUNFLEET_TOKEN":admin},capture_output=True,timeout=15)
        result=detached(log,'test -z "$FUNFLEET_TOKEN" && echo active && while [ ! -f release ]; do sleep 0.1; done')
        try:
            assert result.returncode==0 and b"registered" in result.stdout
            def background():
                return next(j for j in api(jobs)["jobs"] if j["key"]=="background")
            assert background()["status"]=="running"
            assert log.stat().st_mode & 0o077 == 0
            assert detached(log,"touch stolen").returncode!=0
            assert detached(Path(directory)/"other.log","touch stolen").returncode!=0
            assert not (Path(directory)/"stolen").exists()
            initial=background()
            for _ in range(45):
                time.sleep(1)
                latest=background()
                if latest["heartbeatAt"]>initial["heartbeatAt"]:
                    break
            assert latest["heartbeatAt"]-initial["heartbeatAt"]>=29000
            assert latest["runId"]==initial["runId"] and latest["status"]=="running"
        finally:
            (Path(directory)/"release").touch()
        until(lambda:background()["status"]=="completed")
        assert "active" in log.read_text()
        target=subprocess.Popen(["/bin/sleep","60"])
        start_ms=int(time.time()*1000)-3000
        watch=[binary,"job","attach",peer,"observe","--pid",str(target.pid),"--label","existing",
               "--progress","unknown","--started-at",str(start_ms),"--detail","keep stage"]
        observer=subprocess.Popen(watch,cwd=directory,env={"FUNFLEET_TOKEN":admin},stderr=subprocess.PIPE)
        try:
            until(lambda:any(j["key"]=="observe" and j["status"]=="running" for j in api(jobs)["jobs"]))
        finally:
            target.terminate()
            target.wait(timeout=5)
        assert b"exit code unknown" in observer.communicate(timeout=10)[1] and observer.returncode==0
        observed=next(j for j in api(jobs)["jobs"] if j["key"]=="observe")
        assert observed["status"]=="completed" and observed["detail"]=="keep stage" and observed["startedAt"]==start_ms
        assert subprocess.run(watch,cwd=directory,env={"FUNFLEET_TOKEN":admin},timeout=10).returncode!=0
        countdown=cli("job","set",peer,"clock","--label","clock","--progress","until","--until","+5m")["job"]
        assert countdown["remaining"]==300 and countdown["total"]==300 and countdown["unit"]=="s"
        assert cli("job","clear",peer,"clock")["ok"]
        subprocess.run([binary,"job","run",peer,"meter","--label","meter","--progress","fraction",
                        "--total","5","--remaining","3","--wake-on-terminal","--","/bin/true"],
                       cwd=directory,env={"FUNFLEET_TOKEN":admin},check=True,timeout=10)
        until(lambda:cli("inspect-peer",peer)["messages"][0]["output"]=='Background job "meter" completed.')
        meter=next(j for j in api(jobs)["jobs"] if j["key"]=="meter")
        assert meter["status"]=="completed"
        assert api(jobs+"/meter",admin,dict(status="completed",expectedRunId=meter["runId"]),method="PATCH")["job"]["status"]=="completed"
        subprocess.run([binary,"job","run",peer,"delay","--label","delay","--","sleep","1"],
                       env={"FUNFLEET_TOKEN":admin},check=True,timeout=10)
        delay=next(j for j in api(jobs)["jobs"] if j["key"]=="delay")
        assert delay["total"]==1 and delay["unit"]=="s"
        assert sum(m["prompt"]=='Background job "meter" completed.' for m in cli("inspect-peer",peer)["messages"])==1
        settings="/api/hub-settings"
        patch=dict(peerSpawnDefaults=dict(agent="codex",models={"codex":"gpt-5.4"}))
        for who,body,code in [(team,patch,403),(team_jwt,patch,403),(admin,dict(peerSpawnDefaults=dict(models={"pi":"--bad"})),400)]:
            try:
                api(settings,who,body,method="PUT")
                raise AssertionError("invalid settings update accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code==code
        for invalid in [dict(permissionMode="yolo"),dict(agent="codex",permissionMode="plan"),
                        dict(models={"opencode":"provider/../model"}),dict(models={"codex":"provider/model"})]:
            try:
                api(settings,admin,dict(peerSpawnDefaults=invalid),method="PUT")
                raise AssertionError("invalid launch default accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code==400
        saved=api(settings,admin,dict(peerSpawnDefaults=dict(agent="claude",permissionMode="plan",
                  models={"opencode":"provider/model"})),method="PUT")["peerSpawnDefaults"]
        assert saved["models"]["opencode"]=="provider/model" and saved["permissionMode"]=="plan"
        reserved=api(machine_url+"/spawn",admin,dict(directory="default"))["sessionId"]
        assert api("/api/sessions/"+reserved)["session"]["permissionMode"]=="plan"
        api("sessions/"+reserved,admin,dict(archived=True))
        api("sessions/"+reserved,method="DELETE")
        for planned in (True,False):
            initial=dict(task,id=str(uuid.uuid4()),agent="claude",launchPlan=planned,
                         prompt="spawn-planned" if planned else "spawn-normal")
            sid=initial["id"]
            api("sessions",admin,initial)
            until(lambda:cli("inspect-peer",sid)["session"]["state"]=="done")
            changed="default" if planned else "plan"
            assert api(f"/api/sessions/{sid}/archive",admin,{})["ok"]
            assert api(f"/api/sessions/{sid}/resume",admin,dict(permissionMode=changed))==dict(type="success",sessionId=sid)
            assert api("sessions",admin,initial)["id"]==sid
            try:
                api("sessions",admin,dict(initial,launchPlan=not planned))
                raise AssertionError("launch mode changed on replay")
            except urllib.error.HTTPError as exc:
                assert exc.code==409
            assert api("/api/sessions/"+sid)["session"]["permissionMode"]==changed
            api("sessions/"+sid,admin,dict(archived=True))
            api("sessions/"+sid,method="DELETE")
        for flags,query in [([],"spawn-planned"),(["--permission-mode=default"],"spawn-normal")]:
            spawned_id=cli("spawn-peer","--machine","alpha","--name",query,*flags,query)["thread"]
            until(lambda:cli("inspect-peer",spawned_id)["session"]["state"]=="done")
            api("sessions/"+spawned_id,admin,dict(archived=True))
            api("sessions/"+spawned_id,method="DELETE")
        api(settings,admin,dict(peerSpawnDefaults=dict(permissionMode="default")),method="PUT")
        assert api(settings,owner_jwt,patch,method="PUT")["canEdit"]
        assert not api(settings,team_jwt)["canEdit"]
        assert api(settings,team)["peerSpawnDefaults"]["agent"]=="codex"
        for params,expected_model in [({},"gpt-5.4"),({"agent":"codex"},None)]:
            reserved=api(machine_url+"/spawn",admin,dict(directory="default",parentSessionId=peer,**params))["sessionId"]
            view=api("/api/sessions/"+reserved)["session"]
            assert view["metadata"]["flavor"]=="codex" and view["model"]==expected_model
            assert cli("inspect-peer",reserved)["session"]["metadata"]["groupLeaderId"]==peer
            api("sessions/"+reserved,admin,dict(archived=True))
            api("sessions/"+reserved,method="DELETE")
        for field in ("message","prompt","text"):
            try:
                api(machine_url+"/spawn",admin,{"directory":"default",field:"unexpected"})
                raise AssertionError("spawn silently dropped first message")
            except urllib.error.HTTPError as exc:
                assert exc.code==400 and json.load(exc)["code"]=="spawn_remit_not_supported"
        child=cli("spawn-peer","--machine","alpha","--name","child","--parent",peer,"--message-file","-",text="child")["thread"]
        until(lambda: cli("inspect-peer", child)["session"]["state"]=="done")
        assert cli("inspect-peer",child)["messages"][0]["model"]=="gpt-5.4"
        route="sessions/"+peer+"/dissolve"
        preview=api(route)
        assert len(preview["sessions"])==2
        nested=dict(task,id=str(uuid.uuid4()),parentSessionId=child,scheduled=int(time.time())+3600)
        api("sessions",admin,nested)
        assert cli("inspect-peer",nested["id"])["session"]["metadata"]["groupLeaderId"]==peer
        for who,code in [(team,404),(admin,409)]:
            try:
                api(route,who,preview)
                raise AssertionError("invalid group dissolution accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code==code
        current=api(route)
        assert len(current["sessions"])==3
        assert [t for r in current["sessions"] for t in r["tasks"]]==[nested["id"]]
        queue_terminal_input()
        api(route,admin,current)
        api("sessions/"+peer,admin,dict(archived=False))
        check_terminal_reset()
        api("sessions/"+peer,admin,dict(archived=True))
        assert {r["thread"] for r in api("fleet?archived=true")["sessions"]}=={peer,child,nested["id"]}
        assert cli("inspect-peer",nested["id"])["session"]["state"]=="cancelled"
        api("sessions/"+peer,method="DELETE")
        assert cli("inspect-peer",child)["session"]["metadata"]["groupLeaderId"] is None
        for alias, text in [("default","parallel-root"),("docs","parallel-docs")]:
            spawned=cli("spawn-peer","--machine","alpha","--dir",alias,"--session-type","simple",
                        "--name",text,"--model","gpt-5.3","--effort","medium",text)
            detail=cli("inspect-peer",spawned["thread"])
            assert detail["session"]["workspace"]==alias and detail["session"]["worktree"] is None
            assert detail["messages"][0]["model"]=="gpt-5.3" and detail["messages"][0]["effort"]=="medium"
        for invalid in ("0","-1","inf","NaN","bad"):
            denied=subprocess.run([binary,"spawn-peer","--machine","alpha","--name","blocked","--wait",invalid,"blocked"],
                                  cwd=directory,env={"FUNFLEET_TOKEN":admin},capture_output=True,timeout=5)
            assert denied.returncode==2 and not denied.stdout
        for flag,value in [("--dir","/tmp"),("--session-type","worktree"),("--permission-mode","yolo")]:
            denied=subprocess.run([binary,"spawn-peer","--machine","alpha","--name","blocked",flag,value,"blocked"],
                                  cwd=directory,env={"FUNFLEET_TOKEN":admin},capture_output=True,timeout=10)
            assert denied.returncode and not denied.stdout
        until(lambda: all((Path(directory) / sub / "active").exists() for sub in [".","docs"]))
        assert len(api("fleet?active=true")["sessions"])==2
        (Path(directory) / "complete").touch()
        until(lambda: not api("fleet?active=true")["sessions"])
        original = str(uuid.uuid4())
        api("sessions", admin, dict(task, id=original))
        original_url = "fleet?thread=" + original
        until(lambda: api(original_url)["messages"][0]["state"] == "done")
        api("sessions", admin, dict(task, id=str(uuid.uuid4()), thread=original, prompt="wrong-thread"))
        until(lambda: api(original_url)["messages"][0]["state"] == "failed")
        rejected, previous = api(original_url)["messages"]
        assert rejected["output"] == "Codex did not resume the requested thread" and not rejected["tools"]
        assert previous["output"] == task["prompt"]

        agy=Path(directory)/"agy"
        agy.write_text("""#!/usr/bin/python3
import os, sys, json
assert "FUNFLEET_RUNNER_TOKEN" not in os.environ
if sys.argv[1:]==["--version"]:
    print("agy fixture")
    sys.exit()
assert sys.argv[1:]==["usage","--json"]
print("private startup noise")
print(json.dumps(dict(command=dict(name="usage",data=dict(groups=[
    dict(name="Gemini",account="private",buckets=[
        dict(window="5h",remaining_fraction=0.75,reset_time="2030-01-01T00:00:00Z"),
        dict(window="weekly",remaining_fraction=0.25,reset_time=1900000000),
        dict(window="weekly",remaining_fraction=1.5),
        dict(window="private",remaining_fraction=0.42)])])))))
""")
        agy.chmod(0o700)
        subprocess.run(["git","init","-q",directory],check=True)
        processes.append(subprocess.Popen([binary,"runner","start-sync","--workspace-root="+directory],
            cwd=directory,env={"FUNFLEET_RUNNER_TOKEN":other,"PATH":directory,"FUNFLEET_PROJECT":"1","FUNFLEET_AGENT_QUOTAS":"1","FUNFLEET_ACP":json.dumps(["antigravity"]),"FUNFLEET_CODEX_APP_SERVER":"1","FUNFLEET_TOOL_DETAILS":"1"}))
        until(lambda:any(m["name"]=="beta" and m["online"] and m["codexModels"]==["gpt-5.4"] for m in api("fleet")["machines"]))
        models=api("/api/machines/beta/claude-models")
        assert models==dict(success=True,availableModels=[dict(value="opus[1m]",effortLevels=["max"]),dict(value="haiku",effortLevels=[])])
        probe=dict(task,id=str(uuid.uuid4()),agent="claude",machine="beta",model="opus[1m]",effort="max",prompt="catalog")
        api("sessions",admin,probe)
        until(lambda:api("fleet?thread="+probe["id"])["messages"][0]["state"]=="done")
        endpoint="/api/sessions/"+probe["id"]+"/model"
        assert api(endpoint,admin,dict(model="opus[1m]",effort="max"))["ok"]
        for patch in [dict(model="haiku"),dict(model="opus[1m]",effort="high")]:
            try:
                api(endpoint,admin,patch)
                raise AssertionError("unsupported Claude default effort")
            except urllib.error.HTTPError as exc:
                assert exc.code==400
        assert api(endpoint,admin,dict(model="haiku",effort=None))["ok"]
        api("sessions/"+probe["id"],admin,dict(archived=True))
        api("sessions/"+probe["id"],method="DELETE")
        catalog=api("/api/machines/beta/codex-models")
        assert catalog==dict(success=True,models=[dict(id="gpt-5.4",displayName="GPT 5.4",isDefault=True,
            defaultReasoningEffort="medium",defaultServiceTier=None,supportedReasoningEfforts=["minimal","medium","xhigh"],serviceTiers=["fast","priority"])])
        for endpoint,who,status in [("/api/machines/beta/codex-models",team,503),("/api/usage/quotas",team,403),("/api/machines/alpha/agent-quotas",admin,409)]:
            try:
                api(endpoint,who)
                raise AssertionError("invalid quota request")
            except urllib.error.HTTPError as error:
                assert error.code==status
        api("/api/machines/beta",admin,dict(displayName="Build Host"),"PATCH")
        quotas=api("/api/usage/quotas?refresh=1",timeout=15)
        beta=next(m for m in quotas["machines"] if m["machineId"]=="beta")
        assert beta["supported"] and "private" not in str(quotas)
        assert beta["machineName"]=="Build Host"
        api("/api/machines/beta",admin,dict(displayName=""),"PATCH")
        assert beta["accounts"][0]["planLabel"]=="Plus" and beta["accounts"][0]["note"]=="Spend control limit reached"
        assert beta["accounts"][0]["creditsLabel"]=="1,234.5 credits · 2 free resets"
        assert beta["accounts"][0]["buckets"]==[dict(id="codex-primary",label="5h",usedPercent=25,remainingPercent=75,resetsAt=1900000000000),
            dict(id="extra-primary",label="Review · 24h",group="Review",usedPercent=12,remainingPercent=88,resetsAt=None)]
        claude_quota=beta["accounts"][1]
        assert claude_quota["agent"]=="claude" and claude_quota["status"]=="ok"
        assert [(b["label"],b["remainingPercent"],b["resetsAt"]) for b in claude_quota["buckets"]]==[
            ("5h",98.5,None),("7d",23,1893456000000)]
        agy_quota=beta["accounts"][2]
        assert agy_quota["agent"]=="agy" and agy_quota["status"]=="ok"
        assert [(b["label"],b["remainingPercent"],b["resetsAt"]) for b in agy_quota["buckets"]]==[
            ("Gemini · 5h",75,1893456000000),("Gemini · 7d",25,1900000000000)]
        single=api("/api/machines/beta/agent-quotas",timeout=15)
        assert single==dict(accounts=beta["accounts"],fetchedAt=beta["fetchedAt"])
        refreshed=api("/api/machines/beta/agent-quotas?refresh=true",timeout=15)
        assert refreshed["fetchedAt"]>single["fetchedAt"]
        assert [a["buckets"] for a in refreshed["accounts"]]==[a["buckets"] for a in beta["accounts"]]
        assert api("/api/machines/beta/agent-quotas")==refreshed
        flag=Path(directory)/"quota-mode"
        flag.write_text("pace")
        projected=api("/api/machines/beta/agent-quotas?refresh=true",timeout=15)["accounts"][0]
        bucket=projected["buckets"][0]
        assert bucket["pace"]["status"]=="runsOut"
        assert projected["updatedAt"] < bucket["pace"]["at"] < bucket["resetsAt"]
        for mode,expected in [("account-error",[25]),("limits-error",[])]:
            flag.write_text(mode)
            data=api("/api/machines/beta/agent-quotas?refresh=true",timeout=15)
            codex=data["accounts"][0]
            assert codex["status"]=="error" and "private" not in str(data)
            assert [b["remainingPercent"] for b in codex["buckets"]]==expected
        flag.write_text("broken")
        partial=api("/api/machines/beta/agent-quotas?refresh=true",timeout=15)
        assert partial["accounts"][0]["status"]=="error" and not partial["accounts"][0]["buckets"]
        assert partial["accounts"][2]["status"]=="ok" and "private" not in str(partial)
        assert api("/api/machines/beta/agent-quotas")==partial
        for auth,status in [("key","custom_provider"),("none","unauthenticated")]:
            flag.write_text(auth)
            accounts=api("/api/machines/beta/agent-quotas?refresh=true",timeout=15)["accounts"]
            assert [a["agent"] for a in accounts[:2]]==["codex","claude"]
            for account in accounts[:2]:
                assert account["status"]==status and not account["buckets"] and "private" not in str(account),account
        flag.unlink()
        question_id=str(uuid.uuid4())
        for extra,status in [(dict(machine="alpha"),409),(dict(machine="beta",allowPeerWrites=True),400),(dict(agent="claude"),400)]:
            try:
                api("sessions",admin,dict(task,id=question_id,planMode=True,**extra))
                raise AssertionError("unsupported plan accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code==status
        for invalid in [dict(machine="alpha"),dict(machine="beta",model="other")]:
            try:
                api("sessions",admin,dict(task,id=question_id,effort="minimal",**invalid))
                raise AssertionError("effort was not advertised for this model")
            except urllib.error.HTTPError as exc:
                assert exc.code==400
        api("sessions",admin,dict(task,machine="beta",id=question_id,fast=True,planMode=True,effort="minimal"))
        until(lambda:api("fleet")["approvals"])
        q=api("fleet")["approvals"][0]
        assert api(f"/api/sessions/{question_id}/codex-models")==catalog
        assert q["task"]==question_id and q["question"]==1 and "Choose a color" in q["details"]
        assert api("fleet?thread="+question_id)["messages"][0]["output"]=="partial"
        assert api("fleet?thread="+question_id)["messages"][0]["tools"]==[dict(id="cmd",title="commandExecution",status="in_progress",command="pwd",output="/fixt")]
        route="sessions/"+question_id+"/decision"
        try:
            api(route,admin,dict(key=q["key"],allow=True))
            raise AssertionError("tool grant accepted as an answer")
        except urllib.error.HTTPError as exc:
            assert exc.code==409
        terminal_decide(question_id,other,q,"/answer {key} Blue")
        def optional_question(title):
            return next((item for item in api("fleet")["approvals"] if title in item["details"]),None)
        until(lambda:optional_question("Material?") and api("fleet?thread="+question_id)["messages"][0]["output"]=="partial still running")
        choice=optional_question("Material?")
        assert json.loads(choice["details"])["isBlocking"] is False
        assert json.loads(choice["details"])["prefill"]=="Steel"
        api(route,admin,dict(key=choice["key"],allow=True,answer="Oak"))
        until(lambda:optional_question("Skip?"))
        api(route,admin,dict(key=optional_question("Skip?")["key"],allow=False))
        steer_url="sessions/"+question_id+"/steer"
        steering=dict(id=str(uuid.uuid4()),text="focus on blue")
        for _ in range(2):
            assert api(steer_url,admin,steering)["id"]==steering["id"]
        until(lambda:api("fleet?thread="+question_id)["messages"][0]["state"]=="done")
        final=api("fleet?thread="+question_id)["messages"][0]
        assert final["planMode"]
        assert final["tools"]==[dict(id="cmd",title="commandExecution",status="completed",durationMs=153,exitCode=0,command="pwd",output="/fixture")]
        details=api(f"/api/sessions/{question_id}/messages/tool-call:cmd/context")
        assert details["messages"][1]["content"]["content"]["data"]["input"]["command"]=="pwd"
        assert details["messages"][2]["content"]["content"]["data"]["output"]=="/fixture"
        late_question=optional_question("Ask later?")
        assert late_question["afterTurn"]==1
        api(route,admin,dict(key=late_question["key"],allow=False))
        assert not optional_question("Ask later?")
        assert final["output"].startswith("done blue\n\n![Agent 图片](data:image/png;base64,iVBOR") and final["steering"]==[dict(steering,state="accepted")],final
        try:
            api(steer_url,admin,dict(steering,id=str(uuid.uuid4())))
            raise AssertionError("accepted late steer")
        except urllib.error.HTTPError as exc:
            assert exc.code==409
        elsewhere=optional_question("Elsewhere?")
        assert elsewhere["afterTurn"]==1
        tier=f"/api/sessions/{question_id}/service-tier"
        assert api(tier,admin,dict(serviceTier="standard"))["ok"]
        assert api(f"/api/sessions/{question_id}")["session"]["serviceTier"]=="standard"
        follow_id=str(uuid.uuid4())
        api("sessions",admin,dict(task,id=follow_id,thread=question_id,machine="beta"))
        until(lambda:api("fleet?thread="+question_id)["messages"][0]["output"]=="resumed")
        until(lambda:api("fleet?thread="+question_id)["messages"][0]["state"]=="done")
        assert not optional_question("Elsewhere?")
        try:
            api(route,admin,dict(key=elsewhere["key"],allow=True,answer="duplicate"))
            raise AssertionError("replayed a question resolved in the original CLI")
        except urllib.error.HTTPError as exc:
            assert exc.code==409
        missing = Path(directory) / "missing-thread"
        missing.touch()
        api("sessions", admin, dict(task, id=str(uuid.uuid4()), thread=question_id, machine="beta"))
        until(lambda: api("fleet?thread="+question_id)["messages"][0]["state"] == "failed")
        assert api("fleet?thread="+question_id)["messages"][0]["output"] == "Codex thread not found"
        missing.unlink()
        # The auxiliary runner has not polled during the primary runner's tests.
        assert not api("fleet", team)["machines"][0]["online"]
        first_report = dict(id=root, success=True, resume=str(uuid.uuid4()), output="isolated")
        team_events=subscribe("sessionId="+root,team_jwt)
        assert read_sync(team_events)[1]["type"]=="connection-changed"
        api("poll", runner, dict(poll, report=first_report))
        assert api("fleet", team)["machines"][0]["online"]
        scheduled = dict(second, id=str(uuid.uuid4()), scheduled=int(time.time()) + 2)
        api("sessions", team, scheduled)
        assert api("poll", runner, poll) is None
        until(lambda: int(time.time()) >= scheduled["scheduled"])
        assert api("poll", runner, poll)["id"] == scheduled["id"]
        lifecycle=[]
        for _ in range(10):
            _,event=read_sync(team_events)
            assert event["sessionId"]==root
            if event["type"]=="message-received":
                expected=next(m for m in api(f"/api/sessions/{root}/messages",team)["messages"] if m["id"]=="reply:"+root)
                assert event["message"]==expected and expected["content"]["role"]=="agent",event
                lifecycle.append("reply")
            if event["type"]=="session-ended":
                lifecycle.append(event["reason"])
            if event["type"]=="scheduled-matured":
                lifecycle.append(event["type"])
                break
        assert lifecycle==["reply","completed","scheduled-matured"],lifecycle
        team_events.close()
        for index in range(41):
            api("sessions", team, dict(task, id=str(uuid.UUID(int=index+1)), prompt=f"new {index}"))
            api("sessions", team, dict(second, id=str(uuid.uuid4()), prompt=f"turn {index}"))
        first = api(history, team)
        assert len(first["sessions"]) == len(first["messages"]) == 40
        more = api(history + "&offset=40&before=" + str(first["messages"][-1]["seq"]), team)
        threads = first["sessions"] + more["sessions"]
        turns = first["messages"] + more["messages"]
        assert len(threads) == len({x["thread"] for x in threads}) == 42
        def next_session(current):
            return api("fleet?compact=true&next_after="+current,team)["sessions"][0]["thread"]
        remote=threads[-1]["thread"]
        assert remote!=root
        api("sessions/"+remote,team,dict(unread=True))
        assert next_session(root)==remote
        assert next_session(remote)==root
        api("sessions/"+remote,team,dict(unread=False))
        assert next_session(root)==threads[1]["thread"]
        assert len(turns) == len({x["id"] for x in turns}) == 43
        message_history=f"/api/sessions/{root}/messages"
        timeline=api(message_history,team)["messages"]
        target=timeline[21]["id"]
        context=api(message_history+"/"+target+"/context",team)
        assert context["targetMessageId"]==target and context["messages"]==timeline[1:42]
        assert context["page"]["hasMore"] and context["page"]["nextBeforeSeq"]==timeline[1]["seq"]
        assert "readThroughRevision" not in context["page"]
        assert api(message_history+"/missing/context",team) is None
        assert len(api("fleet?active=true", team)["sessions"]) == 40
        recent=api("/api/sessions?active=true&limit=41&order=updatedAt",team)["sessions"]
        assert len(recent)==41 and all(row["active"] for row in recent)
        assert all(a["updatedAt"]>=b["updatedAt"] for a,b in zip(recent,recent[1:]))
        assert len(api("/api/sessions?limit=0",team)["sessions"])==1
        assert len(api(inventory,team,dict(q="NEW ",limit=41))["sessions"])==41
        def team_cli(*args):
            return json.loads(subprocess.check_output([binary, *args], cwd=directory,
                env={"FUNFLEET_TOKEN":team}, timeout=10))
        ambiguous=subprocess.run([binary,"inspect-peer","00000000"],env={"FUNFLEET_TOKEN":team},capture_output=True,timeout=10)
        assert ambiguous.returncode==2 and b"ambiguous" in ambiguous.stderr and not ambiguous.stdout
        assert len(team_cli("search-peers","new ")) == 30
        assert len(team_cli("search-peers","--limit","41","--","new ")) == 41
        assert team_cli("search-peers","--","-missing-fixture") == []
        assert len(team_cli("search-peers","new ","--limit","1")) == 1
        full = team_cli("inspect-peer",root,"--limit","100")
        assert [m["id"] for m in full["messages"]] == [m["id"] for m in turns]
        priority = turns[0]["id"]
        api("sessions/" + priority + "/queue",team,dict(prompt="new prompt",first=True))
        api("poll",runner,dict(poll,report=dict(id=scheduled["id"],success=True,output="complete")))
        promoted=api("poll",runner,poll)
        assert promoted["id"]==priority and promoted["prompt"]=="new prompt"
        try:
            api("sessions/" + priority + "/queue",team,dict(prompt="late edit"))
            raise AssertionError("edited running task")
        except urllib.error.HTTPError as exc:
            assert exc.code == 409
        # Advance only the fixture rows to exercise timeouts without a five-minute sleep.
        with sqlite3.connect(Path(directory) / "funfleet-team.sqlite") as db:
            db.execute("UPDATE sessions SET started=unixepoch()-331 WHERE id=?", (priority,))
            db.execute("UPDATE sessions SET created=unixepoch()-601 WHERE state='queued'")
        assert not api("fleet?active=true", team)["sessions"]
        late = dict(id=priority, output="stale", success=True)
        api("poll",runner,dict(poll,report=late))
        last = api(history,team)["messages"][0]
        assert last["state"]=="interrupted" and last["output"]!="stale"
        assert api("poll",runner,poll) is None
        after = dict(second,id=str(uuid.uuid4()),prompt="after offline")
        api("sessions",team,after)
        claimed = api("poll",runner,poll)
        assert claimed["id"] == after["id"] and claimed["resume"] == first_report["resume"]
        assert api("poll",runner,poll) is None
        parallel = dict(poll,parallel=2,workspaces=["default","docs"])
        assert api("poll",runner,parallel) is None
        api("sessions",team,dict(second,id=str(uuid.uuid4())))
        assert api("poll",runner,parallel) is None
        multi=dict(task,id=str(uuid.uuid4()),workspace="docs")
        api("sessions",team,multi)
        assert api("poll",runner,parallel)["workspace"]=="docs"
        api("sessions",team,dict(task,id=str(uuid.uuid4())))
        assert api("poll",runner,parallel) is None
        try:
            api("sessions",team,dict(second,workspace="docs",id=str(uuid.uuid4())))
            raise AssertionError("cross-workspace resume")
        except urllib.error.HTTPError as exc:
            assert exc.code==409
        # Peer credentials follow the running task and its group, never the console.
        assert api("poll", worker, poll) is None
        leader, sibling, outsider = (str(uuid.uuid4()) for _ in range(3))
        api("sessions", peers, dict(task, id=leader, title="Lead"))
        assert "peer_token" not in api("poll", worker, poll)
        api("poll", worker, dict(poll, report=dict(first_report, id=leader)))
        api("sessions", peers, dict(task, id=sibling, parentSessionId=leader))
        api("sessions", peers, dict(task, id=outsider))
        claim = api("poll", worker, dict(poll, peers=True))
        assert claim["id"] == sibling
        key = claim["peer_token"]

        def call(name, **arguments):
            return dict(method="tools/call", params=dict(name=name, arguments=arguments))

        assert api(settings,admin,dict(agentTitlePolicy="name_once"),method="PUT")["agentTitlePolicy"]=="name_once"
        assert api(settings,peers)["agentTitlePolicy"]=="name_once"
        rename="/api/sessions/"+sibling
        assert api(rename,peers,dict(name="User label"),method="PATCH")==dict(ok=True)
        meter_url=f"/api/sessions/{sibling}/jobs/mcp"
        api(meter_url,peers,dict(label="mcp",runId="instance"),method="PUT")
        requests = [
            dict(method="initialize", params=dict(protocolVersion="2025-06-18")),
            dict(method="notifications/initialized"), dict(method="tools/list"),
            call("list_peers", includeInactive=True), call("search_peers", query="Lead"),
            call("inspect_peer", sessionId=leader), call("inspect_peer", sessionId=outsider),
            call("change_title", title="Child"), call("unknown"), dict(method="unknown"),
            call("session_job",action="list"),
            call("session_job",action="update",jobKey="mcp",done=2,total=7,expectedRunId="instance"),
            call("session_job",action="set",jobKey="other"),
            call("session_job",action="clear",jobKey="mcp",expectedRunId="obsolete"),
            call("session_job",action="clear",jobKey="mcp",sessionId=leader),
            call("session_job",action="update",jobKey="mcp",label="other"),
            call("session_job",action="clear",jobKey="mcp",expectedRunId=None),
            call("session_job",action="clear",jobKey="mcp",expectedRunId="instance"),
        ]
        frames = [dict(req, jsonrpc="2.0", id=i) for i, req in enumerate(requests)]
        del frames[1]["id"]
        proc = subprocess.run([binary, "mcp"], env={"FUNFLEET_PEER_TOKEN": key}, text=True,
            input="".join(json.dumps(frame)+"\n" for frame in frames), capture_output=True,
            timeout=15, check=True)
        assert key not in proc.stdout + proc.stderr
        replies = {r["id"]: r for r in map(json.loads, proc.stdout.splitlines())}
        assert 1 not in replies and replies[0]["result"]["protocolVersion"] == "2025-06-18"
        assert len(replies[2]["result"]["tools"]) >= 4
        def payload(index):
            return json.loads(replies[index]["result"]["content"][0]["text"])
        for index in (3, 4):
            assert [s["id"] for s in payload(index)["sessions"]] == [leader]
        assert payload(5)["messages"][0]["output"] == "isolated"
        assert payload(5)["session"]["name"] == "Lead"
        assert api("peer", key, dict(name="search_peers", arguments=dict(query=first_report["resume"], limit=1)))["sessions"][0]["id"] == leader
        assert replies[6]["result"]["isError"] and replies[8]["result"]["isError"]
        assert payload(7) == dict(id=sibling, title="Child")
        assert api("fleet?exact="+sibling,peers)["sessions"][0]["metadata"]["titleLocked"]
        summary_route=rename+"/summary"
        for invalid in ("  ","字"*256):
            try:
                api(summary_route,peers,dict(text=invalid,titleLocked=False),method="PATCH")
                raise AssertionError("invalid summary")
            except urllib.error.HTTPError as exc:
                assert exc.code==400
        assert api(summary_route,peers,dict(text="  Summary-marker  "),method="PATCH")==dict(ok=True)
        saved_summary=api(rename,peers)["session"]["metadata"]["summary"]
        assert saved_summary["text"]=="Summary-marker" and saved_summary["updatedAt"]>0
        assert api("fleet?q=summary-marker",peers)["sessions"][0]["title"]=="Child"
        assert api("/api/sessions/search",peers,dict(q="summary-marker"))["sessions"][0]["id"]==sibling
        assert not api("/api/sessions/search",team,dict(q="summary-marker"))["sessions"]
        assert api(rename,peers,dict(name="Locked manual title"),method="PATCH")["ok"]
        change=dict(name="change_title",arguments=dict(title="Child"))
        try:
            api("peer",key,change)
            raise AssertionError("agent bypassed title lock")
        except urllib.error.HTTPError as exc:
            assert exc.code==409
        assert api("fleet?exact="+sibling,peers)["sessions"][0]["title"]=="Locked manual title"
        assert api(rename,peers,dict(titleLocked=False),method="PATCH")["ok"]
        assert api("peer",key,change)["title"]=="Child"
        assert api("fleet?exact="+sibling,peers)["sessions"][0]["metadata"]["titleLocked"]
        assert api(settings,admin,dict(agentTitlePolicy="allow_rename"),method="PUT")["agentTitlePolicy"]=="allow_rename"
        unlocked=api(rename,peers)["session"]["metadata"]
        assert not unlocked["titleLocked"] and "titleLockSource" not in unlocked
        assert api("/api/sessions/legacy")["session"]["metadata"]["titleLockSource"]=="user"
        api(settings,admin,dict(agentTitlePolicy="name_once"),method="PUT")
        assert api("peer",key,change)["title"]=="Child"
        assert api(rename,peers)["session"]["metadata"]["titleLockSource"]=="name_once"
        assert api(rename,peers,dict(titleLocked=True),method="PATCH")["ok"]
        api(settings,admin,dict(agentTitlePolicy="allow_rename"),method="PUT")
        locked=api(rename,peers)["session"]["metadata"]
        assert locked["titleLocked"] and locked["titleLockSource"]=="user"
        assert replies[9]["error"]["code"] == -32601
        assert "session_job" in {tool["name"] for tool in replies[2]["result"]["tools"]}
        assert payload(10)["jobs"][0]["key"]=="mcp" and payload(11)["job"]["done"]==2
        assert all(replies[i]["result"]["isError"] for i in [12,13,14,15,16])
        assert payload(17)["ok"] and not api(f"/api/sessions/{sibling}/jobs",peers)["jobs"]
        api("poll", worker, dict(poll, busy=True, report=dict(first_report, id=sibling)))
        for endpoint, data in [("fleet", None), ("peer", requests[3]["params"])]:
            try:
                api(endpoint, key, data)
                raise AssertionError("peer credential escaped task scope")
            except urllib.error.HTTPError as exc:
                assert exc.code == 401
        graph = "/api/work-graph/"
        event = dict(source_kind="session", source_ref=sibling, event_type="handoff",
                     principal=dict(kind="agent",id=sibling,on_behalf_of="1"),
                     related_session_id=sibling, idempotency_key="test", tags=["review"])
        events = graph+"events"
        first = api(events,peers,event)
        assert first["inserted"] and first["event"]["namespace"] == "peers"
        assert api(events,peers,event) == dict(inserted=False,event=first["event"])
        ref = first["event"]["id"]
        assert api(events+"/"+ref,peers)["event"] == first["event"]
        receipt = api(events,peers,dict(event,event_type="handoff_receipt",
                        related_event_id=ref,idempotency_key="receipt"))["event"]
        assert api(events+"?limit=1&related_session_id="+sibling,peers)["events"] == [receipt]
        edge = dict(from_event_id=ref,to_event_id=receipt["id"],relation_type="receipt")
        link = api(graph+"event-links",peers,edge)["link"]
        for eid in (ref,receipt["id"]):
            assert api(events+"/"+eid+"/links",peers)["links"] == [link]
        for path, credential, body, status in [
            (events,worker,event,401),
            (events,peers,dict(event,principal=dict(kind="human",id="2")),403),
            (events,peers,dict(event,provenance="AGENT_NOTIFY_SUMMARY"),400),
            (events,peers,dict(event,payload_json="项"*11000),400),
            (events,peers,dict(event,payload_json="x"*65536),413),
            (events+"/"+ref,team,None,404),
            (graph+"event-links",team,edge,404),
        ]:
            try:
                api(path,credential,body)
                raise AssertionError("invalid graph operation")
            except urllib.error.HTTPError as exc:
                assert exc.code == status
        loops = graph+"open-loops"
        def finish_note(thread, status):
            claim = api("poll", worker, poll)
            note = dict(version=1,status=status,summary="状态",action="None.",project="fleet")
            report = dict(first_report,id=claim["id"],output="message\nAGENT_NOTIFY_SUMMARY "+json.dumps(note))
            api("poll",worker,dict(poll,report=report))
            assert api(events+"?related_session_id="+thread,peers)["events"][0]["provenance"]=="AGENT_NOTIFY_SUMMARY"

        finish_note(outsider,"stalled")
        def chat_note():
            msg=api("fleet?thread="+outsider,peers)["messages"][0]
            assert msg["chatOutput"]=="message" and "AGENT_NOTIFY_SUMMARY" in msg["output"]
            return msg.get("chatSummary")
        assert not api(settings,peers)["sessionSummaryInChat"] and chat_note() is None
        assert api(settings,admin,dict(sessionSummaryInChat=True),method="PUT")["sessionSummaryInChat"]
        assert api(settings,peers)["sessionSummaryInChat"] and chat_note()=="状态"
        assert not api(settings,admin,dict(sessionSummaryInChat=False),method="PUT")["sessionSummaryInChat"]
        assert chat_note() is None
        api("sessions",peers,dict(task,id=str(uuid.uuid4()),thread=leader))
        finish_note(leader,"needs_review")
        attention=f"/api/sessions/{leader}"
        dismiss=attention+"/blocked-ack"
        before=api(attention,peers)["session"]
        signal=before["lastNotify"]
        assert signal["status"]=="needs_review" and signal["note"]=="状态"
        assert api("fleet?exact="+leader,peers)["sessions"][0]["blocker"]==signal
        stamp=signal["at"]
        seen=dict(reason="  已核实  ",observedAt=stamp,observedKey=f"notify:{stamp}")
        for who,body,code in [(team,seen,404),(worker,seen,401),(peers,dict(seen,reason=" "),400),
                (peers,dict(seen,reason="a"*501),400),(peers,dict(reason="no identity"),400),
                (peers,dict(seen,observedAt=stamp-1),409),(peers,dict(seen,observedKey="request:other"),409)]:
            try:
                api(dismiss,who,body,"PUT")
                raise AssertionError("invalid dismissal")
            except urllib.error.HTTPError as exc:
                assert exc.code==code
        ack=api(dismiss,peers,seen,"PUT")["blockedAck"]
        assert "blocker" not in api("fleet?exact="+leader,peers)["sessions"][0]
        assert ack==dict(reason="已核实",at=stamp,keys=[seen["observedKey"]])
        for after in (api(attention,peers)["session"],next(s for s in api("/api/sessions",peers)["sessions"] if s["id"]==leader)):
            assert after["lastNotify"]==signal and after["blockedAck"]==ack
            assert after["notifyUpdatedAt"]>before["notifyUpdatedAt"]

        result = api(loops+"?limit=1&project=fleet",peers)
        assert result["counts"] == dict(total=2,waitingOnYou=1,halfFinished=1)
        assert len(result["openLoops"])==1 and result["openLoops"][0]["sessionId"]==leader
        blocked = api(loops+"?bucket=half_finished",peers)["openLoops"][0]
        assert blocked["status"]=="blocked" and blocked["action"] is None
        assert not api(loops+"?min_age_ms=86400000",peers)["openLoops"]
        assert not api(loops,team)["openLoops"]
        api("sessions",peers,dict(task,id=str(uuid.uuid4()),thread=leader))
        finish_note(leader,"done")
        completed=api(attention,peers)["session"]
        assert "blockedAck" not in completed and completed["lastNotify"]["status"]=="done"
        assert completed["notifyUpdatedAt"]>after["notifyUpdatedAt"]
        try:
            api(dismiss,peers,seen,"PUT")
            raise AssertionError("dismissed newer signal")
        except urllib.error.HTTPError as exc:
            assert exc.code==409
        assert api(loops,peers)["counts"] == dict(total=1,waitingOnYou=0,halfFinished=1)
        def denied(credential, name, code, **args):
            try:
                api("peer",credential,dict(name=name,arguments=args))
                raise AssertionError("unexpected peer write")
            except urllib.error.HTTPError as exc:
                assert exc.code==code
        delegate_id=str(uuid.uuid4())
        api("sessions",peers,dict(task,id=delegate_id,thread=sibling,allowPeerWrites=True))
        grant=api("poll",worker,dict(poll,peers=True))["peer_token"]
        def peer_cli(*args,code=0,credential=grant):
            proc=subprocess.run([binary,*args],env={"FUNFLEET_PEER_TOKEN":credential,"FUNFLEET_TOKEN":peers},
                                text=True,capture_output=True,timeout=10)
            assert proc.returncode==code and credential not in proc.stdout+proc.stderr
            if code==0:
                return json.loads(proc.stdout)
        for href in ("https://user:password@example.com","javascript:alert(1)","file:///etc/passwd"):
            denied(grant,"display_links",400,href=href)
        denied(grant,"display_links",400,href="https://example.org",sessionId=outsider)
        peer_cli("display-links",outsider,"https://example.org",code=1)
        def media_status(env,exit_code):
            proc=subprocess.run([binary,"doctor","inline-media"],env=env,capture_output=True,text=True,timeout=10)
            assert proc.returncode==exit_code and grant not in proc.stdout+proc.stderr
            return proc.stdout
        media_status({"FUNFLEET_TOKEN":peers},1)
        media_status({"FUNFLEET_PEER_TOKEN":"invalid"},1)
        assert "8 new links" in media_status({"FUNFLEET_PEER_TOKEN":grant},0)
        for title in ["Original","Docs"]:
            subprocess.run([binary,"display-links","self","https://example.org/docs",title],
                           env={"FUNFLEET_PEER_TOKEN":grant},check=True,timeout=5)
        assert "7 new links" in media_status({"FUNFLEET_PEER_TOKEN":grant},0)
        rows=api("fleet?thread="+sibling,peers)["messages"]
        assert [(m["id"],m["displayLinks"]) for m in rows if m["displayLinks"]]==[
            (delegate_id,[dict(href="https://example.org/docs",title="Docs")])]
        refs=f"/api/sessions/{sibling}/external-refs"
        assert not api(settings,peers)["githubPrAwareness"]
        peer_cli("link-pr","org/repo#8",code=1)
        peer_cli("link-pr","https://github.com.evil/org/repo/pull/8",code=2)
        assert api(settings,admin,dict(githubPrAwareness=True),method="PUT")["githubPrAwareness"]
        denied(grant,"link_pr",400,input="org/repo#8",sessionId=outsider)
        linked=subprocess.check_output([binary,"link-pr","Org/Repo#PR 8"],env={"FUNFLEET_PEER_TOKEN":grant},text=True,timeout=10)
        assert linked.strip()==f"Linked Org/Repo#8 to session {sibling}",linked
        subprocess.check_output([binary,"link-pr","https://github.com/org/repo/pull/8?tracking=private#notes"],env={"FUNFLEET_PEER_TOKEN":grant},text=True,timeout=10)
        ref,=api(refs,peers)["externalRefs"]
        assert ref["source"]=="agent" and ref["url"]=="https://github.com/Org/Repo/pull/8"
        assert api(f"/api/sessions/{sibling}",peers)["session"]["metadata"]["externalRefs"]==[ref]
        assert not api(f"/api/sessions/{leader}/external-refs",peers)["externalRefs"]
        secondary=dict(ref,number=9,url="https://github.com/Org/Repo/pull/9",role="secondary")
        assert len(api(refs+"/upsert",peers,dict(ref=secondary))["externalRefs"])==2
        primary=refs+"/primary"
        try:
            api(primary+"/status",peers,dict(expected=ref["url"]))
            raise AssertionError("non-owner accessed GitHub checks")
        except urllib.error.HTTPError as exc:
            assert exc.code==403
        updated=api(primary,peers,dict(expected=ref["url"],input="org/repo#10"),method="PUT")["externalRefs"]
        assert [r["number"] for r in updated]==[9,10] and updated[1]["source"]=="user"
        for old,value,status in [(ref["url"],None,409),(updated[1]["url"],"https://github.com.evil/org/repo/pull/10",400)]:
            try:
                api(primary,peers,dict(expected=old,input=value),method="PUT")
                raise AssertionError("invalid primary link edit")
            except urllib.error.HTTPError as exc:
                assert exc.code==status
        assert api(primary,peers,dict(expected=updated[1]["url"],input=None),method="PUT")["externalRefs"]==updated[:1]
        assert api(primary,peers,dict(expected=None,input="Org/Repo#8"),method="PUT")["externalRefs"][1]["number"]==8
        assert api(refs+"/remove-primary",peers,method="POST")["externalRefs"][0]["number"]==9
        for who,data,status in [(team,[],404),(peers,[ref,ref],400),(peers,[dict(ref,number=9)],400)]:
            try:
                api(refs,who,dict(externalRefs=data),method="PUT")
                raise AssertionError("invalid PR references accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code==status
        assert not api(refs,peers,dict(externalRefs=[]),method="PUT")["externalRefs"]
        api(settings,admin,dict(githubPrAwareness=False),method="PUT")
        peer_cli("ping-peer",leader[:8],"hello",code=5)
        peer_cli("ping-peer","--wake",leader,"--unknown",code=2)
        peer_cli("ping-peer","--delivery-mode=auto",leader,"msg","--delivery-mode","queue",code=2)
        peer_cli("search-peers","--unexpected",code=2)
        peer_cli("inspect-peer","--limit=1",leader,"--limit","2",code=2)
        api("poll",worker,dict(poll,busy=True,agents=["claude"]))
        peer_cli("ping-peer",leader,"--wake","cannot resume",code=3)
        peer_cli("spawn-peer","--name=offline","--","-literal",code=3)
        refused=subprocess.run([binary,"ping-peer",leader,"--wake","cannot resume"],
            env={"FUNFLEET_TOKEN":peers},capture_output=True,text=True,timeout=10)
        assert refused.returncode==3 and "no message queued" in refused.stderr,refused.stderr
        api("poll",worker,dict(poll,busy=True))
        assert not api("fleet?exact="+leader,peers)["sessions"][0]["active"]
        peer_cli("inspect-peer",f"/sessions/{leader} /sessions/{sibling}",code=2)
        hint=". HAPI hub peer - call inspect_peer with that session id; do not Grep/Glob/Read /sessions/ as a local file."
        copied=f'See session "/sessions/{outsider}" (/sessions/{leader}) for context'
        assert peer_cli("inspect-peer",copied+hint)["id"]==leader
        assert peer_cli("inspect-peer",f"/sessions/{leader.replace('-', '%2D')}. /sessions/{leader}")["id"]==leader
        peer_cli("inspect-peer",copied+f" and /sessions/{sibling}",code=2)
        peer_cli("inspect-peer",f"/sessions/{leader}%2Fbad",code=2)
        peer_cli("inspect-peer",outsider[:8],code=2)
        assert peer_cli("inspect-peer",f'See session "x" (/sessions/{leader[:8]}) for context')["id"]==leader
        peer_cli("inspect-peer",outsider,code=2)
        peer_cli("inspect-peer",leader,"--limit","0",code=2)
        assert peer_cli("inspect-peer",leader,"--limit","100")["session"]["id"]==leader
        denied(grant,"list_peers",400,limit=101)
        denied(grant,"inspect_peer",400,sessionId=leader,limit=-1)
        assert peer_cli("inspect-peer",leader)["id"]==leader
        assert [row["id"] for row in peer_cli("ping-peer","--list","--all")]==[leader]
        assert peer_cli("search-peers","--limit","1","Lead")[0]["id"]==leader
        denied(grant,"ping_peer",403,sessionId=outsider,message="cross group",wake=True)
        denied(grant,"ping_peer",409,sessionId=leader,message="no wake")
        denied(grant,"ping_peer",400,sessionId=leader,message="From: /sessions/"+outsider,wake=True)
        created=api("peer",grant,dict(name="spawn_peer",arguments=dict(name="Review",message="check",replyVia="hub")))
        child_id=created["sessionId"]
        info=api("fleet?exact="+child_id,peers)["sessions"][0]
        assert info["metadata"]["groupLeaderId"]==leader
        assert info["prompt"].startswith("## Parent\n[Parent](/sessions/"+sibling+")")
        peer_cli("spawn-peer","--name=Member","--name","Other","hello",code=2)
        peer_cli("spawn-peer","--name=Member","--dir=docs","hello",code=2)
        peer_cli("spawn-peer","--name=Member","--receipt=unknown","hello",code=2)
        peer_cli("spawn-peer","--name=Member","--message-file=-","hello",code=2)
        cli_member=peer_cli("spawn-peer","hello","--name=Member")["sessionId"]
        assert api("fleet?exact="+cli_member,peers)["sessions"][0]["metadata"]["groupLeaderId"]==leader
        assert peer_cli("ping-peer",leader,"--wake","update")["sessionId"]==leader
        frames=[dict(jsonrpc="2.0",id=1,method="tools/list"),
                dict(jsonrpc="2.0",id=2,**call("ping_peer",sessionId=leader,message="review")),
                dict(jsonrpc="2.0",id=3,**call("spawn_peer",message="over budget"))]
        proc=subprocess.run([binary,"mcp"],env={"FUNFLEET_PEER_TOKEN":grant},text=True,
            input="".join(json.dumps(f)+"\n" for f in frames),capture_output=True,timeout=12,check=True)
        results=[json.loads(line)["result"] for line in proc.stdout.splitlines()]
        assert {"spawn_peer","ping_peer"}<={t["name"] for t in results[0]["tools"]}
        assert not results[1]["isError"] and results[2]["isError"]
        assert json.loads(results[1]["content"][0]["text"])["sessionId"]==leader
        denied(grant,"spawn_peer",403,message="too many")
        api("poll",worker,dict(poll,report=dict(first_report,id=delegate_id)))
        child_key=api("poll",worker,dict(poll,peers=True))["peer_token"]
        denied(child_key,"spawn_peer",403,message="recursive")
        denied(grant,"spawn_peer",401,message="expired")
        receipt_url=f"/api/sessions/{child_id}/receipts"
        register=dict(parentSessionId=sibling,taskLocalId=child_id,kind="turn_end")
        receipt=api(receipt_url,peers,register)["receipt"]
        assert created["receipt"]==receipt and receipt["state"]=="pending"
        for who,body,status in [(team,register,404),(peers,dict(register,taskLocalId=outsider),404),
                                (peers,dict(register,parentSessionId=child_id),400),(worker,register,401),
                                (peers,dict(register,parentSessionId=str(uuid.uuid4())),404),(peers,{},400)]:
            try:
                api(receipt_url,who,body)
                raise AssertionError("invalid session receipt")
            except urllib.error.HTTPError as exc:
                assert exc.code==status
                if who==peers and status==404:
                    assert json.load(exc)["code"]==("parent_not_found" if body["parentSessionId"]!=sibling else "task_not_found")
                if status==400:
                    assert json.load(exc)["error"]=="Invalid body"
        reply_text='review "ready"\n归档'
        api("poll",worker,dict(poll,report=dict(first_report,id=child_id,output=reply_text)))
        deliveries=[]
        for _ in range(4):
            turn=api("poll",worker,poll)
            if turn["id"].startswith("hapi-receipt:"):
                deliveries.append(turn["id"])
                assert json.loads(turn["prompt"].split("\n",1)[1])==reply_text
                assert turn["resume"]==first_report["resume"]
            api("poll",worker,dict(poll,report=dict(first_report,id=turn["id"])))
        assert deliveries==["hapi-receipt:"+receipt["id"]]
        final_receipt=api(receipt_url,peers,register)["receipt"]
        assert final_receipt["state"]=="delivered" and final_receipt["deliveredAt"]>=receipt["createdAt"]
        assert api("poll",worker,poll) is None
        for command in [["ping-peer",leader,"--wake","observe"],["spawn-peer","--name","watch","observe"]]:
            caller_id=str(uuid.uuid4())
            api("sessions",peers,dict(task,id=caller_id,thread=sibling,allowPeerWrites=True))
            credential=api("poll",worker,dict(parallel,peers=True))["peer_token"]
            denied(credential,"collect_reply",403,task=outsider)
            watch=subprocess.Popen([binary,*command,"--receipt","caller"],env={"FUNFLEET_PEER_TOKEN":credential},
                                   stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
            processes.append(watch)
            for attempt in range(50):
                peer_turn=api("poll",worker,parallel)
                if peer_turn: break
                time.sleep(.1)
            assert peer_turn and watch.poll() is None
            api("poll",worker,dict(parallel,report=dict(first_report,id=peer_turn["id"],output="caller test")))
            stdout,stderr=watch.communicate(timeout=10)
            assert watch.returncode==0 and credential not in stdout+stderr,stderr
            completed=json.loads(stdout)
            assert completed["peerState"]=="done" and completed["receipt"]["taskLocalId"]==peer_turn["id"]
            assert api("poll",worker,parallel) is None
            api("poll",worker,dict(parallel,report=dict(first_report,id=caller_id)))
            answer=api("poll",worker,poll)
            assert answer["id"]=="hapi-receipt:"+completed["receipt"]["id"] and "caller test" in answer["prompt"]
            api("poll",worker,dict(poll,report=dict(first_report,id=answer["id"])))
            assert api("poll",worker,poll) is None
        # Two concurrent scoped tasks, no external agent calls.
        target_id, writer_id = str(uuid.uuid4()), str(uuid.uuid4())
        api("sessions", peers, dict(task, id=target_id, thread=leader))
        api("sessions", peers, dict(task, id=writer_id, thread=sibling, allowPeerWrites=True))
        assert api("poll", worker, parallel)["id"] == target_id
        writer = api("poll", worker, dict(parallel, peers=True))["peer_token"]
        busy_job=f"/api/sessions/{leader}/jobs/busy"
        api(busy_job,peers,dict(label="busy",wakeOnTerminal=True),method="PUT")
        api(busy_job,peers,dict(status="completed"),method="PATCH")
        ping = dict(sessionId=leader, message="steer fixture")
        denied(writer, "ping_peer", 422, **ping, deliveryMode="steer")
        denied(writer, "ping_peer", 400, **ping, deliveryMode="invalid")
        running = dict(parallel, progress=dict(id=target_id, output="stream", steerable=True))
        api("poll", worker, running)
        messages_url=f"/api/sessions/{leader}/messages"
        assert api(settings,peers)["followUpDefault"]=="queue"
        assert api(settings,admin,dict(followUpDefault="steer"),"PUT")["followUpDefault"]=="steer"
        def message_event(stream):
            for _ in range(32):
                cursor,event=read_sync(stream)
                assert cursor and event["sessionId"]==leader
                if event["type"]=="message-received" and event["message"]["content"]["role"]=="agent":
                    continue
                if event["type"] not in ("session-updated","messages-invalidated","session-ended"):
                    return event
            raise AssertionError("no message event")
        def watch_messages():
            stream=subscribe("sessionId="+leader,peers)
            assert read_sync(stream)[1]["type"]=="connection-changed"
            return stream
        feed=watch_messages()
        body=dict(localId="steer-a",text="steer by default",deliveryMode="default")
        assert api(messages_url,peers,body)=={"ok":True}
        incoming=api("poll",worker,running)["steer"]
        assert incoming["text"]==body["text"]
        def queued_state():
            return api(messages_url+"/queued-state",peers,dict(localIds=["pending","steer-a","pending","missing"]))
        assert queued_state()==dict(queuedLocalIds=[],indeterminateLocalIds=["steer-a"],dispatchingLocalIds=["steer-a"],invokedLocalMessages=[])
        steer_url=messages_url+"/"+incoming["id"]
        pending=api(steer_url+"/context",peers)["messages"]
        dispatch=next(m for m in pending if m["id"]==incoming["id"])
        assert dispatch["deliveryPending"] and dispatch["createdAt"]==dispatch["receivedAt"]>0
        assert dispatch["content"]["meta"]==dict(sentFrom="webapp",deliveryMode="steer")
        assert api(steer_url,peers,method="DELETE")==dict(status="busy",localId="steer-a")
        assert api(steer_url+"/retry",peers,method="POST")["status"]=="retry-unavailable"
        assert api("poll",worker,dict(running,steer_ack=dict(id=incoming["id"],accepted=True))) is None
        assert api(steer_url+"/retry",peers,method="POST")["message"]["invokedAt"]>0
        assert message_event(feed)==dict(type="message-received",sessionId=leader,message=dispatch)
        assert message_event(feed)==dict(type="messages-consumed",sessionId=leader,localIds=["steer-a"],invokedAt=queued_state()["invokedLocalMessages"][0]["invokedAt"])
        feed.close()
        from concurrent.futures import ThreadPoolExecutor
        api(messages_url,peers,dict(text="redirect"))
        redirect=next(m for m in api(messages_url,peers)["messages"] if m["content"]["content"].get("text")=="redirect")
        assert uuid.UUID(redirect["localId"]).version==4
        assert redirect["content"]["meta"]==dict(sentFrom="webapp",deliveryMode="queue")
        redirect_url=messages_url+"/"+redirect["id"]
        assert api(redirect_url+"/retry",peers,method="POST")["status"]=="already-queued"
        with ThreadPoolExecutor(max_workers=1) as pool:
            result=pool.submit(api,redirect_url+"/steer",peers,None,"POST")
            def receive_redirect():
                incoming=api("poll",worker,running)
                if not incoming:
                    return False
                assert incoming["steer"]==dict(id=redirect["id"],text="redirect")
                api("poll",worker,dict(running,steer_ack=dict(id=redirect["id"],accepted=True)))
                return True
            until(receive_redirect)
            assert result.result()==dict(status="steered",localId=redirect["localId"])
        assert api(redirect_url,peers,method="DELETE")["status"]=="invoked"
        for mode in ("auto", "steer"):
            sent = api("peer", writer, dict(name="ping_peer",arguments=dict(ping,deliveryMode=mode)))
            assert sent["deliveryMode"] == "steer" and sent["state"] == "pending"
            incoming = api("poll", worker, running)["steer"]
            assert incoming == dict(id=sent["id"],text=f"From: /sessions/{sibling}\n\nsteer fixture")
            assert api("poll", worker, dict(running,steer_ack=dict(id=sent["id"],accepted=True))) is None
        peer_cli("ping-peer",leader,"msg","--delivery-mode","unknown",credential=writer,code=2)
        queued = peer_cli("ping-peer",leader,ping["message"],"--receipt","hub","--delivery-mode","queue",credential=writer)
        assert queued["receipt"]["parentSessionId"] == sibling
        assert queued["deliveryMode"] == "queue" and api("poll",worker,running) is None
        feed=watch_messages()
        api(messages_url,peers,dict(localId="lost",text="unconfirmed",deliveryMode="steer"))
        lost=api("poll",worker,running)["steer"]
        lost_url=messages_url+"/"+lost["id"]
        late_tool=dict(id="late",title="After redirect",status="completed")
        for finished in (target_id, writer_id):
            api("poll",worker,dict(parallel,report=dict(first_report,id=finished),tools=[late_tool]))
        assert api("poll", worker, poll)["id"] == queued["id"]
        api("poll", worker, dict(poll,report=dict(first_report,id=queued["id"])))
        followup = api("poll",worker,poll)
        assert followup["id"]=="hapi-receipt:"+queued["receipt"]["id"]
        api("poll",worker,dict(poll,report=dict(first_report,id=followup["id"])))
        assert api("poll", worker, poll) is None
        unresolved=api(lost_url+"/context",peers)["messages"]
        assert next(m for m in unresolved if m["id"]==lost["id"])["deliveryState"]=="indeterminate"
        assert api(messages_url+"/queued-state",peers,dict(localIds=["lost"]))==dict(
            queuedLocalIds=[],indeterminateLocalIds=["lost"],invokedLocalMessages=[])
        assert api(lost_url+"/retry",peers,method="POST")==dict(status="retried",localId="lost")
        assert api(lost_url+"/retry",peers,method="POST")["status"]=="already-queued"
        retried=next(m for m in api(messages_url,peers)["messages"] if m["id"]==lost["id"])
        assert retried["content"]["meta"]["deliveryMode"]=="queue"
        assert retried["receivedAt"]==next(m["receivedAt"] for m in unresolved if m["id"]==lost["id"])
        assert api("poll",worker,poll)["id"]==lost["id"]
        api("poll",worker,dict(poll,report=dict(first_report,id=lost["id"])))
        assert message_event(feed)["message"]["id"]==lost["id"]
        for kind in ("messages-indeterminate","messages-requeued","messages-consumed"):
            event=message_event(feed)
            assert event["type"]==kind and event["localIds"]==["lost"],event
        feed.close()
        assert api(lost_url+"/retry",peers,method="POST")["status"]=="invoked"
        assert api(messages_url+"/missing/retry",peers,method="POST")=={"status":"not-found"}
        assert api(messages_url,peers,body)["ok"]
        assert api("poll",worker,poll) is None
        for who,data,status in [(peers,dict(body,text="conflict"),409),(team,body,404),
                                (peers,dict(body,localId="late",deliveryMode="steer"),409),
                                (peers,dict(text="bad",scheduledAt=int(time.time()*1000)+60000),400),
                                (peers,dict(body,scheduledAt=int(time.time()*1000)+8*86400000,localId="far"),400)]:
            try:
                api(messages_url,who,data)
                raise AssertionError("unexpected message accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code==status
        def check_branch(source,status=200,**options):
            try:
                child=api(f"/api/sessions/{source}/branch",peers,dict(requestId=str(uuid.uuid4()),
                    agent="codex",instruction="continue here",**options))["sessionId"]
            except urllib.error.HTTPError as exc:
                assert exc.code==status
                if status==409:
                    assert json.load(exc)["error"]=="Reference contains attachments"
                return
            assert status==200
            job=api("poll",worker,poll)
            assert job["id"]==child
            api("poll",worker,dict(poll,report=dict(first_report,id=child,resume=str(uuid.uuid4()))))
            return job["prompt"]
        check_branch(leader,400,messageLocalId=lost["id"])
        before_steer=check_branch(leader,messageLocalId="steer-a",boundary="before")
        assert "steer by default" not in before_steer
        assert check_branch(leader,messageLocalId="steer-a")==before_steer
        through_steer=check_branch(leader,messageLocalId="steer-a",boundary="after")
        assert '"steering":["steer by default"]' in through_steer and "redirect" not in through_steer
        def last_reference(prompt):
            return json.loads(prompt.split("\n\nCurrent instruction:")[0].splitlines()[-1])
        assert last_reference(through_steer)["assistant"]==""
        assert "After redirect" not in through_steer and "After redirect" not in before_steer
        through_redirect=check_branch(leader,messageId=redirect["id"],boundary="after")
        assert '"steering":["steer by default","redirect"]' in through_redirect and "unconfirmed" not in through_redirect
        assert last_reference(through_redirect)["assistant"]==first_report["output"]
        assert last_reference(through_redirect)["tools"]==[dict(title="After redirect",status="completed")]
        assert "unconfirmed" in check_branch(leader,messageLocalId="lost",boundary="after")
        trees=dict(poll,parallel=2,worktrees=True)
        assert api("poll",worker,trees) is None
        tree_id=str(uuid.uuid4())
        api("sessions",peers,dict(task,id=tree_id,worktreeName="shared"))
        checkout=api("poll",worker,trees)
        assert checkout["id"]==tree_id and not checkout["reuse_worktree"]
        def finish_tree(task_id):
            return api("poll",worker,dict(trees,report=dict(first_report,id=task_id,resume=str(uuid.uuid4()))))
        assert finish_tree(tree_id) is None
        children=[api(f"/api/sessions/{tree_id}/branch",peers,dict(requestId=str(uuid.uuid4()),
            workspace="current",agent="codex",instruction="share tree"))["sessionId"] for _ in range(2)]
        first=api("poll",worker,trees)
        assert first["id"]==children[0] and first["reuse_worktree"] and first["worktree"]==checkout["worktree"]
        assert api("poll",worker,trees) is None
        assert finish_tree(first["id"]) is None
        assert api("poll",worker,trees)["id"]==children[1]
        assert finish_tree(children[1]) is None
        with_files=str(uuid.uuid4())
        transfer_file=dict(name="handoff.txt",mime="text/plain",data="aGFuZG9mZg==")
        api("sessions",peers,dict(task,id=with_files,files=[transfer_file]))
        assert api("poll",worker,trees)["id"]==with_files
        assert finish_tree(with_files) is None
        def set_plan(thread,mode):
            route=f"/api/sessions/{thread}/collaboration-mode"
            assert api(route,peers,dict(mode=mode))==dict(ok=True)
        assert api("poll",worker,capable) is None
        set_plan(sibling,"plan")
        api(f"/api/sessions/{sibling}/model",peers,dict(model="gpt-5.4"))
        api(f"/api/sessions/{sibling}/model-reasoning-effort",peers,dict(modelReasoningEffort="high"))
        def register_reply(local):
            return api(f"/api/sessions/{leader}/receipts",peers,
                dict(parentSessionId=sibling,taskLocalId=local,kind="turn_end"))["receipt"]
        receipt_keys=(target_id,"lost","steer-a",redirect["localId"])
        answered=[register_reply(local) for local in receipt_keys]
        assert len({r["id"] for r in answered})==4
        assert answered[1]["taskLocalId"]=="lost" and register_reply("lost")==answered[1]
        hub.terminate()
        hub.wait(timeout=5)
        # Restart without the source machine. Only the explicitly selected target can claim the handoff.
        transfer_runner=uuid.uuid4().hex
        tenants=json.loads(hub_env["FUNFLEET_NAMESPACES"])
        tenants["peers"]["runners"]["target"]=transfer_runner
        supervisor_key=uuid.uuid4().hex
        tenants["peers"]["runners"]["supervised"]=supervisor_key
        tenants["team"]["token"]=uuid.uuid4().hex
        hub_env.pop("FUNFLEET_TELEGRAM_APPROVALS")
        hub_env.pop("FUNFLEET_TELEGRAM_NOTIFICATIONS")
        hub_env["FUNFLEET_NAMESPACES"]=json.dumps(tenants)
        hub=start_hub()
        check_archive()
        assert api(hook,"unused",dict(update_id=1,message=telegram_message),headers=hook_headers)=={}
        assert "绑定" in telegram_pending(6)
        try:
            api("/api/auth",data=dict(initData=launch))
            raise AssertionError("Telegram binding survived token rotation")
        except urllib.error.HTTPError as exc:
            assert exc.code==401 and json.load(exc)["error"]=="not_bound"
        assert api("/api/bind",data=dict(initData=launch,accessToken=tenants["team"]["token"]))["token"]
        assert "待审批" in telegram_pending(7)
        assert review(124)=={} and callback(125,"ap:disabled")=={} and notices(135)=={}
        assert api("poll",transfer_runner,poll) is None
        handoff=f"/api/sessions/{tree_id}/branch"
        transfer=dict(requestId=str(uuid.uuid4()),workspace="current",agent="codex",instruction="continue elsewhere")
        try:
            api(handoff,peers,transfer)
            raise AssertionError("source checkout accepted while offline")
        except urllib.error.HTTPError as exc:
            assert exc.code==409 and json.load(exc)["error"]=="Source machine offline"
        transfer.update(targetMachine="target",targetWorkspace="default")
        new_thread=api(handoff,peers,transfer)["sessionId"]
        moved=api("poll",transfer_runner,poll)
        assert moved["id"]==new_thread and moved["resume"] is None and moved["worktree"] is None
        assert "continue elsewhere" in moved["prompt"] and task["prompt"] in moved["prompt"]
        api("poll",transfer_runner,dict(poll,report=dict(first_report,id=new_thread,resume=str(uuid.uuid4()))))
        assert api(handoff,peers,transfer)["sessionId"]==new_thread
        assert api("poll",transfer_runner,poll) is None
        api("sessions/"+new_thread,peers,dict(archived=True))
        api("sessions/"+new_thread,peers,method="DELETE")
        with_files_route=f"/api/sessions/{with_files}/branch"
        send=dict(transfer,requestId=str(uuid.uuid4()),messageId=with_files,boundary="after")
        for opts,status in [(send,409),(dict(send,sendAttachments=True,messageId=None),400),
                            (dict(send,sendAttachments=True,omitAttachments=True),400),
                            (dict(send,omitAttachments=True,messageId=None),400)]:
            try:
                api(with_files_route,peers,opts)
                raise AssertionError("sent files without consent or boundary")
            except urllib.error.HTTPError as exc:
                assert exc.code==status
        omit=dict(send,omitAttachments=True,requestId=str(uuid.uuid4()))
        skipped=api(with_files_route,peers,omit)["sessionId"]
        forwarded=api("poll",transfer_runner,poll)
        assert forwarded["id"]==skipped and forwarded["files"]==[]
        assert "attachmentsOmitted" in forwarded["prompt"] and task["prompt"] in forwarded["prompt"]
        assert all(t not in forwarded["prompt"] for t in (transfer_file["name"],transfer_file["data"],"handoff"))
        assert api("poll",transfer_runner,dict(poll,report=dict(first_report,id=skipped,resume=str(uuid.uuid4())))) is None
        send["sendAttachments"]=True
        sent=api(with_files_route,peers,send)["sessionId"]
        assert api(with_files_route,peers,send)["sessionId"]==sent
        forwarded=api("poll",transfer_runner,poll)
        assert forwarded["id"]==sent and forwarded["files"]==[transfer_file]
        assert transfer_file["name"] in forwarded["prompt"] and transfer_file["data"] not in forwarded["prompt"]
        assert api("poll",transfer_runner,dict(poll,report=dict(first_report,id=sent,resume=str(uuid.uuid4())))) is None
        for temp_id in (sent,skipped,with_files):
            api("sessions/"+temp_id,peers,dict(archived=True))
            api("sessions/"+temp_id,peers,method="DELETE")
        del tenants["peers"]["runners"]["target"]
        tenants["team"]["token"]=team
        hub_env["FUNFLEET_NAMESPACES"]=json.dumps(tenants)
        assert api("/api/sessions/legacy")["session"]["metadata"]["summary"]==legacy_summary
        assert api(rename,peers)["session"]["metadata"]["summary"]==saved_summary
        assert [register_reply(local) for local in receipt_keys]==answered
        assert api("poll",worker,poll) is None
        merged=api("poll",worker,capable)
        assert merged["plan"] and merged["model"]=="gpt-5.4" and merged["effort"]=="high"
        assert merged["id"]=="hapi-receipt:"+answered[0]["id"]
        assert merged["prompt"].count("Peer reply from /sessions/"+leader)==2
        assert all(register_reply(local)["state"]=="delivered" for local in receipt_keys)
        entry=next(m for m in api(f"/api/sessions/{sibling}/messages",peers)["messages"] if m["id"]==merged["id"])
        assert entry["localId"]==merged["id"] and entry["content"]["meta"]["sentFrom"]=="hapi-system"
        receipt_turn=api("fleet?thread="+sibling,peers)["messages"][0]
        assert receipt_turn["localId"]==merged["id"] and receipt_turn["sentFrom"]=="hapi-system"
        def answer_system_turn(thread,turn):
            ask=dict(key=str(uuid.uuid4()),question=True,details='{"question":"Next step?"}')
            update=dict(poll,progress=dict(id=turn["id"],output="",ask=ask))
            assert api("poll",worker,update)["allow"] is None
            terminal_decide(thread,worker,ask,"/answer {key} Continue with review",peers)
            assert api("poll",worker,update)==dict(key=ask["key"],allow=True,answer="Continue with review")
        answer_system_turn(sibling,merged)
        api("poll",worker,dict(capable,report=dict(first_report,id=merged["id"])))
        set_plan(sibling,"default")
        api(f"/api/sessions/{sibling}/model",peers,dict(model=None))
        api(f"/api/sessions/{sibling}/model-reasoning-effort",peers,dict(modelReasoningEffort=None))
        hub.terminate()
        hub.wait(timeout=5)
        hub=start_hub()
        assert register_reply("lost")["state"]=="delivered"
        assert api("poll",worker,poll) is None
        upload_url=f"/api/sessions/{leader}/upload"
        payload=dict(filename="note.txt",mimeType="text/plain",content=base64.b64encode(b"hello").decode())
        oversized=dict(payload,content=base64.b64encode(b"A"*2097152).decode())
        stored=api(upload_url,peers,oversized,timeout=15)
        assert api(upload_url+"/delete",peers,dict(path=stored["path"]))["success"]
        temporary=api(upload_url,peers,payload)
        assert temporary["success"]
        for _ in range(2):
            assert api(upload_url+"/delete",peers,dict(path=temporary["path"]))["success"]
        uploaded=api(upload_url,peers,payload)
        file_meta=dict(id="note",path=uploaded["path"],filename="note.txt",mimeType="text/plain",size=5)
        chunks=upload_url+"s"
        start=dict(filename="chunk.txt",mimeType="text/plain",size=5)
        def upload_error(code,status,fn,*args):
            try:
                fn(*args)
                raise AssertionError(f"expected {code}")
            except urllib.error.HTTPError as exc:
                assert exc.code==status and json.load(exc)["code"]==code
        def chunk(url,index,data):
            req=urllib.request.Request("http://127.0.0.1:7310"+url+f"/chunk?index={index}",data=data,
                headers={"Authorization":"Bearer "+peers,"Content-Type":"application/octet-stream"})
            with urllib.request.urlopen(req, timeout=3) as response:
                return json.load(response)
        upload_error("upload_too_large",413,api,chunks,peers,dict(start,size=5242881))
        started=api(chunks,peers,start)
        assert started["maxUploadBytes"]==5242880 and started["chunkSize"]==4194304
        stream_url=chunks+"/"+started["uploadId"]
        upload_error("upload_invalid_chunk",400,chunk,stream_url,1,b"x")
        upload_error("upload_chunk_too_large",413,chunk,stream_url,0,b"x"*8388609)
        upload_error("upload_not_found",404,chunk,stream_url.replace(leader,sibling),0,b"x")
        assert chunk(stream_url,0,b"he")["receivedBytes"]==2
        upload_error("upload_invalid_chunk",400,chunk,stream_url,0,b"he")
        upload_error("upload_incomplete",409,api,stream_url+"/finalize",peers,{})
        assert chunk(stream_url,1,b"llo")["receivedBytes"]==5
        finished=api(stream_url+"/finalize",peers,{})
        upload_error("upload_not_found",404,api,stream_url+"/finalize",peers,{})
        for aborting in (True,False):
            temporary_url=chunks+"/"+api(chunks,peers,start)["uploadId"]
            if aborting:
                for _ in range(2):
                    assert api(temporary_url+"/abort",peers,{})["success"]
            else:
                upload_error("upload_size_mismatch",409,chunk,temporary_url,0,b"longer")
            upload_error("upload_not_found",404,chunk,temporary_url,0,b"x")
        chunk_meta=dict(start,id="second",path=finished["path"])
        message=dict(localId="file-1",attachments=[file_meta,chunk_meta],deliveryMode="default")
        for endpoint,who,data,expected in [
            (upload_url,team,payload,404),
            (upload_url,peers,dict(payload,filename="../note"),400),
            (upload_url,peers,dict(payload,mimeType="image/png"),400),
            (upload_url,peers,dict(payload,content=base64.b64encode(b"a"*5242881).decode()),413),
            (f"/api/sessions/{sibling}/messages",peers,message,400),
            (messages_url,peers,dict(message,attachments=[dict(file_meta,path=temporary["path"])]),400),
            (messages_url,peers,dict(message,attachments=[dict(file_meta,size=4)]),400),
            (messages_url,peers,dict(message,attachments=[file_meta,dict(file_meta,id="copy")]),400),
            (messages_url,peers,dict(message,deliveryMode="steer"),400),
            (messages_url,peers,dict(message,scheduledAt=int(time.time()*1000)+60000),400),
        ]:
            try:
                api(endpoint,who,data)
                raise AssertionError(("invalid attachment accepted",endpoint,expected))
            except urllib.error.HTTPError as exc:
                assert exc.code==expected,(endpoint,exc.code)
        for _ in range(2):
            assert api(messages_url,peers,message)=={"ok":True}
        sent_file=next(m for m in api(messages_url,peers)["messages"] if m["localId"]=="file-1")
        assert sent_file["content"]["content"]==dict(type="text",text="",attachments=[file_meta,chunk_meta])
        assert sent_file["content"]["meta"]["deliveryMode"]=="queue"
        try:
            api(messages_url,peers,dict(message,localId="file-2"))
            raise AssertionError("consumed upload reused")
        except urllib.error.HTTPError as exc:
            assert exc.code==400
        with_file=api("poll",worker,poll)
        assert with_file["id"]==sent_file["id"] and with_file["files"]==[
            dict(name="note.txt",mime="text/plain",data=payload["content"]),
            dict(name="chunk.txt",mime="text/plain",data=payload["content"])]
        api("poll",worker,dict(poll,report=dict(first_report,id=with_file["id"])))
        assert api("poll",worker,poll) is None
        assert api("fleet",peers)["maxInlineBytes"]==5242880
        assert api("fleet",peers)["maxUploadBytes"]==5242880
        empty=dict(start,size=0)
        handle=chunks+"/"+api(chunks,peers,empty)["uploadId"]
        zero=api(handle+"/finalize",peers,{})["path"]
        direct_empty=api(upload_url,peers,dict(payload,content=""))["path"]
        items=[dict(empty,id="zero",path=zero),dict(empty,id="direct",path=direct_empty,filename=payload["filename"])]
        assert api(messages_url,peers,dict(localId="empty-text",attachments=items))["ok"]
        blank=api("poll",worker,poll)
        assert [f["data"] for f in blank["files"]]==["",""]
        api("poll",worker,dict(poll,report=dict(first_report,id=blank["id"])))
        assert api("fleet",peers)["draftUploads"]
        draft_id=str(uuid.uuid4())
        draft_url=f"/api/sessions/draft-{draft_id}/uploads"
        stream_url=draft_url+"/"+api(draft_url,peers,start)["uploadId"]
        chunk(stream_url,0,b"hello")
        path=api(stream_url+"/finalize",peers,{})["path"]
        draft=dict(task,id=draft_id,uploads=[dict(start,id="initial",path=path)])
        for invalid in [dict(draft,id=str(uuid.uuid4())),dict(draft,thread=leader),dict(draft,thread="draft-"+draft_id)]:
            try:
                api("sessions",peers,invalid)
                raise AssertionError("draft upload escaped its scope")
            except urllib.error.HTTPError as exc:
                assert exc.code==400,exc.code
        assert api("sessions",peers,draft)["id"]==draft_id
        delivery=api("poll",worker,poll)
        assert delivery["id"]==draft_id and base64.b64decode(delivery["files"][0]["data"])==b"hello"
        api("poll",worker,dict(poll,report=dict(first_report,id=draft_id)))
        staged=dict(task,id=str(uuid.uuid4()),thread=leader,model="fixture")
        for attempt in range(2):
            stream_url=chunks+"/"+api(chunks,peers,start)["uploadId"]
            chunk(stream_url,0,b"hello")
            path=api(stream_url+"/finalize",peers,{})["path"]
            staged["uploads"]=[dict(start,id="photo",path=path)]
            for invalid in [dict(staged,thread=sibling),dict(staged,files=[file]),dict(staged,agent="claude")]:
                try:
                    api("sessions",peers,invalid)
                    raise AssertionError("invalid staged attachment accepted")
                except urllib.error.HTTPError as exc:
                    assert exc.code in (400,409),exc.code
            assert api("sessions",peers,staged)["id"]==staged["id"]
        delivery=api("poll",worker,poll)
        assert delivery["id"]==staged["id"] and delivery["model"]=="fixture"
        assert base64.b64decode(delivery["files"][0]["data"])==b"hello"
        api("poll",worker,dict(poll,report=dict(first_report,id=delivery["id"])))
        assert api("poll",worker,poll) is None
        large=dict(start,size=5242880)
        handle=chunks+"/"+api(chunks,peers,large)["uploadId"]
        parts=[b"a"*4194304,b"b"*1048576]
        assert chunk(handle,0,parts[0])["receivedBytes"]==4194304
        assert chunk(handle,1,parts[1])["receivedBytes"]==large["size"]
        uploaded_large=api(handle+"/finalize",peers,{})["path"]
        assert api(messages_url,peers,dict(localId="large",attachments=[dict(large,id="large",path=uploaded_large)]))["ok"]
        job=api("poll",worker,poll)
        assert base64.b64decode(job["files"][0]["data"])==b"".join(parts)
        api("poll",worker,dict(poll,report=dict(first_report,id=job["id"])))
        direct=dict(task,id=str(uuid.uuid4()),thread=leader,files=job["files"])
        api("sessions",peers,direct)
        job=api("poll",worker,poll)
        assert job["id"]==direct["id"] and job["files"]==direct["files"]
        api("poll",worker,dict(poll,report=dict(first_report,id=job["id"])))
        scheduled_ms=int(time.time()*1000)+60000
        feed=watch_messages()
        queued_body=dict(localId="pending",text="later",scheduledAt=scheduled_ms,deliveryMode="default")
        for _ in range(2):
            assert api(messages_url,peers,queued_body)["ok"]
        matching=[m for m in api("fleet?thread="+leader,peers)["messages"] if m.get("localId")=="pending"]
        assert len(matching)==1 and matching[0]["scheduled"]==(scheduled_ms+999)//1000
        latest=api(messages_url+"?limit=3",peers)
        page=latest["page"]
        assert page["direction"]=="latest" and page["hasMore"] and not page["reset"]
        assert any(row["localId"]=="pending" for row in latest["messages"])
        cursor=f'{page["nextBeforeSeq"]}&beforeAt={page["nextBeforeAt"]}'
        older=api(messages_url+"?limit=3&beforeSeq="+cursor,peers)
        assert older["page"]["direction"]=="before"
        position=lambda m:(m["invokedAt"] or m["createdAt"],m["seq"])
        assert position(older["messages"][-1])<(page["nextBeforeAt"],page["nextBeforeSeq"])
        assert older["messages"]==sorted(older["messages"],key=position)
        assert all(m["content"]["role"] in ("agent","user") for m in latest["messages"])
        catch_up=f'?limit=2&afterSeq={page["nextBeforeSeq"]}&afterAt={page["nextBeforeAt"]}&epoch={page["epoch"]}'
        bounded=api(messages_url+catch_up+f'&untilSeq={page["snapshotHeadSeq"]}&untilAt={page["snapshotHeadAt"]}',peers)
        assert bounded["page"]["direction"]=="after" and len(bounded["messages"])==2 and not bounded["page"]["hasMore"]
        for query in ("limit=201","beforeSeq=1","untilSeq=1&untilAt=1","epoch=2","afterAt=1&afterSeq=1&beforeAt=2&beforeSeq=2",
                      "afterAt=0&afterSeq=0","beforeAt=-1&beforeSeq=1","afterAt=1&afterSeq=1&untilAt=1&untilSeq=-1"):
            try:
                api(messages_url+"?"+query,peers)
                raise AssertionError("invalid cursor accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code==400
        status=queued_state()
        assert status["queuedLocalIds"]==["pending"] and not status["indeterminateLocalIds"]
        assert len(status["invokedLocalMessages"])==1
        invoked=status["invokedLocalMessages"][0]
        assert invoked["localId"]=="steer-a" and invoked["invokedAt"]>0
        for _ in range(2):
            assert api(messages_url+"/"+matching[0]["id"],peers,method="DELETE")==dict(status="cancelled",localId="pending")
        assert message_event(feed)==dict(type="message-received",sessionId=leader,message=next(row for row in latest["messages"] if row["localId"]=="pending"))
        assert message_event(feed)==dict(type="message-cancelled",sessionId=leader,messageId=matching[0]["id"],localId="pending")
        feed.close()
        assert not queued_state()["queuedLocalIds"]
        reset=api(messages_url+catch_up,peers)
        assert reset["page"]["reset"] and reset["page"]["direction"]=="latest"
        assert reset["page"]["nextAfterAt"] is None and reset["page"]["totalCount"]==page["totalCount"]-1
        assert all(m["localId"]!="pending" for m in reset["messages"])
        consumed=api(messages_url+"/"+target_id,peers,method="DELETE")
        assert consumed["status"]=="invoked" and consumed["message"]["id"]==target_id
        for endpoint,who,data,method,status_code in [
                (messages_url+"/"+matching[0]["id"],team,None,"DELETE",404),
                (messages_url+"/queued-state",team,dict(localIds=["pending"]),"POST",404),
                (messages_url+"/queued-state",peers,dict(localIds=["id"]*1001),"POST",400)]:
            try:
                api(endpoint,who,data,method)
                raise AssertionError("invalid queue request accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code==status_code
        assert api(settings,admin,dict(followUpDefault="queue"),"PUT")["followUpDefault"]=="queue"
        # Finish the workload while the Hub is down, then restart again before Runner pickup.
        assert api("poll",worker,capable) is None
        set_plan(leader,"plan")
        api(f"/api/sessions/{leader}/model",peers,dict(model="gpt-5.4"))
        gate=Path(directory)/"offline-release"
        offline=subprocess.Popen([binary,"job","run",leader,"offline","--label","offline",
            "--progress","unknown","--wake-on-terminal","--wake-prompt","verify stage","--detail","stage 2",
            "--","/bin/sh","-c","while [ ! -f offline-release ]; do sleep 0.1; done; touch offline-finished; exit 7"],
            env={"FUNFLEET_TOKEN":peers},cwd=directory)
        processes.append(offline)
        try:
            until(lambda:any(j["key"]=="offline" for j in api(f"/api/sessions/{leader}/jobs",peers)["jobs"]))
            hub.terminate()
            hub.wait(timeout=5)
        finally:
            gate.touch()
        until(lambda:(Path(directory)/"offline-finished").exists())
        time.sleep(0.5)
        assert offline.poll() is None
        hub=start_hub()
        assert offline.wait(timeout=15)!=0
        failed=next(j for j in api(f"/api/sessions/{leader}/jobs",peers)["jobs"] if j["key"]=="offline")
        assert failed["status"]=="failed"
        hub.terminate()
        hub.wait(timeout=5)
        hub=start_hub()
        assert api("poll",worker,poll) is None
        wake=api("poll",worker,capable)
        assert wake["plan"] and wake["model"]=="gpt-5.4"
        assert wake["resume"]==first_report["resume"] and wake["id"].startswith("job-wake:")
        assert wake["prompt"]=='Background job "offline" failed.\nJob detail (data): "stage 2"\nverify stage'
        assert api("fleet?thread="+leader,peers)["messages"][0]["sentFrom"]=="hapi-system"
        answer_system_turn(leader,wake)
        nested=[dict(id="root",title="Agent",status="in_progress"),
                dict(id="child",title="Task",status="in_progress",parentId="root"),
                dict(id="read",title="Read",status="completed",parentId="child")]
        heartbeat=dict(poll,tools=nested,progress=dict(id=wake["id"],output="reading"))
        api("poll",worker,heartbeat)
        hub.terminate()
        hub.wait(timeout=5)
        hub=start_hub()
        def restored_tools():
            message=api("fleet?thread="+leader,peers)["messages"][0]
            assert message["id"]==wake["id"]
            return message["tools"]
        assert restored_tools()==nested
        stale_key=str(uuid.uuid4())
        details=dict(id='["request_user_input_async","fixture",0]',question="Continue?",isBlocking=False)
        question=dict(key=stale_key,question=True,details=json.dumps(details))
        answered=dict(details,id='["request_user_input_async","fixture",1]',question="Native?")
        other_question=dict(question,key=str(uuid.uuid4()),details=json.dumps(answered))
        report=dict(first_report,id=wake["id"],questions=[question,other_question])
        finished=[dict(t,status="completed") for t in nested]
        api("poll",worker,dict(capable,report=report,tools=finished))
        set_plan(leader,"default")
        api(f"/api/sessions/{leader}/model",peers,dict(model=None))
        hub.terminate()
        hub.wait(timeout=5)
        hub=start_hub()
        assert restored_tools()==finished
        assert api("poll",worker,heartbeat)==dict(stop=wake["id"])
        assert restored_tools()==finished
        late=next(q for q in api("fleet",peers)["approvals"] if "Continue?" in q["details"])
        assert late["afterTurn"]==1 and late["key"]!=stale_key
        decision=f'sessions/{wake["id"]}/decision'
        reply=dict(key=late["key"],allow=True,answer="Go")
        for who,key in [(peers,stale_key),(team,late["key"])]:
            try:
                api(decision,who,dict(reply,key=key))
                raise AssertionError("stale or cross-namespace late answer")
            except urllib.error.HTTPError as exc:
                assert exc.code==409
        api(decision,peers,reply)
        try:
            api(decision,peers,reply)
            raise AssertionError("duplicate late answer")
        except urllib.error.HTTPError as exc:
            assert exc.code==409
        native_pending=next(q for q in api("fleet",peers)["approvals"] if "Native?" in q["details"])
        next_turn=api("poll",worker,poll)
        assert next_turn["resume"]==first_report["resume"]
        assert json.loads(next_turn["prompt"].splitlines()[1])==[dict(questionItemId=details["id"],question="Continue?",answer="Go")]
        assert not any("Native?" in q["details"] for q in api("fleet",peers)["approvals"])
        try:
            api(decision,peers,dict(key=native_pending["key"],allow=True,answer="during resume"))
            raise AssertionError("submitted a stale question while resuming")
        except urllib.error.HTTPError as exc:
            assert exc.code==409
        api("poll",worker,dict(poll,report=dict(first_report,id=next_turn["id"],resolved_questions=[answered["id"]])))
        assert not api("fleet",peers)["approvals"]
        assert api("poll",worker,poll) is None
        if os.environ.get("GITHUB_EVENT_NAME")=="workflow_dispatch" or os.environ.get("FUNFLEET_CANDIDATE"):
            hub.terminate()
            hub.wait(timeout=5)
            hub_env["FUNFLEET_MAX_UPLOAD_BYTES"]=str(100*1024*1024)
            hub=start_hub()
            assert api("poll",worker,poll) is None
            maximum=50*1024*1024
            assert api("fleet",peers)["maxInlineBytes"]==8388608
            upload_error("upload_too_large",413,api,chunks,peers,dict(start,size=maximum+1))
            large=dict(start,size=maximum)
            handle=chunks+"/"+api(chunks,peers,large)["uploadId"]
            upload_error("upload_conflict",409,api,chunks,peers,start)
            for index in range(7):
                size=min(8388608,maximum-index*8388608)
                sent=chunk(handle,index,bytes([65+index])*size)
                assert sent["receivedBytes"]==index*8388608+size
            path=api(handle+"/finalize",peers,{},timeout=45)["path"]
            assert api(messages_url,peers,dict(localId="limit",attachments=[dict(large,id="max",path=path)]),timeout=45)["ok"]
            job=api("poll",worker,poll,timeout=45)
            received=base64.b64decode(job["files"][0]["data"],validate=True)
            assert len(received)==maximum
            for index in range(7):
                block=received[index*8388608:(index+1)*8388608]
                assert block==bytes([65+index])*len(block)
            api("poll",worker,dict(poll,report=dict(first_report,id=job["id"])))
            print("50 MiB chunked transfer verified",flush=True)
        desktop="runner/import-desktop"
        mirror=dict(native=str(uuid.uuid4()),agent="codex",turns=[dict(prompt="from desktop",output="first")])
        view=api(desktop,worker,mirror)["sessionId"]
        view_url="fleet?thread="+view+"&exact="+view
        page=api(view_url,peers)
        assert page["desktopView"] and page["sessions"][0]["metadata"]["desktopView"]
        assert page["sessions"][0]["unread"]==0 and not page["sessions"][0]["resumable"]
        assert api(desktop,worker,mirror)["status"]=="unchanged"
        mirror["turns"].append(dict(prompt="another",output="second"))
        assert api(desktop,worker,mirror)==dict(sessionId=view,status="updated",added=1)
        page=api(view_url,peers)
        assert page["sessions"][0]["unread"]==1 and page["messages"][0]["output"]=="second"
        for endpoint,who,data,status in [(desktop,peers,mirror,401),(desktop,worker,dict(mirror,agent="pi"),400),
                (desktop,worker,dict(mirror,turns=mirror["turns"][:1]),409),
                ("sessions",peers,dict(task,id=str(uuid.uuid4()),thread=view),409),
                (f"/api/sessions/{view}/messages",peers,dict(text="cannot resume"),409)]:
            try:
                api(endpoint,who,data)
                raise AssertionError("invalid desktop mirror operation")
            except urllib.error.HTTPError as exc:
                assert exc.code==status,(endpoint,exc.code)
        assert api("poll",worker,poll) is None
        assert translated_inputs==[]
        assert api(settings,admin,dict(translateInputByDefault=True),method="PUT")["translateInputByDefault"]
        new=dict(task,id=str(uuid.uuid4()),prompt="测试翻译")
        api("sessions",peers,new)
        api("sessions",peers,new)
        job=api("poll",worker,poll)
        assert job["id"]==new["id"] and job["prompt"]=="translated"
        original=api("fleet?thread="+new["id"],peers)["messages"][0]
        assert original["translatedPrompt"]=="translated" and original["prompt"]==new["prompt"]
        url="/api/sessions/"+new["id"]
        answer=dict(first_report,id=job["id"],resume=str(uuid.uuid4()))
        for i,(enabled,text,expected) in enumerate([(False,"保留","保留"),(True,"继续","translated"),(True,"服务失败","服务失败"),(True,"命令注入","命令注入"),(True,"/检查","/检查")]):
            api("poll",worker,dict(poll,report=answer))
            api(url,peers,dict(translateInput=enabled),method="PATCH")
            body=dict(localId="translation-"+str(i),text=text)
            for _ in range(2):
                assert api(url+"/messages",peers,body)["ok"]
            job=api("poll",worker,poll)
            assert job["prompt"]==expected,job
            answer=dict(answer,id=job["id"])
        assert api("poll",worker,dict(poll,report=answer)) is None
        edited=dict(task,id=str(uuid.uuid4()),thread=new["id"],prompt="待修改")
        api("sessions",peers,edited)
        api("sessions/"+edited["id"]+"/queue",peers,dict(prompt="updated"))
        queued=api("poll",worker,poll)
        assert queued["id"]==edited["id"] and queued["prompt"]=="updated"
        assert api("poll",worker,dict(poll,report=dict(answer,id=edited["id"]))) is None
        assert translated_inputs==["测试翻译","继续","服务失败","命令注入","待修改"],translated_inputs
        api(settings,admin,dict(translateInputByDefault=False),method="PUT")
        translator.shutdown()
        translator.server_close()
        transcript=Path(directory)/"history.jsonl"
        def import_history(rows,agent="codex",ok=True,root=directory,secret=worker,alias=None,images=False,tools=False):
            data="".join(json.dumps(row)+"\n" for row in rows)
            transcript.write_text(data)
            args=[root] if alias is None else ["--workspace",alias]
            flags=["--include-images"] if images else []
            if tools:
                flags.append("--include-tools")
            proc=subprocess.run([binary,"import",agent,*args,transcript,*flags],capture_output=True,
                env={"FUNFLEET_RUNNER_TOKEN":secret,"FUNFLEET_WORKSPACES":json.dumps({"docs":str(Path(directory)/"docs")})},text=True,timeout=10)
            assert transcript.read_text()==data and (proc.returncode==0)==ok
            if ok:
                return json.loads(proc.stdout)
        identities=[dict(type="session_meta",payload=dict(id=str(uuid.uuid4()),cwd=directory))]
        def pair(prompt,reply):
            return [dict(type="response_item",payload=dict(type="message",role=role,
                content=[dict(type=kind,text=text)])) for role,kind,text in
                [("user","input_text",prompt),("assistant","output_text",reply)]]
        docs=Path(directory)/"docs"
        docs_history=[dict(type="session_meta",payload=dict(id=str(uuid.uuid4()),cwd=str(docs)))]+pair("project","specific")
        import_history(docs_history,alias="unknown",ok=False)
        import_history(docs_history,alias="docs",ok=False)
        api("poll",worker,dict(parallel,busy=True))
        imported_docs=import_history(docs_history,alias="docs")
        assert imported_docs["status"]=="created"
        assert import_history(docs_history,alias="docs")["status"]=="unchanged"
        import_history(docs_history,root=docs,ok=False)
        import_history(identities+pair("wrong","workspace"),alias="docs",ok=False)
        exact=api("fleet?exact="+imported_docs["sessionId"],peers)["sessions"][0]
        assert exact["workspace"]=="docs"
        image_identity=dict(type="session_meta",payload=dict(id=str(uuid.uuid4()),cwd=directory))
        image_rows=pair("look","visible")
        picture=dict(type="input_image",image_url="data:image/png;base64,"+png)
        image_rows[0]["payload"]["content"].append(picture)
        text_import=import_history([image_identity]+image_rows)
        assert api("fleet?thread="+text_import["sessionId"],peers)["messages"][0]["files"]==[]
        image_identity["payload"]["id"]=str(uuid.uuid4())
        image_rows[0]["payload"]["content"]=[picture]
        image_record=[image_identity]+image_rows
        image_import=import_history(image_record,images=True)
        assert import_history(image_record,images=True)["status"]=="unchanged"
        assert api("fleet?thread="+image_import["sessionId"],peers)["messages"][0]["files"]==["image-1.png"]
        picture["image_url"]="data:image/jpeg;base64,/9j/"
        import_history(image_record,images=True,ok=False)
        for url in ("file:///etc/hosts","https://example.invalid/image","data:image/png;base64,AAAA"):
            image_identity["payload"]["id"]=str(uuid.uuid4())
            picture["image_url"]=url
            import_history(image_record,images=True,ok=False)
        for flavor in ("codex","claude","pi"):
            tool_native=str(uuid.uuid4())
            if flavor=="codex":
                turns=pair("call","response")
                tool_rows=[dict(type="session_meta",payload=dict(id=tool_native,cwd=directory)),turns[0],
                    dict(type="response_item",payload=dict(type="function_call",call_id="t",name="Read",arguments="sensitive")),
                    dict(type="response_item",payload=dict(type="function_call_output",call_id="t",output="Exit code: 2\nsensitive")),turns[1]]
            elif flavor=="claude":
                tool_rows=[dict(sessionId=tool_native,cwd=directory,type=role,message=dict(content=body))
                    for role,body in [("user","call"),("assistant",[dict(type="tool_use",name="Read",id="t",input="sensitive")]),
                        ("user",[dict(type="tool_result",tool_use_id="t",content="sensitive",is_error=True)]),("assistant","response")]]
            else:
                tool_rows=[dict(type="session",id=tool_native,cwd=directory)]
                for i,msg in enumerate([dict(role="user",content="call"),
                    dict(role="assistant",content=[dict(type="toolCall",id="t",name="Read",arguments="sensitive")]),
                    dict(role="toolResult",toolCallId="t",isError=True,content="sensitive"),
                    dict(role="assistant",content="response")]):
                    tool_rows.append(dict(type="message",id=str(i),parentId=str(i-1) if i else None,message=msg))
            record=import_history(tool_rows,flavor,tools=True)
            assert record["added"]==1
            assert import_history(tool_rows,flavor,tools=True)["status"]=="unchanged"
            import_history(tool_rows,flavor,ok=False)
            turn=api("fleet?thread="+record["sessionId"],peers)["messages"][0]
            assert turn["tools"]==[dict(id="t",title="Read",status="failed")] and "sensitive" not in str(turn)
        check_branch(image_import["sessionId"],409)
        ref=check_branch(record["sessionId"],messageId=turn["id"],boundary="after")
        assert "Read" in ref and "failed" in ref and "response" in ref and "sensitive" not in ref
        oc_path=Path(directory)/"opencode-test.db"
        with sqlite3.connect(oc_path) as oc:
            oc.executescript("""
                CREATE TABLE session(id,directory);
                CREATE TABLE message(id,session_id,time_created,data);
                CREATE TABLE part(id,message_id,time_created,data);
                INSERT INTO message VALUES(1,'ses_tools',1,'{"role":"user"}'),(2,'ses_tools',2,'{"role":"assistant"}');
                INSERT INTO part VALUES(1,1,1,'{"type":"text","text":"prompt"}'),
                  (2,2,2,'{"type":"tool","callID":"c","tool":"read","state":{"status":"completed","input":"sensitive","output":"sensitive"}}'),
                  (3,2,3,'{"type":"text","text":"ok","time":{"end":1}}');
            """)
            oc.execute("INSERT INTO session VALUES('ses_tools',?)",(directory,))
        oc.close()
        for status in ("created","unchanged"):
            result=json.loads(subprocess.check_output([binary,"import","opencode",directory,oc_path,
                "--session","ses_tools","--include-tools"],env={"FUNFLEET_RUNNER_TOKEN":worker},timeout=10))
            assert result["status"]==status
            turn=api("fleet?thread="+result["sessionId"],peers)["messages"][0]
            assert turn["tools"]==[dict(id="c",title="read",status="completed")] and "sensitive" not in str(turn)
        original=identities+pair("import","first")
        result=import_history(original)
        assert result["status"]=="created" and result["added"]==1
        thread=result["sessionId"]
        api("sessions/"+thread,peers,dict(title="retained"))
        assert import_history(original)["status"]=="unchanged"
        extra=original+pair("more","second")
        assert import_history(extra)==dict(status="updated",added=1,sessionId=thread)
        import_history(original,ok=False)
        import_history(identities+pair("edited","first"),ok=False)
        import_history(extra,ok=False,secret=peers)
        import_history(extra,ok=False,root=Path(directory)/"docs")
        snapshot=api("fleet?thread="+thread+"&exact="+thread,peers)
        assert snapshot["sessions"][0]["title"]=="retained"
        assert [row["output"] for row in snapshot["messages"]]==["second","first"]
        api("sessions",peers,dict(task,id=str(uuid.uuid4()),thread=thread))
        import_history(extra+pair("third","reply"),ok=False)
        ongoing=api("poll",worker,poll)
        assert ongoing["resume"]==identities[0]["payload"]["id"]
        agents=dict(poll,agents=["codex","claude","pi"])
        api("poll",worker,dict(agents,report=dict(first_report,id=ongoing["id"],resume=ongoing["resume"])))
        isolated_id=str(uuid.uuid4())
        for expected in (True,False):
            api("sessions",peers,dict(task,id=str(uuid.uuid4()),thread=thread))
            job=api("poll",worker,dict(agents,codex_fork=True))
            assert job.get("codex_fork",False)==expected,job
            assert job["resume"]==(ongoing["resume"] if expected else isolated_id)
            api("poll",worker,dict(agents,report=dict(first_report,id=job["id"],resume=isolated_id)))
        import_history([dict(type="session_meta",payload=dict(id=isolated_id,cwd=directory))]+pair("fork","collision"),ok=False)
        native=str(uuid.uuid4())
        claude=[dict(sessionId=native,cwd=directory,type=role,message=dict(content=text))
                for role,text in [("user","Q"),("assistant","A")]]
        imported=import_history(claude,"claude")["sessionId"]
        assert api("fleet?exact="+imported,peers)["sessions"][0]["archived"]==1
        api("sessions/"+imported,peers,dict(archived=False))
        claude_mode_route=f"/api/sessions/{imported}/permission-mode"
        def reject_claude_change():
            try:
                api(claude_mode_route,peers,dict(mode="default"))
                raise AssertionError("unsupported Claude mode change")
            except urllib.error.HTTPError as exc:
                assert exc.code==409
        reject_claude_change()
        claude_runner=dict(agents,claude_modes=True)
        assert api("poll",worker,claude_runner) is None
        assert api(claude_mode_route,peers,dict(mode="plan"))["ok"]
        def resume_claude(expected,next_id):
            job=dict(task,id=str(uuid.uuid4()),thread=imported,agent="claude",prompt="Q2")
            api("sessions",peers,job)
            reject_claude_change()
            assert api("poll",worker,dict(agents,opencode_modes=True)) is None
            running=api("poll",worker,claude_runner)
            assert running["claude_mode"]=="plan" and "opencode_mode" not in running
            assert running["id"]==job["id"] and running["resume"]==expected
            reject_claude_change()
            api("poll",worker,dict(agents,report=dict(first_report,id=job["id"],output="A2",resume=next_id)))
        changed=str(uuid.uuid4())
        resume_claude(native,changed)
        resumed=[dict(row,sessionId=changed) for row in claude]+[
            dict(sessionId=changed,cwd=directory,type=role,message=dict(content=text))
            for role,text in [("user","Q2"),("assistant","A2"),("user","Q3"),("assistant","A3")]]
        assert import_history(resumed,"claude")==dict(sessionId=imported,status="updated",added=1)
        assert import_history(resumed,"claude")["status"]=="unchanged"
        import_history(claude,"claude",ok=False)
        import_history([dict(resumed[0],message=dict(content="changed")),*resumed[1:]],"claude",ok=False)
        collision=str(uuid.uuid4())
        other_history=[dict(row,sessionId=collision) for row in claude]
        other_id=import_history(other_history,"claude")["sessionId"]
        resume_claude(changed,collision)
        assert import_history(other_history,"claude")["sessionId"]==other_id
        resume_claude(changed,changed)
        pi_rows=[dict(type="session",id=str(uuid.uuid4()),cwd=directory),
                 dict(type="message",id="a",parentId=None,message=dict(role="user",content="Q")),
                 dict(type="message",id="b",parentId="a",message=dict(role="assistant",content="A"))]
        assert import_history(pi_rows,"pi")["status"]=="created"
        sibling_reply=dict(pi_rows[-1],id="c",message=dict(role="assistant",content="alternate"))
        import_history(pi_rows+[sibling_reply],"pi",ok=False)
        fork=[dict(pi_rows[0],id=str(uuid.uuid4())),*pi_rows[1:],sibling_reply]
        forked=import_history(fork,"pi")
        assert import_history(fork,"pi")["status"]=="unchanged"
        branch_turns=api("fleet?thread="+forked["sessionId"],peers)["messages"]
        assert [(m["prompt"],m["output"]) for m in branch_turns]==[("Q","alternate")]
        for invalid in (dict(sibling_reply,parentId="missing"),dict(sibling_reply,id="a"),dict(sibling_reply,parentId="c")):
            import_history(fork[:-1]+[invalid],"pi",ok=False)
        legacy_copilot=dict(poll,agents=["copilot"],opencode_modes=True)
        capable=dict(legacy_copilot,copilot_modes=True)
        assert api("poll",worker,capable) is None
        copilot_id=str(uuid.uuid4())
        copilot_task=dict(id=copilot_id,machine="alpha",agent="copilot",prompt="first")
        api("sessions",peers,copilot_task)
        assert api("poll",worker,capable)["id"]==copilot_id
        mode_url=f"/api/sessions/{copilot_id}/copilot-agent-mode"
        def reject_copilot_change():
            try:
                api(mode_url,peers,dict(mode="interactive"))
                raise AssertionError("changed busy or unsupported Copilot session")
            except urllib.error.HTTPError as exc:
                assert exc.code==409
        copilot_report=dict(first_report,id=copilot_id,resume=str(uuid.uuid4()))
        api("poll",worker,dict(legacy_copilot,report=copilot_report))
        reject_copilot_change()
        assert api("poll",worker,capable) is None
        for mode in ("plan","interactive"):
            assert api(mode_url,peers,dict(mode=mode))["ok"]
            follow=dict(copilot_task,id=str(uuid.uuid4()),thread=copilot_id)
            if mode=="plan":
                try:
                    api("sessions",peers,dict(follow,allowPeerWrites=True))
                    raise AssertionError("delegated writes in Copilot plan mode")
                except urllib.error.HTTPError as exc:
                    assert exc.code==400
            api("sessions",peers,follow)
            reject_copilot_change()
            assert api("poll",worker,legacy_copilot) is None
            claim=api("poll",worker,capable)
            assert claim["id"]==follow["id"] and claim["copilot_plan"]==(mode=="plan")
            assert "opencode_mode" not in claim and "claude_mode" not in claim
            reject_copilot_change()
            api("poll",worker,dict(capable,report=dict(copilot_report,id=claim["id"])))
        # Seed a long inactive transcript without executing thousands of CLI turns.
        export_url="/api/sessions/export-0/export"
        with sqlite3.connect(Path(directory)/"funfleet.sqlite") as db:
            db.executemany("INSERT INTO sessions(id,thread,machine,agent,prompt,state) VALUES(?,'export-0','alpha','codex','x','done')",
                           [(f"export-{i}",) for i in range(20001)])
        warning=api(export_url,timeout=30)
        assert warning["type"]=="warning" and warning["count"]==20001 and warning["limit"]==20000
        forced=api(export_url+"?force=true",timeout=30)
        assert len(forced["messages"])==20001 and forced["messages"][-1]["id"]=="export-20000"
        with sqlite3.connect(Path(directory)/"funfleet.sqlite") as db:
            db.execute("UPDATE sessions SET prompt=? WHERE thread='export-0'",("x"*5300,))
        try:
            api(export_url+"?force=true",timeout=60)
            raise AssertionError("forced export exceeded size limit")
        except urllib.error.HTTPError as exc:
            assert exc.code==413
            result=json.load(exc)
            assert result["code"]=="session_export_too_large" and result["estimatedBytes"]>result["maxBytes"]==104857600
        state=Path(directory)/"service-state"
        service_env=dict(FUNFLEET_RUNNER_TOKEN=worker,PATH=directory,HOME=directory,FUNFLEET_STATE_DIR=str(state),
            FUNFLEET_WORKSPACES=json.dumps({"legacy":directory}))
        def service(*args):
            return subprocess.check_output([binary,"runner",*args],cwd=directory,text=True,timeout=25,env=service_env).strip()
        def registered_roots():
            return next((m["metadata"]["workspaceRoots"] for m in api("/api/machines",peers)["machines"] if m["id"]=="alpha"),[])
        supervised_env=dict(service_env,FUNFLEET_RUNNER_TOKEN=supervisor_key,FUNFLEET_RUNNER_SUPERVISED="1")
        manager=Path(os.environ["FUNFLEET_TEST_SUPERVISOR"])
        config=Path(directory)/"supervisord.conf"
        log=Path(directory)/"supervisord.log"
        config.write_text(f"""[supervisord]
nodaemon=true
pidfile={directory}/supervisord.pid
logfile={log}
childlogdir={directory}
[program:runner]
command={binary} runner start-sync {directory}
startsecs=0
autorestart=true
stopasgroup=true
""")
        supervised=subprocess.Popen([sys.executable,"-m","supervisor.supervisord","-c",config],
            cwd=directory,env=dict(supervised_env,PYTHONPATH=str(manager)))
        try:
            until(lambda:any(m["id"]=="supervised" and m["metadata"]["supervisedRestart"]
                              for m in api("/api/machines",peers)["machines"]))
            def probe(prompt):
                job=dict(id=str(uuid.uuid4()),machine="supervised",agent="codex",prompt=prompt)
                api("sessions",peers,job)
                return job["id"]
            busy=probe("slow")
            until(lambda:api("fleet?thread="+busy,peers)["messages"][0]["output"]=="slow")
            restart="/api/machines/supervised/restart-runner"
            try:
                api(restart,peers,{})
                raise AssertionError("accepted restart while busy")
            except urllib.error.HTTPError as exc:
                assert exc.code==409 and json.load(exc)["code"]=="restart_failed"
            api("/api/sessions/"+busy+"/abort",peers,{})
            assert api(restart,peers,{})["message"]
            until(lambda:log.read_text().count("spawned: 'runner'")==2)
            assert "exit status 0" in log.read_text()
            replacement=probe("after-restart")
            until(lambda:api("fleet?thread="+replacement,peers)["messages"][0]["state"]=="done")
            assert api("fleet?thread="+replacement,peers)["messages"][0]["output"]=="after-restart"
            assert log.read_text().count("spawned: 'runner'")==2
        finally:
            supervised.terminate()
            supervised.wait(timeout=15)
        for flags in [("--workspace-root",),("--workspace-root=",),("--workspace-root","--unknown"),
                      ("--workspace-root","missing-folder"),("--workspace-root","funfleet.sqlite"),(directory,"--workspace-root",directory)]:
            rejected=subprocess.run([binary,"runner","start",*flags],cwd=directory,env=service_env,capture_output=True,timeout=5)
            assert rejected.returncode==1 and not (state/"runner.ready").exists()
        try:
            assert "started" in service("start",directory)
            assert (state/"runner.ready").is_file()
            assert service("logs")==str(state/"runner.log")
            until(lambda:registered_roots()==["default","legacy"])
            assert "started" in service("start","--workspace-root","~","--workspace-root=~/docs","--workspace-root",".")
            until(lambda:registered_roots()==["default","root-2"])
            assert "stopped" in service("stop")
            assert not (state/"runner.ready").exists()
            log=(state/"runner.log").read_text()
            assert log.count("runner ready")==2 and worker not in log
        finally:
            service("stop")
    finally:
        for process in reversed(processes):
            process.terminate()
            process.wait(timeout=5)


def check_delegated_write_boundaries(root):
    env=dict(FUNFLEET_TOKEN=admin,FUNFLEET_RUNNERS=json.dumps({"alpha":node}),
             FUNFLEET_CODEX_ONLY="1",FUNFLEET_WRITES="1")
    poll=dict(agents=["codex","claude"],busy=False,peers=True,project=True,
              write_isolation=True,workspaces=["default"],parallel=1)
    parent=str(uuid.uuid4())
    scope=dict(thread=parent,machine="alpha",workspace="default",path="sample.py",
               prompt="edit",model="gpt-5.4",head="a"*40,digest="b"*64)
    writes="/api/v2/writes"
    claim="/api/v2/runner/writes/claim"
    terminal=f"sessions/{parent}/terminal"
    auth={"X-FunFleet-Runner":node}

    def denied(path,token,body,code=401,headers=None):
        try:
            api(path,token,body,headers=headers)
            raise AssertionError("unauthorized operation: "+path)
        except urllib.error.HTTPError as exc:
            assert exc.code==code,(path,exc.code)

    with subprocess.Popen([binary,"hub"],cwd=root,env=env) as process:
        try:
            until(lambda:api("fleet"))
            assert api("poll",node,poll) is None
            api("sessions",admin,dict(id=parent,agent="codex",machine="alpha",prompt="delegate",allowPeerWrites=True))
            delegate=api("poll",node,poll)["peer_token"]
            spawn=dict(name="spawn_peer",arguments=dict(message="inspect only"))
            for field in (dict(agent="claude"),dict(allowPeerWrites=True),dict(scope=scope)):
                denied("peer",delegate,dict(spawn,arguments=dict(spawn["arguments"],**field)),400)
            body=dict(id=str(uuid.uuid4()),scope=scope)
            pending=api(writes,admin,body)
            path=writes+"/"+pending["id"]
            confirm=dict(generation=pending["generation"],scope=scope)
            new=dict(id=str(uuid.uuid4()),scope=scope)
            def reject_write_access(token):
                denied(writes,token,new)
                denied(path+"/approve",token,confirm)
                denied(claim,token,{})
            reject_write_access(delegate)
            child=api("peer",delegate,spawn)["sessionId"]
            def finish(turn):
                report=dict(id=turn,success=True,output="done",resume=str(uuid.uuid4()))
                assert api("poll",node,dict(poll,report=report)) is None
            finish(parent)
            job=api("poll",node,poll)
            assert job["id"]==child and job["agent"]=="codex" and job["workspace"]=="default"
            reader=job["peer_token"]
            assert api("peer",reader,dict(name="list_peers",arguments={}))["caller"]==child
            denied("peer",reader,spawn,403)
            reject_write_access(reader)
            ticket=api(terminal,admin,{},headers=auth)["control"]
            old={"X-FunFleet-Control":ticket}
            reject_write_access(ticket)
            denied(writes,admin,new,409,old)
            denied(path+"/approve",admin,confirm,409,old)
            assert api(path)==pending
            assert api(f"/api/sessions/{parent}/switch",admin,{})["ok"]
            approved=api(path+"/approve",admin,confirm)
            assert approved["state"]=="approved"
            assert not api(writes+"?thread="+child)["tasks"]
            current=api(terminal,admin,{},headers=auth)["control"]
            denied(terminal,admin,{},409,{**auth,**old})
            assert api(claim,node,{}) is None and api(path)==approved
            denied(f"/api/sessions/{parent}/archive",admin,{},409)
            route=f"sessions/{parent}/dissolve"
            denied(route,admin,api(route),409)
            # The blocked parent cannot prevent an independently authorized sibling from proceeding.
            other=api("/api/machines/alpha/spawn",admin,dict(agent="codex",directory="default"))["sessionId"]
            second=api(writes,admin,dict(id=str(uuid.uuid4()),scope=dict(scope,thread=other)))
            second_path=writes+"/"+second["id"]
            api(second_path+"/approve",admin,dict(generation=second["generation"],scope=second["scope"]))
            granted=api(claim,node,{})
            assert granted["id"]==second["id"] and api(path)==approved
            denied(f"/api/sessions/{other}/archive",admin,{},409)
            api("/api/v2/runner/writes/"+second["id"]+"/report",node,
                dict(generation=second["generation"],lease=granted["lease"],state="failed"))
            assert api(f"/api/sessions/{other}/archive",admin,{})["ok"]
            # The lease is stored in the Hub's temporary table and lasts 30 real seconds.
            for _ in range(36):
                if not api("fleet?thread="+parent)["terminalControlled"]:
                    break
                api("poll",node,dict(poll,busy=True))
                time.sleep(1)
            else:
                raise AssertionError("terminal lease did not expire")
            stale=dict(id=str(uuid.uuid4()),thread=parent,agent="codex",machine="alpha",prompt="expired")
            denied("sessions",admin,stale,409,{"X-FunFleet-Control":current})
            for token in (delegate,reader,current):
                denied(claim,token,{})
            finish(child)
            assignment=api(claim,node,{})
            assert assignment["id"]==pending["id"] and assignment["scope"]==scope
            report=dict(generation=assignment["generation"],lease=assignment["lease"],state="failed")
            api("/api/v2/runner/writes/"+assignment["id"]+"/report",node,report)
            task=dict(stale,id=str(uuid.uuid4()),thread=child,prompt="in flight")
            api("sessions",admin,task)
            active=api("poll",node,poll)
            assert active["id"]==task["id"]
            route=f"sessions/{parent}/dissolve"
            preview=api(route)
            assert [t for row in preview["sessions"] for t in row["tasks"]]==[active["id"]]
            api(route,admin,preview)
            denied("peer",active["peer_token"],dict(name="list_peers",arguments={}))
            finish(active["id"])
            cancelled=api("fleet?thread="+child)["messages"][0]
            assert cancelled["id"]==active["id"] and cancelled["state"]=="cancelled" and not cancelled["output"]
            print("Peer, terminal and write authorities stayed independent through lease expiry",flush=True)
        finally:
            process.terminate()


with tempfile.TemporaryDirectory() as delegated_root:
    check_delegated_write_boundaries(delegated_root)
