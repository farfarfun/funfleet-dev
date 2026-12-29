"""Exercise installed CLIs against loopback model APIs on GitHub Actions."""
import base64
import struct
import zlib
import json
import os
import shutil
import signal
import sqlite3
import subprocess
import tempfile
import threading
import time
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def sample_png():
    def chunk(kind, data):
        return struct.pack(">I",len(data)) + kind + data + struct.pack(">I",zlib.crc32(kind + data))
    image = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR",struct.pack(">IIBBBBB",32,32,8,2,0,0,0))
    image += chunk(b"IDAT",zlib.compress((b"\x00" + b"\x16\x24\x57"*32)*32)) + chunk(b"IEND",b"")
    return base64.b64encode(image).decode()


def has_image(request):
    for msg in request.get("messages",request.get("input",[])):
        for block in msg.get("content",[]):
            if not isinstance(block,dict) or block.get("type") not in ("image","input_image"):
                continue
            data = block.get("image_url") or block.get("source",{}).get("data","")
            if base64.b64decode(data.split(",")[-1]).startswith((b"\x89PNG",b"\xff\xd8",b"RIFF")):
                return True
    return False


read_observed = threading.Event()
plan_observed = threading.Event()
claude_plan_observed = threading.Event()
xhigh_observed = threading.Event()
peer_observed = threading.Event()
spawn_observed = threading.Event()
ping_observed = threading.Event()
mention_observed = threading.Event()
peer_target = str(uuid.uuid4())
allow_completion = threading.Event()
stop_ready = threading.Event()
claude_complete = threading.Event()


