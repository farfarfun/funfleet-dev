"""Exercise installed CLIs against loopback model APIs on GitHub Actions."""
import json
import os
import subprocess
import tempfile
import threading
import time
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class Model(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if self.path.endswith("/responses"):
            agent = "codex"
        elif self.path.startswith("/v1/messages"):
            agent = "claude"
        else:
            self.send_error(404)
            return
        assert self.headers.get("Content-Encoding", "identity") == "identity"
        text = body.decode()
        answer = "ack-turn-one"
        if "prompt-turn-two" in text:
            answer = "history-ok" if "ack-turn-one" in text else "history-missing"
        self.send_response(200)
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
            event("response.output_item.done", output_index=0, item=item)
            event("response.completed", response=dict(response, status="completed", output=[item]))
        else:
            usage = dict(input_tokens=10, output_tokens=1)
            event("message_start", message=dict(id="msg_1", type="message", role="assistant",
                  model="claude-sonnet-4-6", content=[], usage=usage, stop_reason=None))
            event("content_block_start", index=0, content_block=dict(type="text", text=""))
            event("content_block_delta", index=0, delta=dict(type="text_delta", text=answer))
            event("content_block_stop", index=0)
            event("message_delta", delta=dict(stop_reason="end_turn", stop_sequence=None), usage=usage)
            event("message_stop")


def api(path, data=None):
    request = urllib.request.Request("http://127.0.0.1:7310/api/v1/" + path,
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
        data=json.dumps(data).encode() if data else None)
    with urllib.request.urlopen(request, timeout=5) as response:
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


binary = Path("target/debug/funfleet").resolve()
token, node = uuid.uuid4().hex, uuid.uuid4().hex
with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(("127.0.0.1", 0), Model) as model:
    threading.Thread(target=model.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{model.server_port}"
    subprocess.run(["git", "init", "-q", tmp], check=True)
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
    env = dict(HOME=tmp, PATH=os.environ["PATH"], FUNFLEET_RUNNER_TOKEN=node,
               CODEX_HOME=str(home), ANTHROPIC_API_KEY="fixture", ANTHROPIC_BASE_URL=url,
               CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", DISABLE_AUTOUPDATER="1")
    hub = subprocess.Popen([binary, "hub"], cwd=tmp, env=dict(
        FUNFLEET_TOKEN=token, FUNFLEET_RUNNERS=json.dumps({"test": node})))
    runner = subprocess.Popen([binary, "runner", "start", tmp], cwd=tmp, env=env)
    try:
        machine = wait_for(lambda: api("fleet")["machines"])[0]
        for agent in ["codex", "claude", "pi"]:
            assert agent in machine["agents"], machine
            root = str(uuid.uuid4())
            for prompt, expected in [("prompt-turn-one", "ack-turn-one"), ("prompt-turn-two", "history-ok")]:
                task = dict(agent=agent, machine="test", prompt=prompt, id=root)
                if expected == "history-ok":
                    task.update(thread=root, id=str(uuid.uuid4()))
                    task.update(model="gpt-5.4" if agent == "codex" else "claude-sonnet-4-6", effort="medium")
                api("sessions", task)
                result = wait_for(lambda: next((s for s in api("fleet")["sessions"]
                    if s["id"] == task["id"] and s["state"] not in ("queued", "running")), None))
                print(agent, prompt, result["state"], flush=True)
                assert result["state"] == "done" and result["output"] == expected and result["resumable"], result
    finally:
        for process in [runner, hub]:
            process.terminate()
            process.wait(timeout=10)
        model.shutdown()
