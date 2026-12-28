"""Manual Actions only. Never pass the provider secret to a CLI or log conversation data."""

import http.client
import json
import os
import subprocess
import tempfile
import threading
import time
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

key = os.environ.pop("MODEL_KEY")
if not key or os.environ["MODEL_URL"] != "https://ai.farfarfun.com/v1":
    raise SystemExit("Unexpected provider configuration")
models = {
    "codex": "gpt-5.6-luna",
    "claude": "claude-sonnet-4-6",
    "pi": "claude-sonnet-4-6",
}
binary = Path("target/debug/funfleet").resolve()
access, node = uuid.uuid4().hex, uuid.uuid4().hex


def messages_stream(source, model):
    events = (
        json.loads(line[5:])
        for line in source.splitlines()
        if line.startswith(b"data:") and line[5:].strip().startswith(b"{")
    )
    result = next(
        event["response"]
        for event in events
        if event.get("type") == "response.completed"
    )
    text = "".join(
        block["text"]
        for item in result["output"]
        if item["type"] == "message"
        for block in item["content"]
        if block["type"] == "output_text"
    )
    if not text:
        raise ValueError("No online output")
    usage = result["usage"]

    def event(kind, **fields):
        return f"event: {kind}\ndata: {json.dumps(dict(type=kind, **fields))}\n\n"

    return "".join(
        [
            event(
                "message_start",
                message={
                    "id": result["id"],
                    "model": model,
                    "type": "message",
                    "role": "assistant",
                    "content": [],
                    "stop_reason": None,
                    "stop_sequence": None,
                    "usage": {
                        "input_tokens": usage["input_tokens"],
                        "output_tokens": 0,
                    },
                },
            ),
            event(
                "content_block_start",
                index=0,
                content_block={"type": "text", "text": ""},
            ),
            event(
                "content_block_delta",
                index=0,
                delta={"type": "text_delta", "text": text},
            ),
            event("content_block_stop", index=0),
            event(
                "message_delta",
                delta={"stop_reason": "end_turn", "stop_sequence": None},
                usage={"output_tokens": usage["output_tokens"]},
            ),
            event("message_stop"),
        ]
    ).encode()