class Model(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path!="/coding/v1/usages" or self.headers.get("Authorization")!="Bearer quota-fixture":
            self.send_error(404)
            return
        body=json.dumps(dict(limits=[dict(detail=dict(remaining=30,limit=40,resetTime="2030-01-01T00:00:00Z"))],
                             usage=dict(remaining="5",limit="20"),secret="quota-fixture")).encode()
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if self.path.endswith("/responses"):
            agent = "codex"
        elif ":streamGenerateContent" in self.path or ":generateContent" in self.path:
            agent = "gemini"
        elif self.path.startswith("/v1/messages"):
            agent = "claude"
        else:
            self.send_error(404)
            return
        assert self.headers.get("Content-Encoding", "identity") == "identity"
        text = body.decode()
        if agent=="claude" and "prompt-turn-two" in text and "plan mode" in text.lower():
            claude_plan_observed.set()
        if agent=="codex" and "prompt-turn-one" in text and "Plan Mode" in text:
            plan_observed.set()
        if agent=="codex" and "prompt-turn-two" in text and (json.loads(text).get("reasoning") or {}).get("effort")=="xhigh":
            xhigh_observed.set()
        answer = "ack-turn-one"
        if "native-image-required" in text and ("fixture-note" not in text or not has_image(json.loads(text))):
            answer="missing attachment"
        if "fixture-note" in text and not has_image(json.loads(text)):
            answer = "missing image"
        if "native-text-handoff" in text:
            answer="text-only" if ("attachmentsOmitted" in text and "ack-turn-one" in text and not has_image(json.loads(text))
                and not any(marker in text for marker in ["fixture-note","note.txt","dot.png","prompt-turn-two"])) else "unexpected handoff"
        if "native-summary-request" in text:
            answer="no request"
            if "AGENT_NOTIFY_SUMMARY" in str(json.loads(text).get("system")):
                answer='answer\nAGENT_NOTIFY_SUMMARY {"version":1,"status":"done","summary":"fixture summary"}'
        if "native-command-arg" in text or "native-skill-arg" in text:
            print("Selection markers",agent,[m for m in ("/build", "Build project", "command-body-marker", "$ARGUMENTS", "$format", "Format sources", "skill-body-marker") if m in text],flush=True)
        if "native-command-arg" in text:
            answer="command expanded" if "command-body-marker native-command-arg" in text else "unexpanded command"
        if "native-skill-arg" in text:
            answer="skill expanded" if "skill-body-marker" in text else "unexpanded skill"
        if "prompt-turn-two" in text:
            answer = "history-ok" if "ack-turn-one" in text else "history-missing"
            if agent == "codex":
                self.server.codex_followup = json.loads(text)
        if "copilot-interactive-again" in text:
            messages=json.loads(text)["messages"]
            current=next(m for m in reversed(messages) if m["role"]=="user")
            answer="interactive-ok" if "history-ok" in text and "Plan mode for this turn" not in str(current) else "unexpected mode"
        if "prompt-turn-two" in text and "omit-on-fork" in text:
            answer="unexpected later turn"
        if "native-steer-instruction" in text:
            answer="steer observed"
        elif "native-steer-start" in text:
            answer="first segment"
        if "native-opencode-permission" in text and json.loads(text).get("tools"):
            # Separate tool events from the preceding session and permission updates.
            time.sleep(0.75)
        self.send_response(200)
        if agent=="gemini":
            stream=":streamGenerateContent" in self.path
            self.send_header("Content-Type","text/event-stream" if stream else "application/json")
            self.end_headers()
            part=dict(text=answer)
            if "native-agy-form" in text:
                responses=[p["functionResponse"] for entry in json.loads(text).get("contents",[])
                           for p in entry.get("parts",[]) if "functionResponse" in p]
                if responses:
                    part=dict(text="blue observed" if "BLUE" in str(responses) else "missing choice")
                else:
                    part=dict(functionCall=dict(name="ask_question",args=dict(questions=[
                        dict(question="Choose a test color",is_multi_select=False,options=["RED","BLUE"])])))
            result=json.dumps(dict(candidates=[dict(index=0,finishReason="STOP",
                content=dict(role="model",parts=[part]))],
                usageMetadata=dict(promptTokenCount=10,candidatesTokenCount=1,totalTokenCount=11)))
            self.wfile.write((f"data: {result}\n\n" if stream else result).encode())
            return
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()

        def event(kind, **data):
            payload = json.dumps(dict(type=kind, **data))
            self.wfile.write(f"event: {kind}\ndata: {payload}\n\n".encode())

        if agent == "codex":
            response = dict(id="resp_1", object="response", status="in_progress")
            item = dict(id="msg_1", type="message", role="assistant", content=[
                dict(type="output_text", text=answer, annotations=[])])
            event("response.created", response=response)
            if "native-codex-form" in text:
                answers=[entry for entry in json.loads(text)["input"] if entry.get("type")=="function_call_output" and entry.get("call_id")=="color"]
                if answers:
                    item["content"][0]["text"]="blue observed" if "BLUE" in str(answers) else "missing choice"
                else:
                    question=dict(id="color",header="Color",question="Choose a test color",options=[
                        dict(label="RED",description="Warm"),dict(label="BLUE",description="Cool")])
                    item=dict(type="function_call",id="fc_color",call_id="color",name="request_user_input",
                              arguments=json.dumps(dict(questions=[question])),status="completed")
            spawning = "native-peer-spawn" in text and "Peer reply from /sessions/" not in text
            if spawning or any(marker in text for marker in ("native-peer-check","native-peer-write","native-mention-check")):
                inspecting = "native-mention-check" in text
                writing = "native-peer-write" in text
                tool = "ping_peer" if writing else "list_peers"
                arguments = (dict(sessionId=peer_target, wake=True, message="fixture delivery")
                             if writing else dict(includeInactive=True))
                request = json.loads(text)
                if spawning:
                    tool="spawn_peer"
                    arguments=dict(name="MCP child",message="fixture child request",replyVia="hub")
                if inspecting:
                    prompt = next((part["text"] for item in request["input"] if item.get("role") == "user"
                                   for part in item["content"] if "native-mention-check" in part.get("text","")), "")
                    assert f'@{peer_target} @"example.txt"' in prompt
                    tool = "inspect_peer"
                    arguments = dict(sessionId=prompt.split("@",1)[1].split()[0])
                outputs = [i for i in request["input"] if i.get("call_id")=="call_peer" and i.get("type")=="function_call_output"]
                if outputs:
                    if spawning and "sessionId" in str(outputs) and "queue" in str(outputs):
                        spawn_observed.set()
                    elif inspecting and peer_target in str(outputs) and "native-peer-check" in str(outputs):
                        mention_observed.set()
                    elif writing and "sessionId" in str(outputs) and peer_target in str(outputs):
                        ping_observed.set()
                    elif not writing and "sessions" in str(outputs) and "caller" in str(outputs):
                        peer_observed.set()
                    else:
                        print("peer error categories", [word for word in ("approval","denied","blocked","permission","rejected","unavailable","invalid","timeout","cancel","failed","not found","policy","disabled") if word in str(outputs).lower()],flush=True)
                else:
                    found = [i for i in request["input"] if i.get("type")=="tool_search_output"]
                    catalog = request["tools"] + [t for i in found for t in i["tools"]]
                    names = [(t.get("name") if t.get("type")=="namespace" else None, f.get("name",""))
                             for t in catalog for f in t.get("tools",[t])]
                    peer = next((entry for entry in names if entry[1].endswith(tool)),None)
                    if peer:
                        namespace,name = peer
                        item = dict(type="function_call",id="fc_peer",call_id="call_peer",
                                    name=name,arguments=json.dumps(arguments),status="completed")
                        if namespace:
                            item["namespace"] = namespace
                    elif not found and any(t["type"]=="tool_search" for t in catalog):
                        item = dict(type="tool_search_call",id="ts_peer",call_id="find_peer",
                                    execution="client",arguments=dict(query=tool),status="completed")
                    else:
                        print("available tools",names,flush=True)
            if answer=="first segment":
                event("response.output_item.added", output_index=0,item=dict(item,content=[]))
                event("response.output_text.delta",item_id="msg_1",output_index=0,content_index=0,delta="first segment")
                self.wfile.flush()
                stop_ready.set()
                allow_completion.wait(20)
            event("response.output_item.done", output_index=0, item=item)
            event("response.completed", response=dict(response, status="completed", output=[item], usage=dict(input_tokens=10,output_tokens=1,total_tokens=11,input_tokens_details=dict(cached_tokens=2),output_tokens_details=dict(reasoning_tokens=0))))
        else:
            usage = dict(input_tokens=10, output_tokens=1)
            event("message_start", message=dict(id="msg_"+uuid.uuid4().hex, type="message", role="assistant",
                  model=json.loads(text).get("model","claude-sonnet-4-6"), content=[], usage=usage, stop_reason=None))
            if "native-opencode-form" in text and json.loads(text).get("tools"):
                if "toolu_form" not in text:
                    names=[t["name"] for t in json.loads(text)["tools"]]
                    print("OpenCode question tools",[n for n in names if "question" in n],flush=True)
                    question=dict(question="Choose a test color",header="Color",options=[
                        dict(label="RED",description="Warm"),dict(label="BLUE",description="Cool")])
                    event("content_block_start",index=0,content_block=dict(type="tool_use",id="toolu_form",name="question",input={}))
                    event("content_block_delta",index=0,delta=dict(type="input_json_delta",partial_json=json.dumps(dict(questions=[question,
                        dict(question="Choose a test material",header="Material",options=[
                            dict(label="OAK",description="Wood"),dict(label="SLATE",description="Stone")])]))))
                    event("content_block_stop",index=0)
                    event("message_delta",delta=dict(stop_reason="tool_use",stop_sequence=None),usage=usage)
                    event("message_stop")
                    return
                answers=[block for message in json.loads(text)["messages"] if isinstance(message["content"],list)
                         for block in message["content"] if block.get("tool_use_id")=="toolu_form"]
                answer="blue observed" if "BLUE" in str(answers) and "SLATE" in str(answers) else "missing choice"
            if "native-opencode-permission" in text and json.loads(text).get("tools"):
                if "toolu_read" not in text:
                    assert any(t["name"]=="read" for t in json.loads(text)["tools"])
                    event("content_block_start",index=0,content_block=dict(type="tool_use",id="toolu_read",name="read",input={}))
                    event("content_block_delta",index=0,delta=dict(type="input_json_delta",partial_json=json.dumps(dict(path=str(repo/"example.txt")))))
                    event("content_block_stop",index=0)
                    event("message_delta",delta=dict(stop_reason="tool_use",stop_sequence=None),usage=usage)
                    event("message_stop")
                    return
                if "permission read marker" in text:
                    read_observed.set()
                answer="file observed" if read_observed.is_set() else "read blocked"
            if "native-claude-peer" in text:
                tool="mcp__funfleet__list_peers"
                if "toolu_list" not in text and any(t.get("name")==tool for t in json.loads(text).get("tools",[])):
                    event("content_block_start",index=0,content_block=dict(type="tool_use",id="toolu_list",name=tool,input={}))
                    event("content_block_delta",index=0,delta=dict(type="input_json_delta",partial_json='{"includeInactive":true}'))
                    event("content_block_stop",index=0)
                    event("message_delta",delta=dict(stop_reason="tool_use",stop_sequence=None),usage=usage)
                    event("message_stop")
                    return
                answer="list observed" if "toolu_list" in text and "caller" in text and "sessions" in text else "missing list result" if "toolu_list" in text else "missing list tool"
            if "native-claude-ask" in text:
                if "toolu_question" not in text:
                    question=dict(question="Choose a color",header="Color",multiSelect=False,
                        options=[dict(label="Blue",description="Cool"),dict(label="Red",description="Warm")])
                    multi=dict(question="Select materials",header="Materials",multiSelect=True,
                        options=[dict(label="Oak",description="Wood"),dict(label="Slate",description="Stone")])
                    event("content_block_start",index=0,content_block=dict(type="tool_use",id="toolu_question",name="AskUserQuestion",input={}))
                    event("content_block_delta",index=0,delta=dict(type="input_json_delta",partial_json=json.dumps(dict(questions=[question,multi]))))
                    event("content_block_stop",index=0)
                    event("message_delta",delta=dict(stop_reason="tool_use",stop_sequence=None),usage=usage)
                    event("message_stop")
                    return
                answer="reply observed" if "Turquoise" in text and "Oak, Slate" in text else "missing answer"
            event("content_block_start", index=0, content_block=dict(type="text", text=""))
            event("content_block_delta", index=0, delta=dict(type="text_delta", text=answer))
            if "claude-stream-start" in text:
                self.wfile.flush()
                claude_complete.wait(16)
                event("content_block_delta",index=0,delta=dict(type="text_delta",text=" finished"))
            event("content_block_stop", index=0)
            event("message_delta", delta=dict(stop_reason="end_turn", stop_sequence=None), usage=usage)
            event("message_stop")


def api(path, data=None, method=None):
    base="http://127.0.0.1:7310"
    request = urllib.request.Request(base + (path if path.startswith("/api/") else "/api/v1/" + path),method=method,
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
        data=json.dumps(data).encode() if data is not None else None)
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.load(response)


def wait_for(check):
    for _ in range(120):
        try:
            if result := check():
                return result
        except urllib.error.URLError:
            pass
        time.sleep(0.5)
    raise AssertionError(api("fleet"))


def verify_form(agent,prompt):
    form_id=str(uuid.uuid4())
    api("sessions",dict(id=form_id,machine="test",agent=agent,prompt=prompt,planMode=agent=="codex"))
    def form_status():
        row=api("fleet?thread="+form_id)
        return row if row["approvals"] or row["messages"][0]["state"] in ("done","failed") else None
    state=wait_for(form_status)
    assert state["approvals"],state["messages"][0]["output"][:180]
    ask=state["approvals"][0]
    assert ask["question"] and ask["task"]==form_id and "BLUE" in ask["details"]
    api("sessions/"+form_id+"/decision",dict(key=ask["key"],allow=True,answer="BLUE"))
    if agent=="opencode":
        def next_form():
            row=form_status()
            if row and (not row["approvals"] or row["approvals"][0]["key"]!=ask["key"]):
                return row
        state=wait_for(next_form)
        assert state["approvals"],state["messages"][0]["output"][:180]
        next_ask=state["approvals"][0]
        assert next_ask["question"] and next_ask["task"]==form_id and "SLATE" in next_ask["details"]
        api("sessions/"+form_id+"/decision",dict(key=next_ask["key"],allow=True,answer="SLATE"))
    wait_for(lambda:api("fleet?thread="+form_id)["messages"][0]["state"] in ("done","failed"))
    result=api("fleet?thread="+form_id)["messages"][0]
    assert result["state"]=="done" and result["output"]=="blue observed",result
    print(agent,"form choice returned to model",flush=True)


def verify_opencode_tools(repo,env):
    read_observed.clear()
    config=json.loads(env["OPENCODE_CONFIG_CONTENT"])
    config["permission"]={"read":{"*":"deny","*example.txt":"allow"}}
    subprocess.run(["opencode","run","--format","json","native-opencode-permission"],cwd=repo,
        env=dict(env,OPENCODE_CONFIG_CONTENT=json.dumps(config)),timeout=60,check=True,stdout=subprocess.DEVNULL)
    assert read_observed.is_set()
    db=Path(env["HOME"])/".local/share/opencode/opencode.db"
    with sqlite3.connect(db.as_uri()+"?mode=ro",uri=True) as connection:
        session,=connection.execute("""SELECT s.id FROM session_v2 s JOIN session_message m ON m.session_id=s.id
            WHERE s.directory=? AND m.type='user' AND json_extract(m.data,'$.text')='native-opencode-permission'""",(str(repo),)).fetchone()
    connection.close()
    command=[binary,"import","opencode","--workspace","docs",db,"--session",session,"--include-tools"]
    for status in ("created","unchanged"):
        result=json.loads(subprocess.check_output(command,cwd=repo,env=env,timeout=15))
        assert result["status"]==status,result
        msg=api("fleet?thread="+result["sessionId"])["messages"][0]
        assert msg["output"].strip()=="file observed" and "permission read marker" not in str(msg)
        assert [(t["title"],t["status"]) for t in msg["tools"]]==[("read","completed")],msg["tools"]
    print("OpenCode v2 tool history imported twice without file content",flush=True)


def verify_permissions(repo):
    for allow in (True, False, None):
        read_observed.clear()
        task_id=str(uuid.uuid4())
        api("sessions",dict(id=task_id,machine="test",agent="opencode",workspace="docs",prompt="native-opencode-permission",denyToolRequests=allow is None))
        def observe_read():
            page=api("fleet?thread="+task_id)
            return page if page["approvals"] or page["messages"][0]["state"] in ("done","failed") else None
        page=wait_for(observe_read)
        if allow is not None:
            assert len(page["approvals"])==1,page["messages"][0]
            approval=page["approvals"][0]
            details=json.loads(approval["details"])
            assert approval["task"]==task_id and not approval["question"] and details["kind"]=="read",approval
            assert details["toolCallId"]=="toolu_read" and ("example.txt" in approval["details"] or details["targetUnspecified"]),details
            api("sessions/"+task_id+"/decision",dict(key=approval["key"],allow=allow))
            page=wait_for(observe_read)
        assert not page["approvals"]
        message=page["messages"][0]
        assert read_observed.is_set()==bool(allow),message
        assert [(t["id"],t["status"]) for t in message["tools"]]==[("toolu_read","completed" if allow else "failed")],message
        # OpenCode 2 cancels the prompt on permission rejection.
        expected=("done","file observed") if allow else ("failed",'ACP stopped: "cancelled"')
        assert (message["state"],message["output"])==expected,message
        print("OpenCode read permission",allow,message["output"],flush=True)


def verify_opencode(tmp, env):
    process = subprocess.run(["opencode","run","--format","json","prompt-turn-one"],
                             cwd=tmp,env=env,capture_output=True,timeout=60,check=True)
    events = [json.loads(line) for line in process.stdout.splitlines() if line.startswith(b"{")]
    session = next(item["sessionID"] for item in events if item.get("sessionID"))
    db = Path(tmp)/".local/share/opencode/opencode.db"
    command = [binary,"import","opencode",tmp,db,"--session",session]
    def ingest():
        return json.loads(subprocess.check_output(command,cwd=tmp,env=env,timeout=15))
    listing="/api/opencode/sessions?machineId=test&cwd=default"
    rows=api(listing)["sessions"]
    match=next(row for row in rows if row["id"]==session)
    assert "hapiSessionId" not in match and match["lastUserMessage"]=="prompt-turn-one",match
    assert api("/api/opencode/sessions?cwd=default")["machineId"]=="test"
    assert not api(listing.replace("default","docs"))["sessions"]
    route="/api/opencode/import-sessions"
    request=dict(machineId="test",cwd="default",sessionIds=[session])
    result=api(route,request)
    assert result["success"] and result["results"][0]["action"]=="created",result
    root=result["results"][0]["hapiSessionId"]
    assert any(row.get("hapiSessionId")==root for row in api(listing)["sessions"])
    assert api(route,dict(sessionIds=[session]))["results"][0]["action"]=="unchanged"
    assert not api(route,dict(request,cwd="docs"))["success"]
    try:
        api(route,dict(request,sessionIds=["../../other"]))
        raise AssertionError("invalid native ID accepted")
    except urllib.error.HTTPError as exc:
        assert exc.code==400
    assert ingest() == dict(sessionId=root,status="unchanged",added=0)
    command[3] = str(Path(tmp)/"docs")
    assert subprocess.run(command,cwd=tmp,env=env,timeout=15).returncode != 0
    page = "fleet?thread="+root
    assert api(page)["messages"][0]["output"].strip() == "ack-turn-one"
    api("sessions/"+root,dict(archived=False))
    models="/api/machines/test/opencode-models"
    for suffix in ("","?cwd=../private"):
        try:
            api(models+suffix)
            raise AssertionError("missing or unknown workspace accepted")
        except urllib.error.HTTPError as exc:
            assert exc.code==400
    catalog=api(models+"?cwd=default")
    assert catalog["success"] and {"modelId":"anthropic/claude-sonnet-4-6"} in catalog["availableModels"]
    assert all(set(m)=={"modelId"} for m in catalog["availableModels"])
    assert api(f"/api/sessions/{root}/opencode-models")==catalog
    variants="/api/machines/test/opencode-model-variants?cwd="
    try:
        api(variants+"../private")
        raise AssertionError("variant query accepted unknown workspace")
    except urllib.error.HTTPError as exc:
        assert exc.code==400
    options=api(variants+"default")
    assert options["success"] and options["variants"]
    assert all(isinstance(v,str) for values in options["variants"].values() for v in values)
    assert api(variants+"default")==options
    assert api(models+"?cwd=default")==catalog
    print("OpenCode variant model count",len(options["variants"]),flush=True)
    print("OpenCode model count",len(catalog["availableModels"]),flush=True)
    assert api(f"/api/sessions/{root}/permission-mode",dict(mode="plan"))["ok"]
    api("sessions",dict(id=str(uuid.uuid4()),thread=root,machine="test",agent="opencode",prompt="prompt-turn-two"))
    result = wait_for(lambda: next((m for m in api(page)["messages"] if m["id"] != root and m["state"] in ("done","failed")),None))
    assert result["output"] == "history-ok",result
    for relative in [".opencode/command/qa/check.md",".config/opencode/command/personal.md"]:
        path = Path(tmp)/relative
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text("command content not sent")
    commands=api(f"/api/sessions/{root}/slash-commands")
    assert commands == dict(success=True,commands=[dict(name="personal",source="user"),dict(name="qa:check",source="project")]),commands
    print("OpenCode SQLite history imported and resumed",flush=True)


def verify_desktop(tmp, env):
    socket = Path(tmp) / "external.sock"
    uri = "unix://" + str(socket)
    external = {key: value for key, value in env.items() if not key.startswith("FUNFLEET_")}
    server = subprocess.Popen(["codex", "app-server", "--listen", uri], cwd=tmp, env=external, start_new_session=True)
    try:
        wait_for(socket.exists)
        socket.chmod(0o600)
        subprocess.run(["cargo", "test", "--locked", "-p", "funfleet-api", "--lib", "desktop::tests::external_owner",
                        "--", "--ignored", "--exact", "--nocapture"], timeout=140, check=True,
                       env=dict(os.environ, FIXTURE_SOCKET=str(socket), FIXTURE_CLI=str(binary),
                                FIXTURE_TOKEN=token, FUNFLEET_RUNNER_TOKEN=node))
    finally:
        if server.poll() is None:
            os.killpg(server.pid, signal.SIGTERM)
        server.wait(timeout=10)


def verify_readonly(config):
    # Run with an empty Hub and only the Codex CLI plus its runtime and Git on PATH.
    with tempfile.TemporaryDirectory() as root:
        base=Path(root)
        tools=base/"bin"
        tools.mkdir()
        for name in ("codex","node","git"):
            (tools/name).symlink_to(Path(shutil.which(name)).resolve())
        (base/"config.toml").write_bytes(config.read_bytes())
        work=base/"project"
        subprocess.run(["git","init","-q",work],check=True)
        tracked=work/"tracked.txt"
        tracked.write_text("original\n")
        subprocess.run(["git","add","tracked.txt"],cwd=work,check=True)
        subprocess.run(["git","-c","user.name=CI","-c","user.email=ci@example.org","commit","-qm","fixture"],cwd=work,check=True)
        tracked.write_text("preserve this edit\n")
        def status():
            return subprocess.check_output(["git","status","--porcelain"],cwd=work)
        before=status()
        local=dict(FUNFLEET_TOKEN=token,FUNFLEET_RUNNER_TOKEN=node)
        def send(*options):
            return json.loads(subprocess.check_output([binary,"codex",*options,"--json"],cwd=root,env=local,timeout=20))
        hub=subprocess.Popen([binary,"hub"],cwd=root,env=dict(FUNFLEET_TOKEN=token,
            FUNFLEET_CODEX_ONLY="1",FUNFLEET_RUNNERS=json.dumps({"test":node})))
        runner=subprocess.Popen([binary,"runner","start-sync",work],cwd=root,env=dict(
            HOME=root,CODEX_HOME=root,PATH=str(tools),FUNFLEET_RUNNER_TOKEN=node,
            FUNFLEET_CODEX_ONLY="1",FUNFLEET_PROJECT="1"))
        try:
            assert wait_for(lambda:api("fleet")["machines"])[0]["agents"]==["codex"]
            for options,expected in [((),"ack-turn-one"),(("resume","--last"),"history-ok")]:
                prompt="prompt-turn-two" if options else "prompt-turn-one"
                turn=send(*options,"--prompt",prompt)
                if not options:
                    thread=turn["thread"]
                assert turn["thread"]==thread
                def latest():
                    return api("fleet?thread="+thread)["messages"][0]
                wait_for(lambda:latest()["state"] not in ("queued","running"))
                result=latest()
                assert result["id"]==turn["id"] and result["state"]=="done" and result["output"]==expected,result
            route="machines/test/project"
            assert "+preserve this edit" in api(route,dict(action="diff"))["output"]
            try:
                api(route,dict(action="write",path="tracked.txt",content="unexpected"))
                raise AssertionError("write accepted through read-only project API")
            except urllib.error.HTTPError as error:
                assert error.code in (400,422)
            active=send("--prompt","native-steer-start")
            assert stop_ready.wait(30)
            api("sessions/"+active["id"]+"/cancel",{})
            allow_completion.set()
            # Hub cancellation precedes Runner cleanup. Let the single slot finish another turn before removing HOME.
            probe=send("--prompt","after cancellation")
            def probe_result():
                row=api("fleet?thread="+probe["thread"])["messages"][0]
                return row if row["state"] not in ("queued","running") else None
            assert wait_for(probe_result)["state"]=="done"
            assert api("fleet?thread="+active["thread"])["messages"][0]["state"]=="cancelled"
            assert status()==before and tracked.read_text()=="preserve this edit\n"
            print("Codex-only Hub and Runner: history, diff, rejected write and cancellation passed",flush=True)
        finally:
            allow_completion.set()
            for process in (runner,hub):
                process.terminate()
                process.wait(timeout=10)
            allow_completion.clear()


binary = Path("target/debug/funfleet").resolve()
token, node = uuid.uuid4().hex, uuid.uuid4().hex
with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as pool, ThreadingHTTPServer(("127.0.0.1", 0), Model) as model:
    threading.Thread(target=model.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{model.server_port}"
    subprocess.run(["git", "init", "-q", tmp], check=True)
    tracked = Path(tmp) / "example.txt"
    tracked.write_text("first version\n")
    subprocess.run(["git","add","example.txt"],cwd=tmp,check=True)
    subprocess.run(["git","-c","user.name=CI","-c","user.email=ci@example.org","commit","-qm","fixture"],cwd=tmp,check=True)
    tracked.write_text("changed text\n")
    repo = Path(tmp) / "docs"
    subprocess.run(["git","init","-q",str(repo)],check=True)
    (repo/"file with spaces.md").write_text("not sent")
    (repo/".gitignore").write_text("private.txt")
    (repo/"private.txt").write_text("not sent")
    home = Path(tmp) / ".codex"
    home.mkdir()
    (home / "config.toml").write_text(f'''model_provider = "fixture"
model = "gpt-5.4"
[model_providers.fixture]
name = "fixture"
base_url = "{url}/v1"
wire_api = "responses"
request_max_retries = 0
stream_max_retries = 0
''')
    pi = Path(tmp) / ".pi" / "agent"
    pi.mkdir(parents=True)
    (pi / "models.json").write_text(json.dumps({"providers": {"anthropic": {"baseUrl": url}}}))
    (pi / "settings.json").write_text(json.dumps({"defaultProvider": "anthropic", "defaultModel": "claude-sonnet-4-6"}))
    acp_agent=os.environ.get("FUNFLEET_TEST_ACP")
    kimi = Path(tmp) / (".kimi-code" if acp_agent=="kimi" else ".kimi")
    kimi.mkdir()
    (kimi / "config.toml").write_text(f'''default_model = "fixture"
telemetry = false
[providers.test]
type = "anthropic"
base_url = "{url}"
api_key = "fixture"
[models.fixture]
provider = "test"
model = "claude-sonnet-4-6"
max_context_size = 200000
''')
    config = dict(snapshot=False,lsp=False,permission=dict(read={"*":"allow","*example.txt":"ask"}),model="anthropic/claude-sonnet-4-6", small_model="anthropic/claude-sonnet-4-6",
                  enabled_providers=["anthropic"], provider={"anthropic":{"options":{"baseURL":url+"/v1", "apiKey":"fixture"}}})
    env = dict(HOME=tmp,FUNFLEET_OPENCODE_MODELS="1",FUNFLEET_OPENCODE_DB=str(Path(tmp)/".local/share/opencode/opencode.db"),FUNFLEET_WORKTREE_ROOT=pool, FUNFLEET_ACP='["kimi","opencode"]', OPENCODE_CONFIG_CONTENT=json.dumps(config),
               OPENCODE_DISABLE_MODELS_FETCH="1", OPENCODE_DISABLE_AUTOUPDATE="1",
                FUNFLEET_PROJECT_FILES="1", FUNFLEET_CLAUDE_COMMANDS="1", FUNFLEET_USER_SUGGESTIONS="1", FUNFLEET_SUGGESTION_DESCRIPTIONS="1", FUNFLEET_PROJECT="1", FUNFLEET_WORKSPACES=json.dumps({"docs":str(repo)}), PATH=os.environ["PATH"], FUNFLEET_RUNNER_TOKEN=node,
               CODEX_HOME=str(home), ANTHROPIC_API_KEY="fixture", ANTHROPIC_BASE_URL=url,
               CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", DISABLE_AUTOUPDATER="1")
    if os.environ.get("FUNFLEET_TEST_PERMISSIONS")=="1":
        # Keep OpenCode state outside the checkout and give the project a stable Git identity.
        env.update(HOME=pool,FUNFLEET_ACP='["opencode"]')
        (repo/"example.txt").write_text("permission read marker")
        subprocess.run(["git","add","example.txt"],cwd=repo,check=True)
        subprocess.run(["git","-c","user.name=CI","-c","user.email=ci@example.org","commit","-qm","read fixture"],cwd=repo,check=True)
    if acp_agent=="cursor":
        env.update(FUNFLEET_ACP='["cursor"]')
    if acp_agent=="antigravity":
        env.update(FUNFLEET_ACP='["antigravity"]',GEMINI_API_KEY="fixture",GOOGLE_GEMINI_BASE_URL=url,FUNFLEET_AGY_MODELS="1")
        settings=Path(tmp)/".gemini/antigravity-cli"
        settings.mkdir(parents=True)
        (settings/"settings.json").write_text(json.dumps(dict(modelProvider="gemini")))
    if acp_agent=="grok":
        env.update(FUNFLEET_ACP='["grok"]')
        grok=Path(tmp)/".grok"
        grok.mkdir()
        (grok/"config.toml").write_text(f"""[models]
default = "fixture"
[model.fixture]
model = "claude-sonnet-4-6"
base_url = "{url}/v1"
name = "Loopback"
api_backend = "messages"
api_key = "fixture"
context_window = 200000
""")
    if acp_agent=="kimi":
        env.update(FUNFLEET_ACP='["kimi"]',FUNFLEET_AGENT_QUOTAS="1",FUNFLEET_KIMI_QUOTA_KEY="quota-fixture",
                   FUNFLEET_KIMI_QUOTA_LOCAL_PORT=str(model.server_port))
    if acp_agent=="copilot":
        providers=Path(tmp)/"providers.json"
        providers.write_text(json.dumps(dict(
            providers=[dict(name="loopback",type="anthropic",baseUrl=url,apiKey="fixture")],
            models=[dict(id="claude-sonnet-4-6",provider="loopback")])))
        env.update(FUNFLEET_ACP='["copilot"]',FUNFLEET_COPILOT_MODELS="1",COPILOT_PROVIDERS_CONFIG=str(providers),
                   COPILOT_MODEL="loopback/claude-sonnet-4-6")
    if acp_agent=="dsh":
        env.update(FUNFLEET_ACP='["dsh"]',DEEPSEEK_BASE_URL=url,DEEPSEEK_API_KEY="fixture",
                   FUNFLEET_DSH_MODELS="1",DSH_PERMISSION_MODE="read-only",DSH_HOME=str(Path(tmp)/".dsh"))
    for source in ("codex","pi","claude"):
        shared = Path(pool)/source
        shared.mkdir()
        env[f"FUNFLEET_{source.upper()}_HISTORY"] = str(shared)
    if not acp_agent and os.environ.get("FUNFLEET_TEST_PERMISSIONS")!="1":
        verify_readonly(home/"config.toml")
    target_node=uuid.uuid4().hex
    hub = subprocess.Popen([binary, "hub"], cwd=tmp, env=dict(
        FUNFLEET_TOKEN=token, FUNFLEET_RUNNERS=json.dumps({"test": node,"transfer":target_node})))
    runner = subprocess.Popen([binary, "runner", "start-sync", tmp], cwd=tmp, env=env)
    try:
        machine = wait_for(lambda: api("fleet")["machines"])[0]
        if acp_agent:
            assert acp_agent in machine["agents"],machine
            root=str(uuid.uuid4())
            turns=[("prompt-turn-one","ack-turn-one"),("prompt-turn-two","history-ok")]
            if acp_agent=="copilot":
                turns.append(("copilot-interactive-again","interactive-ok"))
            for prompt,expected in turns:
                task=dict(id=root,machine="test",agent=acp_agent,prompt=prompt)
                if acp_agent=="kimi" and prompt=="prompt-turn-one":
                    task.update(prompt=prompt+" native-image-required",files=[
                        dict(name="note.txt",mime="text/plain",data="Zml4dHVyZS1ub3Rl"),
                        dict(name="dot.png",mime="image/png",data=sample_png())])
                if acp_agent=="cursor":
                    task["model"]="auto"
                if acp_agent=="copilot":
                    task["model"]="loopback/claude-sonnet-4-6"
                if prompt!="prompt-turn-one":
                    task.update(id=str(uuid.uuid4()),thread=root)
                api("sessions",task)
                result=wait_for(lambda:next((s for s in api("fleet")["sessions"]
                    if s["id"]==task["id"] and s["state"] not in ("queued","running")),None))
                if acp_agent=="cursor":
                    assert result["state"]=="failed" and not result["resumable"],result
                    assert any(word in result["output"].lower() for word in ("auth","log in","login","sign in","api key")),result
                    print("Cursor refused unauthenticated session",flush=True)
                    break
                assert result["state"]=="done" and result["resumable"] and result["output"]==expected,result
                print(acp_agent,prompt,expected,flush=True)
                if acp_agent=="copilot" and prompt!="copilot-interactive-again":
                    if prompt=="prompt-turn-two":
                        assert claude_plan_observed.is_set(), "Copilot did not send plan mode instructions"
                    route=f"/api/sessions/{root}/copilot-agent-mode"
                    mode="plan" if prompt=="prompt-turn-one" else "fleet"
                    assert api(route,dict(mode=mode))["ok"]
                    saved=api(f"/api/sessions/{root}")["session"]
                    expected_mode="plan" if mode=="plan" else "interactive"
                    assert saved["copilotAgentMode"]==expected_mode and "permissionMode" not in saved
                    assert api("fleet")["sessions"][0]["copilotAgentMode"]==expected_mode
                    for invalid,value in [(route,"autopilot"),(route,"default"),(f"/api/sessions/{root}/permission-mode","plan")]:
                        try:
                            api(invalid,dict(mode=value))
                            raise AssertionError("unexpected Copilot mode accepted")
                        except urllib.error.HTTPError as exc:
                            assert exc.code==400
            if acp_agent in ("dsh","kimi","grok","copilot","antigravity"):
                defaults_url=f"/api/sessions/{root}"
                field,route=("modelReasoningEffort","model-reasoning-effort") if acp_agent=="dsh" else ("effort","effort")
                alias='["deepseek","test"]' if acp_agent=="dsh" else "fixture"
                assert api(defaults_url+"/model",dict(model=alias))["ok"]
                assert api(defaults_url+"/"+route,{field:"medium"})["ok"]
                saved=api(defaults_url)["session"]
                assert saved[field]=="medium" and saved["model"]==alias
                wrong="effort" if field=="modelReasoningEffort" else "modelReasoningEffort"
                assert saved.get(wrong) is None
                try:
                    api(defaults_url+("/effort" if wrong=="effort" else "/model-reasoning-effort"),{wrong:"high"})
                    raise AssertionError("accepted mismatched effort field")
                except urllib.error.HTTPError as exc:
                    assert exc.code==400
                assert api(defaults_url+"/"+route,{field:None})["ok"]
                assert api(defaults_url+"/model",dict(model=None))["ok"]
                assert api(defaults_url)["session"].get(field) is None
            if acp_agent=="copilot":
                catalog=api("/api/machines/test/copilot-models?cwd=default")
                assert catalog["success"] and catalog["availableModels"]
                assert all(set(m)=={"modelId"} for m in catalog["availableModels"])
                assert catalog["availableModels"]==[{"modelId":"loopback/claude-sonnet-4-6"}]
                assert api(f"/api/sessions/{root}/copilot-models")==catalog
                print("Copilot model IDs verified",len(catalog["availableModels"]),flush=True)
            if acp_agent=="dsh":
                catalog=api("/api/machines/test/dsh-models")
                assert catalog["success"] and catalog["availableModels"]
                assert all(set(m)=={"modelId"} and isinstance(m["modelId"],str) for m in catalog["availableModels"])
                assert api(f"/api/sessions/{root}/dsh-models")==catalog
                print("DSH model IDs verified",len(catalog["availableModels"]),flush=True)
            if acp_agent=="kimi":
                usage=api("/api/machines/test/usage-query/query",dict(agent="kimi",force=True))
                assert usage["status"]=="success" and usage["templateId"]=="kimi-coding-plan"
                assert usage["fiveHour"]==dict(usedPercent=25,resetsAt=1893456000000)
                assert usage["sevenDay"]==dict(usedPercent=75,resetsAt=None)
                quotas=api("/api/machines/test/agent-quotas")
                assert "quota-fixture" not in str((quotas,usage)) and quotas["fetchedAt"]==usage["queriedAt"]
                prefix="/api/machines/test/usage-query/"
                settings=api(prefix+"settings?agent=kimi")
                assert settings["enabled"] and settings["credentials"]["apiKey"]["configured"]
                assert "quota-fixture" not in str(settings)
                template=settings["template"]
                request=dict(agent="kimi",template=template)
                unsafe=dict(template,request=dict(template["request"],url="https://example.invalid"))
                try:
                    api(prefix+"test",dict(request,template=unsafe))
                    raise AssertionError("accepted modified endpoint")
                except urllib.error.HTTPError as exc:
                    assert exc.code==400
                update=dict(request,templateId=template["id"],enabled=False)
                assert not api(prefix+"settings",update,"PUT")["enabled"]
                assert not api(prefix+"settings?agent=kimi")["enabled"]
                assert all(a["agent"]!="kimi" for a in api("/api/machines/test/agent-quotas?refresh=true")["accounts"])
                try:
                    api(prefix+"query",dict(agent="kimi",force=True))
                    raise AssertionError("forced disabled template")
                except urllib.error.HTTPError as exc:
                    assert exc.code==409
                assert api(prefix+"settings",dict(update,enabled=True),"PUT")["enabled"]
                assert api(prefix+"test",request)["fiveHour"]==usage["fiveHour"]
                print("Kimi Coding windows verified",flush=True)
            if acp_agent in ("kimi","grok"):
                catalog=api(f"/api/machines/test/{acp_agent}-models?cwd=default")
                assert catalog["success"] and {"modelId":"fixture"} in catalog["availableModels"]
                assert all(set(m)=={"modelId"} for m in catalog["availableModels"])
                assert api(f"/api/sessions/{root}/{acp_agent}-models")==catalog
                print(acp_agent,"provider aliases verified",flush=True)
            if acp_agent=="antigravity":
                catalog=api("/api/machines/test/agy-models?refresh=true")
                assert catalog["success"] and catalog["availableModels"]
                assert all(set(m)=={"modelId"} for m in catalog["availableModels"])
                assert api("/api/machines/test/agy-models")==catalog
                print("Antigravity model IDs verified",len(catalog["availableModels"]),flush=True)
                verify_form(acp_agent,"native-agy-form")
            for path in (".agents/skills/shared/SKILL.md",".grok/skills/grok/SKILL.md",
                         ".grok/commands/test.md",".github/skills/github/SKILL.md",
                         ".copilot/skills/copilot/SKILL.md",".github/prompts/issue.prompt.md",
                         "_agents/skills/agy/SKILL.md",".dsh/skills/deep/SKILL.md"):
                entry=repo/path
                entry.parent.mkdir(parents=True,exist_ok=True)
                entry.write_text("project body not sent")
            for path in (".grok/skills/mine/SKILL.md",".agents/commands/private.md",
                         ".copilot/skills/mine/SKILL.md",".dsh/skills/mine/SKILL.md",
                         ".gemini/antigravity-cli/skills/mine/SKILL.md"):
                entry=Path(tmp)/path
                entry.parent.mkdir(parents=True,exist_ok=True)
                entry.write_text("user body not sent")
            (repo/".agents/skills/link").symlink_to(repo/".agents/skills/shared")
            expected={"grok":["$grok","$mine","/private","/test"],
                      "dsh":["$deep","$mine"],"antigravity":["$agy","$mine"],
                      "copilot":["$copilot","$github","$mine","/issue"]}.get(acp_agent,[])
            choices=api("machines/test/project",dict(action="suggestions",workspace="docs",agent=acp_agent))
            assert choices["success"] and choices["output"].split("\0")==sorted(["$shared",*expected]),choices
            raise SystemExit(0)
        if os.environ.get("FUNFLEET_TEST_PERMISSIONS")=="1":
            verify_opencode_tools(repo,env)
            verify_permissions(repo)
            verify_form("opencode","native-opencode-form")
            raise SystemExit(0)
        for view, expected in [
            (dict(action="status"), "M example.txt"),
            (dict(action="diff"), "+changed text"),
            (dict(action="files"), "example.txt"),
            (dict(action="show",path="example.txt"), "first version"),
            (dict(action="search",query="first"), "example.txt:1:first version"),
        ]:
            answer = api("machines/test/project", view)
            assert answer["success"] and expected in answer["output"], answer
        try:
            api("machines/test/project", dict(action="show",path="../secret"))
            raise AssertionError("accepted traversal")
        except urllib.error.HTTPError as exc:
            assert exc.code == 400
        answer=api("machines/test/project",dict(action="references",workspace="docs"))
        assert answer["success"] and set(answer["output"].split("\0"))=={"file with spaces.md",".gitignore",""},answer
        browse="/api/machines/test/list-directory"
        visible=dict(name="file with spaces.md",type="file")
        assert api(browse,dict(path="docs"))==dict(success=True,entries=[visible])
        assert api(browse,dict(path="docs/",includeHidden=True))["entries"]==[dict(name=".gitignore",type="file"),visible]
        for invalid in ("docs/../default","/tmp","unregistered","docs//child"):
            try:
                api(browse,dict(path=invalid))
                raise AssertionError("machine directory escaped registered workspace")
            except urllib.error.HTTPError as exc:
                assert exc.code==400
        try:
            api("machines/test/project",dict(action="references",workspace="../docs"))
            raise AssertionError("unknown workspace")
        except urllib.error.HTTPError as exc:
            assert exc.code==400
        for invalid in ("../../outside",".git","-bad/path","work tree"):
            try:
                api("sessions",dict(id=str(uuid.uuid4()),agent="codex",machine="test",worktreeName=invalid,prompt="invalid"))
                raise AssertionError("unsafe worktree name")
            except urllib.error.HTTPError as exc:
                assert exc.code==400
        for path in (".agents/skills/format/SKILL.md",".claude/commands/build.md",".claude/commands/no space.md",
                     ".claude/commands/.hidden/no.md",".claude/commands/qa/test.md",
                     ".claude/commands/a:b.md",".claude/commands/review/pr/start.md"):
            file=repo/path
            file.parent.mkdir(parents=True,exist_ok=True)
            file.write_text("not sent")
        assert dict(name="qa",type="directory") in api(browse,dict(path="docs/.claude/commands/"))["entries"]
        assert not api(browse,dict(path="docs/.git"))["success"]
        (repo/".claude/commands/build.md").write_text('---\ndescription: "Build project"\n---\nprivate body')
        (repo/".claude/commands/qa/test.md").write_text('---\ndescription: incomplete')
        (repo/".claude/commands/link.md").symlink_to(tracked)
        exists="/api/machines/test/paths/exists"
        deleted=repo/"deleted.md"
        deleted.touch()
        subprocess.run(["git","add","deleted.md"],cwd=repo,check=True)
        deleted.unlink()
        paths={"docs":True,"docs/.claude/":True,"docs/file with spaces.md":True,
               "docs/private.txt":False,"docs/.claude/commands/link.md":False,
               "docs/deleted.md":False,"unknown":False,"docs/.git/config":False,
               "docs/file with spaces.md/":False,"default/example.txt":True}
        assert api(exists,dict(paths=list(paths)))==dict(exists=paths,outsideWorkspaceRoots=["unknown"])
        subprocess.run(["git","update-index","--force-remove","deleted.md"],cwd=repo,check=True)
        assert api(exists,dict(paths=[]))==dict(exists={})
        assert api(exists,dict(paths=[" docs ","docs","  "]))["exists"]=={"docs":True}
        for invalid in ([""],["docs/../default"],["/tmp"],["docs"]*1001):
            try:
                api(exists,dict(paths=invalid))
                raise AssertionError("invalid path batch accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code==400
        for path in (".codex/skills/private-skill/SKILL.md",".agents/skills/format/SKILL.md",
                     ".claude/commands/personal/check.md",".claude/skills/review/SKILL.md"):
            file=Path(tmp)/path
            file.parent.mkdir(parents=True,exist_ok=True)
            file.write_text("private contents")
        (Path(tmp)/".claude/commands/linked").symlink_to(repo/".claude/commands")
        (home/"skills/link").symlink_to(home/"skills/private-skill")
        for name,choice in [("codex","$format\0$private-skill"),("claude","/build\0/format\0/personal:check\0/qa:test\0/review\0/review:pr:start")]:
            choices=api("machines/test/project",dict(action="suggestions",workspace="docs",agent=name))
            assert choices["success"] and choices["output"]==choice,choices
        assert choices["descriptions"]=={"/build":"Build project"} and "private body" not in json.dumps(choices)
        plugins=Path(tmp)/".claude/plugins"
        for version in ("old","new"):
            command=plugins/"cache"/"market"/"tools"/version/"commands"/(version+".md")
            command.parent.mkdir(parents=True)
            command.write_text("not sent")
        index=plugins/"installed_plugins.json"
        index.write_text(json.dumps(dict(plugins={
            "tools@market":[dict(installPath=str(plugins/"cache"/"market"/"tools"/version),
                                 lastUpdated=f"2026-01-0{day}T00:00:00Z") for day,version in [(2,"new"),(1,"old")]],
            **{key:[dict(installPath=str(command.parents[1]))] for key in
               ("@team/tools@market","@../tools@market","@team/bad/tools@market","@/tools@market")},
            "outside@market":[dict(installPath=str(repo/".claude"))]})))
        commands=api("machines/test/project",dict(action="suggestions",workspace="docs",agent="claude"))
        assert commands["output"]=="/@team/tools:new\0"+choice+"\0/tools:new",commands
        plugin_manifest=index.read_bytes()
        index.unlink()
        (repo/".claude/commands/build.md").write_text("---\ndescription: Build project\n---\ncommand-body-marker $ARGUMENTS\n")
        (repo/".agents/skills/format/SKILL.md").write_text("---\nname: format\ndescription: Format sources\n---\nskill-body-marker\n")
        failures=[]
        (Path(tmp)/".claude.json").write_text(json.dumps(dict(projects={str(repo):dict(hasTrustDialogAccepted=True)})))
        with (home/"config.toml").open("a") as config_file:
            config_file.write(f'\n[projects."{repo}"]\ntrust_level = "trusted"\n')
        assert not api("/api/hub-settings")["translationAvailable"]
        try:
            api("/api/hub-settings",dict(translateInputByDefault=True),"PUT")
            raise AssertionError("translation enabled without a provider")
        except urllib.error.HTTPError as exc:
            assert exc.code==400
        for summary_agent,enabled in [("claude",True),("pi",False),("pi",True),("claude",False)]:
            settings=api("/api/hub-settings",dict(sessionSummaryContract=summary_agent=="claude" and enabled,
                piSummaryContract=summary_agent=="pi" and enabled,sessionSummaryInChat=enabled),"PUT")
            assert settings["sessionSummaryContract"]==(summary_agent=="claude" and enabled)
            assert settings["piSummaryContract"]==(summary_agent=="pi" and enabled)
            summary_id=str(uuid.uuid4())
            api("sessions",dict(id=summary_id,agent=summary_agent,machine="test",workspace="docs",prompt="native-summary-request"))
            def summary_reply():
                row=api("fleet?thread="+summary_id)["messages"][0]
                return row if row["state"] in ("done","failed") else None
            msg=wait_for(summary_reply)
            assert msg["state"]=="done" and msg["prompt"]=="native-summary-request",msg
            if enabled:
                assert msg.get("chatSummary")=="fixture summary" and msg["chatOutput"]=="answer",msg
            else:
                assert msg["output"]=="no request" and "chatSummary" not in msg,msg
        for flavor,prompt,expected in [("claude","/build native-command-arg","command expanded"),
                                       ("codex","$format native-skill-arg","skill expanded")]:
            selection=str(uuid.uuid4())
            api("sessions",dict(id=selection,agent=flavor,machine="test",workspace="docs",prompt=prompt))
            def selection_result():
                row=api("fleet?thread="+selection)["messages"][0]
                return row if row["state"] in ("done","failed") else None
            row=wait_for(selection_result)
            print("Native selection",flavor,row["state"],row["output"][:100],flush=True)
            if row["state"]!="done" or row["output"]!=expected:
                failures.append((flavor,expected,row["state"],row["output"][:100]))
        (repo/".agents/skills/format/SKILL.md").write_text("not sent")
        peer=json.loads(subprocess.check_output([binary,"spawn-peer","--machine","test","--agent","codex",
            "--name","isolated CLI","--session-type","worktree","--dir","default","prompt-turn-one"],
            cwd=tmp,env={"FUNFLEET_TOKEN":token},timeout=10))["thread"]
        isolated=wait_for(lambda: next((s for s in api("fleet")["sessions"]
            if s["thread"]==peer and s["state"] not in ("queued","running")), None))
        assert isolated["state"]=="done" and isolated["output"]=="ack-turn-one",isolated
        assert isolated["worktree"]=="peer-"+peer.replace("-","")
        assert (Path(pool)/isolated["worktree"]/"example.txt").read_text()=="first version\n"
        assert tracked.read_text()=="changed text\n"
        assert api(f"fleet?thread={peer}&q=absent")["worktree"] == isolated["worktree"]
        git=f"/api/sessions/{peer}/git-"
        checkout=Path(pool)/isolated["worktree"]
        assert api(git+"diff-numstat")["stdout"]==""
        (checkout/"example.txt").write_text("index version\n")
        subprocess.run(["git","add","example.txt"],cwd=checkout,check=True)
        (checkout/"example.txt").write_text("local version\n")
        status=api(git+"status")
        assert status["success"] and "# branch.head " in status["stdout"] and "1 MM " in status["stdout"],status
        for staged,expected in [("true","+index version"),("false","+local version")]:
            assert api(git+"diff-numstat?staged="+staged)["stdout"]=="1\t1\texample.txt\n"
            patch=api(git+"diff-file?path=example.txt&staged="+staged)
            assert patch["exitCode"]==0 and expected in patch["stdout"] and "changed text" not in patch["stdout"],patch
        assert api(git+"diff-file?path=*")["stdout"]==""
        for suffix in ("diff-file","diff-file?path=../example.txt","diff-file?path=%2Fetc%2Fpasswd","diff-numstat?staged=1"):
            try:
                api(git+suffix)
                raise AssertionError(suffix)
            except urllib.error.HTTPError as exc:
                assert exc.code==400
        subprocess.run(["git","restore","--source=HEAD","--staged","--worktree","--","example.txt"],cwd=checkout,check=True)
        skill = Path(pool)/isolated["worktree"]/".agents/skills/isolated/SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("not sent")
        assert api(f"/api/sessions/{peer}/skills") == dict(success=True, skills=[dict(name="format"),dict(name="isolated"),dict(name="private-skill")])
        read=f"/api/sessions/{peer}/file?path="
        assert api(read+"example.txt")==dict(success=True,size=14,content=base64.b64encode(b"first version\n").decode())
        assert api(read+"example.txt&maxBytes=13")["reason"]=="too-large"
        assert api(f"/api/sessions/{selection}/file?path=private.txt")["reason"]=="not-found"
        assert api(f"/api/sessions/{selection}/file?path=.claude/commands/link.md")["reason"]=="access-denied"
        assert api(read+".git/config")["reason"]=="not-found"
        sample=checkout/"sample.bin"
        sample.write_bytes(bytes(range(256)))
        assert base64.b64decode(api(read+"sample.bin")["content"])==sample.read_bytes()
        os.link(sample,checkout/"alias.bin")
        assert api(read+"alias.bin")["reason"]=="not-regular-file"
        (checkout/"alias.bin").unlink()
        sample.unlink()
        listing=f"/api/sessions/{peer}/directory"
        assert dict(name=".agents",type="directory") in api(listing)["entries"]
        assert api(listing+"?path=.agents/skills/")==dict(success=True,entries=[dict(name="isolated",type="directory")])
        assert api(listing+"?path=.agents/skills/isolated")==dict(success=True,entries=[dict(name="SKILL.md",type="file")])
        assert not api(listing+"?path=.git")["success"]
        search=f"/api/sessions/{peer}/files?"
        assert api(search+"query=ExPlT&limit=1")==dict(success=True,files=[
            dict(fileName="example.txt",filePath="",fullPath="example.txt",fileType="file")])
        directory=".agents/skills/isolated"
        expected=dict(success=True,pathSearch=True,files=[
            dict(fileName="SKILL.md",filePath=directory,fullPath=directory+"/SKILL.md",fileType="file")])
        assert api(search+"query=.agents/")==api(search+"query="+directory+"/SKILL.md")==expected
        assert api(search+"query=../example.txt")["files"]==[]
        assert api(f"/api/sessions/{selection}/files?query=private.txt")["files"]==[]
        for limit in (0,501):
            try:
                api(search+"limit="+str(limit))
                raise AssertionError(limit)
            except urllib.error.HTTPError as exc:
                assert exc.code==400
        query = dict(action="references", workspace="default", worktree=isolated["worktree"])
        files = api("machines/test/project",query)
        assert files["success"] and set(files["output"].split("\0")) >= {"example.txt",".agents/skills/isolated/SKILL.md"} and ".agents/skills/format/SKILL.md" not in files["output"],files
        for invalid in [dict(query,workspace="docs"),dict(query,worktree="unregistered"),dict(query,worktree="../outside")]:
            try:
                api("machines/test/project",invalid)
                raise AssertionError("unregistered worktree accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code==400
        branch=dict(requestId=str(uuid.uuid4()),agent="codex",workspace="current",instruction="use current tree")
        route=f"/api/sessions/{peer}/branch"
        child=api(route,branch)["sessionId"]
        assert api(route,branch)["sessionId"]==child
        inherited=wait_for(lambda:next((s for s in api("fleet")["sessions"]
            if s["thread"]==child and s["state"] not in ("queued","running")),None))
        assert inherited["worktree"]==isolated["worktree"] and inherited["state"]=="done",inherited
        assert inherited["output"]=="ack-turn-one" and skill.read_text()=="not sent",inherited
        assert api(f"/api/sessions/{child}/skills")==api(f"/api/sessions/{peer}/skills")
        print("Portable branch reused the verified Git checkout",flush=True)
        verify_desktop(tmp, env)
        verify_opencode(tmp, env)
        for mode in ["kimi","opencode","codex", "claude", "pi","app-server","claude-control"]:
            agent=mode
            if mode=="app-server":
                runner.terminate()
                runner.wait(timeout=10)
                runner=subprocess.Popen([binary,"runner","start-sync",tmp],cwd=tmp,
                    env=dict(env,FUNFLEET_AGENT_QUOTAS="1",FUNFLEET_PEERS="1",FUNFLEET_CLAUDE_MCP="1",FUNFLEET_CODEX_APP_SERVER="1",FUNFLEET_CLAUDE_CONTROL="1",FUNFLEET_ACP="[]"))
                agent="codex"
                wait_for(lambda: api("fleet")["machines"][0]["codexModels"] is not None)
                ids=api("fleet")["machines"][0]["codexModels"]
                if ids:
                    catalog=api("/api/machines/test/codex-models")
                    assert catalog["success"] and [m["id"] for m in catalog["models"]]==ids
                print("Codex catalog count",len(ids),flush=True)
                claude_route="/api/machines/test/claude-models"
                catalog=api(claude_route)
                assert catalog["success"] and catalog["availableModels"]
                assert all(m["value"] and set(m)<={"value","displayName","effortLevels"} for m in catalog["availableModels"])
                assert api(claude_route)==catalog
                print("Claude model count",len(catalog["availableModels"]),flush=True)
                route="/api/machines/test/agent-quotas"
                quotas=api(route+"?refresh=true")
                assert "fixture" not in str(quotas) and url not in str(quotas)
                accounts=quotas["accounts"]
                assert [a["agent"] for a in accounts]==["codex","claude"]
                print("Loopback quota status", [a["status"] for a in accounts],flush=True)
                for account in accounts:
                    assert account["status"] in ("error","unavailable","custom_provider","unauthenticated")
                    assert not account["buckets"]
                assert api(route)==quotas
            if mode=="claude-control":
                agent="claude"
            assert agent in machine["agents"], machine
            root = str(uuid.uuid4())
            for prompt, expected in [("prompt-turn-one", "ack-turn-one"), ("prompt-turn-two", "history-ok")]:
                task = dict(agent=agent, machine="test", prompt=prompt, id=root)
                if agent == "codex" and prompt == "prompt-turn-one":
                    marker = uuid.uuid4().hex
                    task["prompt"] += " " + marker
                    model.codex_followup = None
                if mode=="claude":
                    task.update(workspace="docs")
                if mode=="codex" and expected=="ack-turn-one":
                    task.update(worktreeName="isolated")
                if mode=="app-server" and expected=="ack-turn-one":
                    plan_observed.clear()
                    task.update(fast=True,planMode=True)
                if expected == "ack-turn-one" and agent in ("codex", "claude", "pi"):
                    task["files"] = [
                        dict(name="note.txt",mime="text/plain",data="Zml4dHVyZS1ub3Rl"),
                        dict(name="dot.png",mime="image/png",data=sample_png()),
                    ]
                if expected == "history-ok":
                    task.update(thread=root, id=str(uuid.uuid4()))
                    if agent not in ("kimi","opencode"):
                        task.update(model="gpt-5.4" if agent == "codex" else "claude-sonnet-4-6", effort="xhigh" if agent=="codex" else "medium")
                    xhigh_observed.clear()
                if agent=="pi" and expected=="history-ok":
                    for path in ("machines/test","sessions/"+root):
                        catalog=api("/api/"+path+"/pi-models")
                        choices=catalog["availableModels"]
                        assert catalog["success"] and any(m["provider"]=="anthropic" and m["modelId"]=="claude-sonnet-4-6" for m in choices)
                        assert all(set(m)<={"provider","modelId","reasoning","contextWindow","thinkingLevelMap","supportedReasoningEfforts"} for m in choices)
                    task["model"]="anthropic/claude-sonnet-4-6"
                    entry=next(m for m in choices if m["provider"]+"/"+m["modelId"]==task["model"])
                    assert "medium" in entry["supportedReasoningEfforts"]
                    for level in ("max","xhigh"):
                        assert (level in entry["supportedReasoningEfforts"]) == (entry.get("thinkingLevelMap",{}).get(level) is not None)
                    pi_route=f"/api/sessions/{root}"
                    pi_choice=dict(provider="anthropic",modelId="claude-sonnet-4-6")
                    for patch in [dict(model=pi_choice,effort="medium"),dict(model=dict(pi_choice,provider="../bad"))]:
                        try:
                            api(pi_route+"/model",patch)
                            raise AssertionError("invalid Pi model patch accepted")
                        except urllib.error.HTTPError as exc:
                            assert exc.code==400
                    assert api(pi_route+"/model",dict(model=pi_choice))["ok"]
                    assert api(pi_route+"/effort",dict(effort=task.pop("effort")))["ok"]
                    assert api("fleet?exact="+root)["sessions"][0]["sessionDefaults"]==dict(model=task.pop("model"),effort="medium")
                    assert api(pi_route)["session"]["effort"]=="medium"
                if agent=="claude" and expected=="history-ok":
                    claude_plan_observed.clear()
                    config_route=f"/api/sessions/{root}/permission-mode"
                    assert api(config_route,dict(mode="plan"))["ok"]
                if mode=="app-server" and expected=="history-ok":
                    plan_observed.clear()
                    attachment_source=root
                    assert api(f"/api/sessions/{root}/service-tier",dict(serviceTier="standard"))["ok"]
                    config_route=f"/api/sessions/{root}/collaboration-mode"
                    assert api(config_route,dict(mode="plan"))["ok"]
                    assert api("/api/sessions/"+root)["session"]["collaborationMode"]=="plan"
                api("sessions", task)
                result = wait_for(lambda: next((s for s in api("fleet")["sessions"]
                    if s["id"] == task["id"] and s["state"] not in ("queued", "running")), None))
                print(mode, prompt, result["state"], flush=True)
                if agent == "kimi":
                    # Kimi ACP requires an interactive account even for custom providers.
                    assert result["state"] == "failed" and result["output"] == "Authentication required", result
                    assert not result["resumable"]
                    break
                if result["state"] != "done" or result["output"] != expected or not result["resumable"]:
                    failures.append(result)
                    break
                if mode=="app-server" and expected=="ack-turn-one":
                    assert plan_observed.is_set(), "missing plan instructions on Responses request"
                if mode=="app-server" and expected=="history-ok":
                    assert result["collaborationMode"]=="plan" and plan_observed.is_set()
                    assert api(config_route,dict(mode="default"))["ok"]
                    assert api("fleet?exact="+root)["sessions"][0]["collaborationMode"]=="default"
                if agent=="claude" and expected=="history-ok":
                    assert result["permissionMode"]=="plan" and claude_plan_observed.is_set(),mode
                    assert api(config_route,dict(mode="default"))["ok"]
                    assert api("/api/sessions/"+root)["session"]["permissionMode"]=="default"
                if agent=="codex" and expected=="history-ok":
                    assert xhigh_observed.is_set(), "missing xhigh effort on Responses request"
                    followup = model.codex_followup
                    assert followup["model"] == task["model"], mode
                    assert any(item.get("role") == "user" and marker in str(item["content"])
                               for item in followup["input"]), (mode, "missing first-turn marker")
                    assert any(item.get("role") == "assistant" and "ack-turn-one" in str(item["content"])
                               for item in followup["input"]), (mode, "missing first-turn answer")
                if mode=="claude" and expected=="ack-turn-one":
                    assert api(f"/api/sessions/{root}/skills")==dict(success=True,skills=[dict(name="format"),dict(name="review")])
                    index.write_bytes(plugin_manifest)
                    commands=api(f"/api/sessions/{root}/slash-commands")
                    assert [c for c in commands["commands"] if c["source"]=="plugin"]==[
                        dict(name=name+":new",source="plugin",pluginName=name) for name in ("@team/tools","tools")],commands
                    index.unlink()
                    commands=api(f"/api/sessions/{root}/slash-commands")
                    assert commands["commands"][0].pop("description")=="Build project"
                    assert commands==dict(success=True,commands=[dict(name=name,source=source) for name,source in [
                        ("build","project"),("format","project"),("personal:check","user"),("qa:test","project"),
                        ("review","user"),("review:pr:start","project")]]),commands
                if mode=="codex":
                    worktree=Path(pool)/result["worktree"]
                    assert worktree.name=="isolated-"+root.replace("-","")
                    assert (worktree/"example.txt").read_text()=="first version\n"
                    assert tracked.read_text()=="changed text\n"
                    branch=subprocess.check_output(["git","branch","--show-current"],cwd=worktree,text=True).strip()
                    assert branch=="funfleet-"+worktree.name
                if agent in ("codex","claude","pi","opencode"):
                    usage = api("fleet?thread="+root)["messages"][0]["usage"]
                    print(mode, "usage", usage, flush=True)
                    if usage.get("generationMs") is None:
                        failures.append((mode,"missing generation duration",usage))
                    if mode=="claude-control" and not usage.get("contextWindow"):
                        failures.append((agent,"missing context window",usage))
                    if not usage or usage["outputTokens"] != 1 or usage["inputTokens"] != 10:
                        failures.append((agent, "missing usage", usage))
        assert not failures, failures
        source=str(uuid.uuid4())
        api("sessions",dict(id=source,machine="test",agent="codex",prompt="native-fork-source"))
        wait_for(lambda: api("fleet?thread="+source)["messages"][0]["state"]=="done")
        for path,body,code in [
            ("machines/test/project",dict(action="forksnapshot",workspace="default",native=source,turn=str(uuid.uuid4())),403),
            (f"/api/sessions/{source}/fork",dict(latestCompleted=False),400),
            (f"/api/sessions/{root}/fork",dict(latestCompleted=True),409),
        ]:
            try:
                api(path,body)
                raise AssertionError("invalid fork accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code==code,(path,exc.code)
        assert api("fleet?thread="+source)["messages"][0]["canForkLatest"]
        assert "canForkLatest" not in api("fleet?thread="+root)["messages"][0]
        route=f"/api/sessions/{source}/fork"
        preview=api(route+"-preview",dict(intent="current"))
        assert preview["mode"]=="latestCompleted" and preview["counts"]==dict(kept=2,excluded=0)
        assert [row["id"] for row in preview["keptTail"]]==[source,"reply:"+source] and not preview["excluded"]
        boundary=preview["boundary"]
        assert boundary["tailSeq"]==preview["keptTail"][-1]["seq"]
        assert boundary["nativeTurnId"]
        for changed in [dict(nativeTurnId=str(uuid.uuid4())),dict(epoch=boundary["epoch"]+1),dict(tailSeq=1),dict(sourceActive=True)]:
            try:
                api(route,dict(latestCompleted=True,boundary=dict(boundary,**changed)))
                raise AssertionError("moved boundary accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code==409 and json.load(exc)["code"]=="boundary_moved"
        child=api(route,dict(latestCompleted=True,boundary=boundary))["sessionId"]
        assert child!=source and api("/api/sessions/"+child)["session"]["metadata"]["forkedFrom"]==source
        assert api("fleet?thread="+child)["messages"][0]["output"]=="ack-turn-one"
        api("sessions",dict(id=str(uuid.uuid4()),thread=child,machine="test",agent="codex",prompt="prompt-turn-two"))
        wait_for(lambda: api("fleet?thread="+child)["messages"][0]["state"]=="done")
        assert api("fleet?thread="+child)["messages"][0]["output"]=="history-ok"
        assert len(api("fleet?thread="+source)["messages"])==1
        nested_route=f"/api/sessions/{child}/fork"
        last=api("fleet?thread="+child)["messages"][0]
        assert last["canForkBefore"]
        nested_preview=api(nested_route+"-preview",dict(intent="message",messageId=last["id"]))
        nested=api(nested_route,dict(messageId=last["id"],boundary=nested_preview["boundary"]))["sessionId"]
        assert len(api("fleet?thread="+nested)["messages"])==1
        api("sessions",dict(id=str(uuid.uuid4()),thread=nested,machine="test",agent="codex",prompt="prompt-turn-two"))
        wait_for(lambda: api("fleet?thread="+nested)["messages"][0]["state"] in ("done","failed"))
        assert api("fleet?thread="+nested)["messages"][0]["output"]=="history-ok"
        local=str(uuid.uuid4())
        api(f"/api/sessions/{source}/messages",dict(localId=local,text="omit-on-fork"))
        wait_for(lambda: api("fleet?thread="+source)["messages"][0]["state"]=="done")
        latest=api("fleet?thread="+source)["messages"][0]
        assert latest["canForkBefore"] and latest["canRewind"]
        direct=api(route+"-preview",dict(intent="message",messageId=latest["id"]))
        assert direct["boundary"]["messageId"]==latest["id"]
        prior=api(route+"-preview",dict(intent="message",messageLocalId=local))
        assert direct["keptTail"]==prior["keptTail"]
        assert prior["mode"]=="message" and prior["counts"]==dict(kept=2,excluded=2)
        assert prior["excluded"][0]["localId"]==local and prior["keptTail"]==preview["keptTail"]
        for invalid in [dict(latestCompleted=True,boundary=boundary),dict(messageLocalId=local,boundary=boundary)]:
            try:
                api(route,invalid)
                raise AssertionError("stale native fork accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code==409 and json.load(exc)["code"]=="boundary_moved"
        earlier=api(route,dict(messageLocalId=local,boundary=prior["boundary"]))["sessionId"]
        assert len(api("fleet?thread="+earlier)["messages"])==1 and earlier!=child
        api("sessions",dict(id=str(uuid.uuid4()),thread=earlier,machine="test",agent="codex",prompt="prompt-turn-two"))
        wait_for(lambda: api("fleet?thread="+earlier)["messages"][0]["state"]=="done")
        assert api("fleet?thread="+earlier)["messages"][0]["output"]=="history-ok"
        undo=f"/api/sessions/{source}/rewind"
        for data,code in [(dict(messageLocalId=local),400),(dict(messageLocalId=local,boundary=prior["boundary"]),409)]:
            try:
                api(undo,data)
                raise AssertionError("unconfirmed rewind accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code==code,(undo,exc.code)
        preview=api(route+"-preview",dict(intent="rewind",messageLocalId=local))
        assert preview["mode"]=="rewind" and len(preview["excluded"])==2
        assert api(undo,dict(messageLocalId=local,boundary=preview["boundary"]))==dict(success=True)
        assert len(api("fleet?thread="+source)["messages"])==1
        archive=next(s["thread"] for s in api("fleet?archived=true")["sessions"] if s["metadata"]["forkedFrom"]==source)
        assert api("fleet?thread="+archive)["messages"][0]["prompt"]=="omit-on-fork"
        api(f"/api/sessions/{source}/messages",dict(localId=local,text="omit-on-fork"))
        assert len(api("fleet?thread="+source)["messages"])==1
        api("sessions",dict(id=str(uuid.uuid4()),thread=source,machine="test",agent="codex",prompt="prompt-turn-two"))
        wait_for(lambda: api("fleet?thread="+source)["messages"][0]["state"]=="done")
        assert api("fleet?thread="+source)["messages"][0]["output"]=="history-ok"
        handoff_source=source
        fork_usage=[api("fleet?thread="+thread)["messages"][0]["usage"] for thread in (child,nested,earlier,source)]
        print("Codex native fork continued separately",fork_usage,flush=True)
        active=peer_target
        api("sessions",dict(id=active,agent="codex",machine="test",prompt="native-peer-check"))
        wait_for(lambda: api("fleet?thread="+active)["messages"][0]["state"] in ("done","failed"))
        peer_result=api("fleet?thread="+active)["messages"][0]
        assert peer_observed.is_set() and peer_result["state"]=="done" and any("list_peers" in t["title"] for t in peer_result["tools"]),peer_result
        reader = str(uuid.uuid4())
        api("sessions",dict(id=reader,agent="codex",machine="test",parentSessionId=peer_target,
                            prompt=f'native-mention-check @{peer_target} @"example.txt"'))
        wait_for(lambda: api("fleet?thread="+reader)["messages"][0]["state"] in ("done","failed"))
        inspected = api("fleet?thread="+reader)["messages"][0]
        assert mention_observed.is_set() and inspected["state"]=="done", inspected
        assert any("inspect_peer" in t["title"] for t in inspected["tools"]), inspected
        writer = str(uuid.uuid4())
        api("sessions", dict(id=writer, agent="codex", machine="test", prompt="native-peer-write",
                             parentSessionId=peer_target, allowPeerWrites=True))
        wait_for(lambda: api("fleet?thread="+writer)["messages"][0]["state"] in ("done","failed"))
        result = api("fleet?thread="+writer)["messages"][0]
        assert ping_observed.is_set() and result["state"] == "done", result
        assert any("ping_peer" in t["title"] for t in result["tools"]), result
        def delivered():
            messages = api("fleet?thread="+peer_target)["messages"]
            if len(messages) == 2 and messages[0]["state"] in ("done", "failed"):
                return messages[0]
        delivery = wait_for(delivered)
        assert delivery["state"] == "done" and delivery["prompt"] == f"From: /sessions/{writer}\n\nfixture delivery", delivery
        print("Codex MCP authorized delivery resumed its parent", flush=True)
        sender=str(uuid.uuid4())
        api("sessions",dict(id=sender,agent="codex",machine="test",prompt="native-peer-spawn",allowPeerWrites=True))
        def replied():
            messages=api("fleet?thread="+sender)["messages"]
            return messages if len(messages)>=2 and messages[0]["state"] in ("done","failed") else None
        reply,original=wait_for(replied)
        assert spawn_observed.is_set() and original["state"]=="done" and any("spawn_peer" in t["title"] for t in original["tools"])
        assert reply["state"]=="done" and reply["sentFrom"]=="hapi-system" and "ack-turn-one" in reply["prompt"]
        child=reply["prompt"].split("/sessions/",1)[1].split()[0]
        assert str(uuid.UUID(child))==child
        spawned=api("fleet?exact="+child)["sessions"][0]
        assert spawned["metadata"]["groupLeaderId"]==sender
        assert (spawned["agent"],spawned["machine"],spawned["workspace"])==("codex","test","default")
        assert not api("/api/v2/writes?thread="+child)["tasks"]
        child_turn=api("fleet?thread="+child)["messages"][0]
        assert child_turn["prompt"]==f"## Parent\n[Parent](/sessions/{sender})\n\nfixture child request" and child_turn["state"]=="done",child_turn
        print("Codex MCP spawned a child and resumed on the Hub receipt",flush=True)
        active=str(uuid.uuid4())

        def current():
            return api("fleet?thread="+active)["messages"][0]
        api("sessions",dict(id=active,agent="claude",machine="test",prompt="claude-stream-start"))
        try:
            wait_for(lambda:current()["output"]=="ack-turn-one" or current()["state"]=="failed")
            assert current()["state"]=="running",current()
        finally:
            claude_complete.set()
        wait_for(lambda:current()["state"]!="running")
        assert current()["output"]=="ack-turn-one finished",current()
        print("Claude streamed text before completion",flush=True)
        active=str(uuid.uuid4())
        api("sessions",dict(id=active,agent="claude",machine="test",prompt="native-claude-peer"))
        wait_for(lambda:current()["state"] in ("done","failed"))
        claude_peer=current()
        assert claude_peer["output"]=="list observed" and claude_peer["state"]=="done",claude_peer
        assert any(t["title"].endswith("list_peers") and t["status"]=="completed" for t in claude_peer["tools"])
        print("Claude MCP group list returned to the model",flush=True)
        active=str(uuid.uuid4())
        api("sessions",dict(id=active,agent="codex",machine="test",prompt="native-steer-start"))
        try:
            wait_for(lambda: current()["output"]=="first segment" or current()["state"] in ("failed","done"))
            assert current()["state"]=="running" and current()["steerable"]
            terminal=subprocess.Popen([binary,"resume",active],cwd=tmp,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                env={"FUNFLEET_TOKEN":token,"FUNFLEET_RUNNER_TOKEN":node},text=True)
            try:
                wait_for(lambda:api("fleet?thread="+active)["terminalControlled"])
                try:
                    api("sessions/"+active+"/steer",dict(id=str(uuid.uuid4()),text="blocked instruction"))
                    raise AssertionError("remote steer while locally controlled")
                except urllib.error.HTTPError as error:
                    assert error.code==409
                assert api(f"/api/sessions/{active}/switch",{})["ok"]
                assert terminal.wait(timeout=10)==0
                assert "first segment" in terminal.stdout.read()
            finally:
                if terminal.poll() is None:
                    terminal.kill()
                    terminal.wait()
            assert not api("fleet?thread="+active)["terminalControlled"]
            api("sessions/"+active+"/steer",dict(id=str(uuid.uuid4()),text="native-steer-instruction"))
            wait_for(lambda: current()["steering"][0]["state"]!="pending")
            assert current()["steering"][0]["state"]=="accepted",current()
        finally:
            allow_completion.set()
        wait_for(lambda:current()["state"]!="running")
        assert current()["state"]=="done" and "steer observed" in current()["output"],current()
        print("app-server streamed text and applied live steering",flush=True)
        active=str(uuid.uuid4())
        api("sessions",dict(id=active,agent="claude",machine="test",prompt="native-claude-ask"))
        wait_for(lambda:api("fleet")["approvals"] or current()["state"] in ("done","failed"))
        pending=api("fleet")["approvals"]
        assert len(pending)==1 and pending[0]["question"]==1,current()
        assert json.loads(pending[0]["details"])["question"]=="Choose a color"
        local=subprocess.run([binary,"resume",active],cwd=tmp,
            env={"FUNFLEET_TOKEN":token,"FUNFLEET_RUNNER_TOKEN":node},
            input="/answer "+pending[0]["key"]+" Turquoise\n/exit\n",capture_output=True,text=True,timeout=12,check=True)
        assert "Choose a color" in local.stdout and not api("fleet?thread="+active)["terminalControlled"]
        wait_for(lambda:any(item["key"]!=pending[0]["key"] for item in api("fleet")["approvals"]) or current()["state"] in ("done","failed"))
        choice=api("fleet")["approvals"]
        assert len(choice)==1 and json.loads(choice[0]["details"])["multiSelect"] is True,current()
        api("sessions/"+active+"/decision",dict(key=choice[0]["key"],allow=True,answer="Oak, Slate"))
        wait_for(lambda:current()["state"] in ("done","failed"))
        assert current()["output"]=="reply observed",current()
        print("Claude forwarded the operator answer",flush=True)
        verify_form("codex","native-codex-form")
        before=set((home/"sessions").rglob("*.jsonl"))
        subprocess.run(["codex","exec","--sandbox","read-only","-"],cwd=tmp,
            env={k:v for k,v in env.items() if not k.startswith("FUNFLEET_")},
            input=b"native-codex-shared",capture_output=True,check=True,timeout=50)
        source,=[p for p in set((home/"sessions").rglob("*.jsonl"))-before if "native-codex-shared" in p.read_text()]
        (Path(pool)/"codex"/"text.jsonl").write_bytes(source.read_bytes())
        listing="/api/codex/sessions?machineId=test"
        row,=api(listing)["sessions"]
        assert row["file"]=="text.jsonl" and "hapiSessionId" not in row,row
        request=dict(machineId="test",sessionIds=[row["id"]]*2)
        route="/api/codex/sync-session"
        assert not api(route,dict(request,cwd="docs"))["success"]
        result=api(route,request)
        assert result["success"] and result["syncedCount"]==1 and result["sessionIds"]==[row["id"]],result
        active,=result["hapiSessionIds"]
        assert current()["output"].strip()=="ack-turn-one"
        assert api(listing)["sessions"][0]["hapiSessionId"]==active
        assert api(route,request)["results"][0]["action"]=="unchanged"
        assert "native-codex-shared" in row["lastUserMessage"],row
        parent_id,child_id=str(uuid.uuid4()),str(uuid.uuid4())
        def rollout_header(native,ordinal,**fields):
            return dict(type="session_meta",ordinal=ordinal,payload=dict(id=native,cwd=str(Path(tmp).resolve()),history_mode="paginated",**fields))
        def rollout_turn(n,text):
            return [dict(type="response_item",ordinal=n+i,payload=dict(type="message",role=role,content=text+role))
                    for i,role in enumerate(("user","assistant"))]
        def encode_rollout(rows):
            return "".join(json.dumps(record,ensure_ascii=False)+"\n" for record in rows).encode()
        parent=encode_rollout([rollout_header(parent_id,0),*rollout_turn(1,"共享")])
        (Path(pool)/"codex"/"parent.jsonl").write_bytes(parent+encode_rollout(rollout_turn(3,"excluded")))
        child=Path(pool)/"codex"/"child.jsonl"
        for offset in (len(parent)-1,len(parent)):
            boundary=dict(thread_id=parent_id,end_byte_offset=offset,end_ordinal_exclusive=3)
            child.write_bytes(encode_rollout([rollout_header(child_id,3,forked_from_id=parent_id,history_base=boundary),*rollout_turn(4,"child")]))
            assert any(item["id"]==child_id for item in api(listing)["sessions"])==(offset==len(parent))
        for action in ("created","unchanged"):
            synced,=api(route,dict(sessionIds=[child_id]))["results"]
            assert synced["action"]==action,synced
        messages=api("fleet?thread="+synced["hapiSessionId"])["messages"]
        assert sorted(m["prompt"] for m in messages)==["childuser","共享user"],messages
        print("Codex sync-session deduplicated remote selection and bounded fork history",flush=True)
        picture=Path(tmp)/"history-image.png"
        picture.write_bytes(base64.b64decode(sample_png()))
        for agent,folder,command in [
            ("codex",home/"sessions",["codex","exec","--sandbox","read-only","--image",str(picture),"-"]),
            ("pi",pi/"sessions",["pi","--no-tools","--no-extensions","--no-mcp","-p","native-import-marker"]),
            ("claude",Path(tmp)/".claude"/"projects",["claude","-p","native-import-marker","--tools",""]),
        ]:
            before=set(folder.rglob("*.jsonl"))
            proc=subprocess.run(command,cwd=tmp,env={k:v for k,v in env.items() if not k.startswith("FUNFLEET_")},
                input=b"native-import-marker" if agent=="codex" else None,capture_output=True,timeout=50)
            assert proc.returncode==0,(agent,proc.returncode,proc.stderr[-512:])
            files=[p for p in set(folder.rglob("*.jsonl"))-before if "native-import-marker" in p.read_text()]
            assert len(files)==1,(agent,len(files))
            command=[binary,"import",agent,tmp,files[0],"--include-tools"]
            if agent=="codex":
                picture.unlink()
                command.append("--include-images")
            record=json.loads(subprocess.check_output(command,env=env,timeout=12))
            assert record["status"]=="created"
            assert json.loads(subprocess.check_output(command,env=env,timeout=12))["status"]=="unchanged"
            active=record["sessionId"]
            assert current()["output"].strip()=="ack-turn-one"
            if agent=="codex":
                assert current()["files"]==["image-1.png"],current()["files"]
            if agent!="codex":
                shared = Path(pool)/agent
                (shared/"linked.jsonl").symlink_to(files[0])
                os.link(files[0],shared/"alias.jsonl")
                listing=f"/api/{agent}/sessions?machineId=test&cwd=default"
                assert not api(listing)["sessions"]
                (shared/"alias.jsonl").unlink()
                (shared/"shared.jsonl").write_bytes(files[0].read_bytes())
                assert not api(listing.replace("default","docs"))["sessions"]
                row,=api(listing)["sessions"]
                assert row["hapiSessionId"]==active and "native-import-marker" in row["lastUserMessage"],row
                assert row["messageCount"]==2,row
                assert api(f"/api/{agent}/sessions?cwd=default")["machineId"]=="test"
                request=dict(machineId="test",sessionIds=[row["id"]])
                route=f"/api/{agent}/import-sessions"
                assert not api(route,dict(request,cwd="docs"))["success"]
                synced,=api(route,dict(sessionIds=request["sessionIds"]))["results"]
                assert synced[agent+"SessionId"]==row["id"] and synced["action"]=="unchanged",synced
                if agent=="pi":
                    fork_id=str(uuid.uuid4())
                    entries=[json.loads(line) for line in files[0].read_text().splitlines() if line.strip()]
                    entries[0].update(id=fork_id,parentSession="/not-shared/parent.jsonl")
                    entries.extend([
                        dict(type="session_info",id="ignored",parentId=entries[-1]["id"],name="other branch"),
                        dict(type="model_change",id="model",parentId=entries[-1]["id"],modelId="visible-model"),
                        dict(type="thinking_level_change",id="level",parentId="model",thinkingLevel="high"),
                        dict(type="session_info",id="leaf",parentId="level",name="Selected fork"),
                    ])
                    (shared/"fork.jsonl").write_text("\n".join(map(json.dumps,entries)))
                    fork=next(m for m in api(listing)["sessions"] if m["id"]==fork_id)
                    assert fork["title"]=="Selected fork" and fork["leafEntryId"]=="leaf",fork
                    assert fork["thinkingLevel"]=="high" and fork["model"]=="visible-model",fork
                    assert "native-import-marker" in fork["lastUserMessage"] and "parent.jsonl" not in json.dumps(fork)
                    for action in ("created","unchanged"):
                        assert api(route,dict(sessionIds=[fork_id]))["results"][0]["action"]==action
                api("sessions/"+active,dict(archived=False))
            api("sessions",dict(id=str(uuid.uuid4()),thread=active,machine="test",agent=agent,prompt="prompt-turn-two"))
            wait_for(lambda:current()["state"] in ("done","failed"))
            assert current()["output"]=="history-ok",agent
            if agent=="codex":
                assert "prompt-turn-two" not in files[0].read_text()
                api("sessions",dict(id=str(uuid.uuid4()),thread=active,machine="test",agent=agent,prompt="prompt-turn-two"))
                wait_for(lambda:current()["state"] in ("done","failed"))
                assert current()["output"]=="history-ok" and "prompt-turn-two" not in files[0].read_text()
                forks=[p for p in set(folder.rglob("*.jsonl"))-before if "prompt-turn-two" in p.read_text()]
                assert len(forks)==1,len(forks)
            print(agent,"imported and resumed local transcript",flush=True)

        runner.terminate()
        runner.wait(timeout=10)
        with tempfile.TemporaryDirectory() as target:
            target_home=Path(target)/".codex"
            target_home.mkdir()
            (target_home/"config.toml").write_bytes((home/"config.toml").read_bytes())
            target_pi=Path(target)/".pi"/"agent"
            target_pi.mkdir(parents=True)
            for config_name in ("models.json","settings.json"):
                (target_pi/config_name).write_bytes((pi/config_name).read_bytes())
            (Path(target)/".claude.json").write_text(json.dumps(dict(projects={target:dict(hasTrustDialogAccepted=True)})))
            subprocess.run(["git","init","-q",target],check=True)
            runner=subprocess.Popen([binary,"runner","start-sync",target],cwd=target,
                env=dict(PATH=os.environ["PATH"],HOME=target,CODEX_HOME=str(target_home),
                         ANTHROPIC_API_KEY="fixture",ANTHROPIC_BASE_URL=url,
                         CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",DISABLE_AUTOUPDATER="1",
                         FUNFLEET_RUNNER_TOKEN=target_node,FUNFLEET_CODEX_APP_SERVER="1"))
            try:
                wait_for(lambda: {m["name"] for m in api("fleet")["machines"] if m["online"]}=={"transfer"})
                handoff=dict(requestId=str(uuid.uuid4()),agent="codex",workspace="current",
                    targetMachine="transfer",targetWorkspace="default",instruction="prompt-turn-two")
                route=f"/api/sessions/{handoff_source}/branch"
                moved=api(route,handoff)["sessionId"]
                assert moved==api(route,handoff)["sessionId"]
                def moved_reply():
                    msg=api("fleet?thread="+moved)["messages"][0]
                    return msg if msg["state"] in ("done","failed") else None
                first=wait_for(moved_reply)
                assert first["output"]=="history-ok" and api("fleet?exact="+moved)["sessions"][0]["machine"]=="transfer",first
                api("sessions",dict(id=str(uuid.uuid4()),thread=moved,machine="transfer",agent="codex",prompt="continue"))
                second=wait_for(moved_reply)
                assert second["output"]=="history-ok" and second["id"]!=first["id"],second
                assert not (Path(target)/"example.txt").exists()
                files_route=f"/api/sessions/{attachment_source}/branch"
                pinned=dict(handoff,requestId=str(uuid.uuid4()),messageId=attachment_source,
                            boundary="after",instruction="native-image-required",sendAttachments=True)
                moved=api(files_route,pinned)["sessionId"]
                attached=wait_for(moved_reply)
                assert attached["files"]==["note.txt","dot.png"] and "prompt-turn-two" not in attached["prompt"],attached
                assert attached["output"]=="ack-turn-one",attached
                for target_agent in ("pi","claude"):
                    moved=api(files_route,dict(pinned,agent=target_agent,requestId=str(uuid.uuid4())))["sessionId"]
                    first=wait_for(moved_reply)
                    assert first["files"]==["note.txt","dot.png"] and first["output"]=="ack-turn-one",first
                    api("sessions",dict(id=str(uuid.uuid4()),thread=moved,machine="transfer",agent=target_agent,prompt="prompt-turn-two"))
                    second=wait_for(moved_reply)
                    assert second["id"]!=first["id"] and second["output"]=="history-ok",second
                redacted=dict(handoff,requestId=str(uuid.uuid4()),messageId=attachment_source,
                              boundary="after",omitAttachments=True,instruction="native-text-handoff")
                moved=api(files_route,redacted)["sessionId"]
                result=wait_for(moved_reply)
                assert not result["files"] and result["output"]=="text-only",result
                assert not (Path(target)/"example.txt").exists()
                print("Disconnected source handed off text, image and note to isolated Codex, Pi and Claude",flush=True)
            finally:
                runner.terminate()
                runner.wait(timeout=10)
        assert all(u["inputTokens"]==10 and u["outputTokens"]==1 and u["cacheReadTokens"]==2 for u in fork_usage),fork_usage
    finally:
        for process in [runner, hub]:
            process.terminate()
            process.wait(timeout=10)
        model.shutdown()