class Gateway(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        path = self.path.split("?")[0]
        length = int(self.headers.get("Content-Length", "0"))
        if path not in ("/v1/messages", "/v1/responses") or not 0 < length <= 512000:
            self.send_error(400)
            return
        raw = self.rfile.read(length)
        if (
            not self.server.marker
            or self.server.marker.encode() not in raw
            or self.server.status
        ):
            self.send_error(403)
            return
        self.server.status = -1
        body = json.loads(raw)
        headers = {"Content-Type": "application/json", "Authorization": "Bearer " + key}
        translate = path == "/v1/messages" and os.environ["CHECK"] in (
            "responses",
            "all",
        )
        if translate:
            # Text-only wire conversion. The user input must come from the CLI.
            text = body["messages"][-1]["content"]
            if isinstance(text, list):
                text = "\n".join(
                    block["text"] for block in text if block["type"] == "text"
                )
            if self.server.marker not in text:
                self.send_error(400)
                return
            body = {
                "model": models["codex"],
                "stream": True,
                "store": False,
                "instructions": "Respond briefly.",
                "input": [
                    {"role": "user", "content": [{"type": "input_text", "text": text}]}
                ],
            }
            path = "/v1/responses"
        if path == "/v1/messages":
            headers["anthropic-version"] = "2023-06-01"
            headers["x-api-key"] = key
            body["max_tokens"] = 128
            body.pop("thinking", None)
        else:
            body["max_output_tokens"] = 256
        print("Request", path, flush=True)
        client = http.client.HTTPSConnection("ai.farfarfun.com", timeout=55)
        try:
            client.request("POST", path, json.dumps(body), headers)
            res = client.getresponse()
            self.server.status = res.status
            print("Provider HTTP", res.status, flush=True)
            data = res.read(2097152)
            if res.status >= 400:
                try:
                    import re

                    error = json.loads(data)["error"]
                    kind = error.get("code") or error.get("type")
                    if isinstance(kind, str) and re.fullmatch(
                        "[A-Za-z0-9_]{2,48}", kind
                    ):
                        print("Provider code", kind, flush=True)
                except (ValueError, KeyError, AttributeError, TypeError):
                    pass
                for reason in (
                    b"insufficient",
                    b"quota",
                    b"model_not_found",
                    b"no available",
                    b"unsupported",
                    b"overloaded",
                    b"rate_limit",
                    b"invalid_request",
                ):
                    if reason in data.lower():
                        print("Provider code", reason.decode(), flush=True)
            if translate and res.status == 200:
                data = messages_stream(data, models["codex"])
                print("Transport Responses to Messages", flush=True)
            self.send_response(res.status)
            self.send_header(
                "Content-Type", res.getheader("Content-Type", "application/json")
            )
            self.end_headers()
            self.wfile.write(data)
        finally:
            client.close()


def api(path, data=None):
    req = urllib.request.Request(
        "http://127.0.0.1:7310/api/v1/" + path,
        data=json.dumps(data).encode() if data is not None else None,
        headers={
            "Authorization": "Bearer " + access,
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=5) as response:
        return json.load(response)


def wait_for(callback):
    for _ in range(180):
        try:
            if result := callback():
                return result
        except urllib.error.URLError:
            pass
        time.sleep(0.5)
    raise TimeoutError("Hub or runner timed out")


with (
    tempfile.TemporaryDirectory() as tmp,
    HTTPServer(("127.0.0.1", 0), Gateway) as server,
):
    server.marker, server.status = "", 0
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}"
    repo = Path(tmp) / "empty"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    home = Path(tmp) / "home"
    codex = home / ".codex"
    codex.mkdir(parents=True)
    (codex / "config.toml").write_text(f'''model_provider = "gateway"
[model_providers.gateway]
name = "gateway"
base_url = "{url}/v1"
wire_api = "responses"
request_max_retries = 0
stream_max_retries = 0
''')
    pi = home / ".pi" / "agent"
    pi.mkdir(parents=True)
    (pi / "models.json").write_text(
        json.dumps({"providers": {"anthropic": {"baseUrl": url}}})
    )
    (pi / "settings.json").write_text(
        json.dumps({"defaultProvider": "anthropic", "defaultModel": models["pi"]})
    )
    env = {
        "HOME": str(home),
        "PATH": os.environ["PATH"],
        "FUNFLEET_RUNNER_TOKEN": node,
        "CODEX_HOME": str(codex),
        "ANTHROPIC_API_KEY": "local",
        "ANTHROPIC_BASE_URL": url,
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
        "DISABLE_AUTOUPDATER": "1",
    }
    hub = subprocess.Popen(
        [binary, "hub"],
        cwd=tmp,
        env={"FUNFLEET_TOKEN": access, "FUNFLEET_RUNNERS": json.dumps({"test": node})},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    runner = subprocess.Popen(
        [binary, "runner", "start-sync", repo],
        cwd=tmp,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    failed = []
    try:
        available = wait_for(lambda: api("fleet")["machines"])[0]["agents"]
        for agent, model in models.items():
            if os.environ["CHECK"] not in ("all", agent) and not (
                os.environ["CHECK"] in ("responses", "anthropic")
                and agent in ("claude", "pi")
            ):
                continue
            upstream = (
                models["codex"]
                if os.environ["CHECK"] in ("all", "responses")
                else model
            )
            print(
                "Checking", agent, "CLI model", model, "upstream", upstream, flush=True
            )
            if agent not in available:
                failed.append(agent)
                continue
            server.marker, server.status = "FF" + uuid.uuid4().hex[:8], 0
            task = str(uuid.uuid4())
            api(
                "sessions",
                {
                    "id": task,
                    "agent": agent,
                    "machine": "test",
                    "model": model,
                    "prompt": f"Reply with exactly {server.marker} and nothing else. Do not use tools.",
                },
            )
            row = wait_for(
                lambda task=task: next(
                    (
                        m
                        for m in api("fleet?thread=" + task)["messages"]
                        if m["state"] not in ("queued", "running")
                    ),
                    None,
                )
            )
            success = (
                row["state"] == "done"
                and server.status == 200
                and row["output"].strip() == server.marker
            )
            print(
                agent,
                "state",
                row["state"],
                "matched",
                success,
                "usage received",
                bool(row["usage"]),
                flush=True,
            )
            if not success:
                failed.append(agent)
            server.marker = ""
    finally:
        for process in (runner, hub):
            process.terminate()
            process.wait(timeout=8)
        server.shutdown()
    if failed:
        raise SystemExit("Unverified: " + ", ".join(failed))
