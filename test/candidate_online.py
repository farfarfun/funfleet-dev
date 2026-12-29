"""仅供 Actions 手动验收。默认全回环，只有两轮浏览器样本可以访问指定模型。"""

import http.client
import json
import os
import secrets
import signal
import subprocess
import tempfile
import threading
import time
import uuid
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import release
from release_https import Endpoint, temporary_https

MODEL = "gpt-5.6-luna"


def provider_key() -> str:
    key = os.environ.pop("MODEL_KEY", "")
    budget = os.environ.get("MODEL_REQUESTS", "0")
    if budget == "0" and not key:
        return ""
    if (
        budget != "2"
        or os.environ.get("MODEL_RESERVATION") not in ("1", "2", "3")
        or os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch"
        or os.environ.get("GITHUB_REPOSITORY") != "farfarfun/funfleet-dev"
        or os.environ.get("GITHUB_REF") != "refs/heads/development/1b-controlled-writes"
        or os.environ.get("GITHUB_ACTOR") != "farfun"
        or os.environ.get("GITHUB_TRIGGERING_ACTOR") != "farfun"
        or os.environ.get("GITHUB_RUN_ATTEMPT") != "1"
        or os.environ.get("MODEL_URL") != "https://ai.farfarfun.com/v1"
        or not key
    ):
        raise SystemExit(
            "Blocked: missing reservation, credentials or approved provider"
        )
    return key


def online_reply(key: str, messages: list[tuple[str, str]]) -> str:
    # 只转交经过逐字核对的样本。CLI 的指令、工具、路径和请求头都留在运行机。
    payload = {
        "model": MODEL,
        "input": [{"role": role, "content": text} for role, text in messages],
        "instructions": "Follow the last user instruction exactly. Return plain text.",
        "store": False,
        "stream": True,
        "max_output_tokens": 256,
    }
    client = http.client.HTTPSConnection("ai.farfarfun.com", timeout=55)
    try:
        client.request(
            "POST",
            "/v1/responses",
            json.dumps(payload),
            {"Authorization": "Bearer " + key, "Content-Type": "application/json"},
        )
        response = client.getresponse()
        print("Provider HTTP", response.status, flush=True)
        if response.status != 200:
            raise ValueError
        for line in response.read(2097152).splitlines():
            if line.startswith(b"data:") and line[5:].strip().startswith(b"{"):
                event = json.loads(line[5:])
                if event.get("type") == "response.completed":
                    return "".join(
                        block["text"]
                        for item in event["response"]["output"]
                        if item["type"] == "message" and item["role"] == "assistant"
                        for block in item["content"]
                        if block["type"] == "output_text"
                    ).strip()
        raise ValueError
    finally:
        client.close()


class Gateway(HTTPServer):
    def __init__(self, key: str):
        super().__init__(("127.0.0.1", 0), Responses)
        self.key = key
        self.started = threading.Event()
        self.release = threading.Event()
        self.case = ""
        self.requests = self.turns = self.sent = 0
        marker = "FF" + secrets.token_hex(4)
        self.answers = [marker, marker + "-2"]
        self.prompts = [
            f"Reply only with {marker}. Do not use tools.",
            "Reply only with your previous answer followed immediately by -2. Do not use tools.",
        ]

    def handle_error(self, request, client_address):
        # 上游异常可能携带请求头或内容，禁止默认的请求堆栈输出。
        self.case = "blocked"
        print("Gateway failed closed", flush=True)

    def browser_reply(self, messages: list[tuple[str, str]]) -> str:
        turn = self.turns
        if self.case != "browser" or turn >= 2:
            raise ValueError
        expected = [("user", self.prompts[0])]
        if turn:
            expected.extend([("assistant", self.answers[0]), ("user", self.prompts[1])])
        sample = [item for item in messages if item in expected]
        if sample != expected or messages[-1] != expected[-1]:
            raise ValueError
        self.turns += 1
        if not self.key:
            return self.answers[turn]
        # HTTPServer 串行处理。先计费后发送，任何未知结果都不能重试。
        if self.sent != turn or self.sent >= 2:
            raise ValueError
        self.sent += 1
        print(f"Provider request {self.sent}/2 reserved", flush=True)
        answer = online_reply(self.key, sample)
        if answer != self.answers[turn]:
            raise ValueError
        return answer


class Responses(BaseHTTPRequestHandler):
    server: Gateway

    def log_message(self, *args):
        pass

    def event(self, kind: str, **fields) -> None:
        data = json.dumps({"type": kind, **fields})
        self.wfile.write(f"event: {kind}\ndata: {data}\n\n".encode())

    def do_POST(self):
        gate = self.server
        gate.requests += 1
        size = int(self.headers.get("Content-Length", "0"))
        if self.path != "/v1/responses" or not 0 < size <= 512000:
            self.send_error(400)
            return
        body = json.loads(self.rfile.read(size))
        messages = [
            (item["role"], part["text"].strip())
            for item in body["input"]
            if item.get("role") in ("user", "assistant")
            for part in item["content"]
            if part["type"] in ("input_text", "output_text")
        ]
        if body["model"] != MODEL or not messages:
            self.send_error(403)
            return
        if gate.case == "browser":
            answer = gate.browser_reply(messages)
        elif gate.case in ("invalid", "timeout", "cancel") and messages[-1] == (
            "user",
            gate.case,
        ):
            if gate.case == "invalid":
                gate.started.set()
                self.send_error(401)
                return
            answer = "late"
        else:
            self.send_error(403)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        response = {
            "id": "resp_" + uuid.uuid4().hex,
            "object": "response",
            "status": "in_progress",
        }
        self.event("response.created", response=response)
        if answer == "late":
            gate.started.set()
            gate.release.wait(40)
        # 仅回送核验后的纯文本，禁止模型输出触发工具或再次调用。
        item = {
            "id": "msg_" + uuid.uuid4().hex,
            "type": "message",
            "role": "assistant",
            "content": [{"type": "output_text", "text": answer, "annotations": []}],
        }
        try:
            self.event("response.output_item.done", output_index=0, item=item)
            self.event(
                "response.completed",
                response=dict(response, status="completed", output=[item]),
            )
        except (BrokenPipeError, ConnectionResetError):
            if answer != "late":
                raise


def wait_for(condition: Callable[[], bool]) -> None:
    for _ in range(120):
        if condition():
            return
        time.sleep(0.25)
    raise TimeoutError("Expected candidate state did not arrive")


class Hub(release.Site):
    def __init__(self, tls: Endpoint):
        super().__init__(tls)
        self.owner = secrets.token_hex(24)
        self.runner = secrets.token_hex(24)

    def api(self, path: str, data=None, *, token=None, status=200):
        return self.request("/api/" + path, token or self.owner, data, status=status)

    def poll(self, **fields):
        return self.api("v1/poll", {**release.CHECK_IN, **fields}, token=self.runner)

    def report(self, task: str, output: str) -> None:
        report = {
            "id": task,
            "success": True,
            "output": output,
            "resume": str(uuid.uuid4()),
        }
        assert self.poll(report=report) is None

    def submit(self, prompt: str, status=200) -> str:
        task = str(uuid.uuid4())
        self.api(
            "v1/sessions",
            {"id": task, "machine": "alpha", "agent": "codex", "prompt": prompt},
            status=status,
        )
        return task

    def latest(self, task: str) -> dict:
        return self.api("v1/fleet?thread=" + task)["messages"][0]

    def wait_state(self, task: str, state: str) -> None:
        wait_for(lambda: self.latest(task)["state"] == state)


def rest_checks(hub: Hub) -> None:
    api = hub.api
    pairing = {"pairingCode": api("pairing", {})["code"]}
    user = api("auth", pairing)["token"]
    api("auth", pairing, status=401)
    api("v1/fleet", token=user + "x", status=401)
    api("v1/fleet", token=hub.runner, status=401)
    api("v1/poll", {"agents": [], "busy": False}, token=user, status=401)
    assert hub.poll() is None
    assert api("machines", token=user)["machines"][0]["id"] == "alpha"
    task = hub.submit("question")
    body = {"id": task, "machine": "alpha", "agent": "codex", "prompt": "question"}
    assert api("v1/sessions", body, token=user)["id"] == task
    api("v1/sessions", dict(body, prompt="changed"), status=409)
    assert hub.poll()["id"] == task
    key = str(uuid.uuid4())
    ask = {"key": key, "question": True, "details": '{"question":"Continue?"}'}
    progress = {"id": task, "output": "", "ask": ask}
    assert hub.poll(progress=progress)["allow"] is None
    decision = {"key": key, "allow": True, "answer": "yes"}
    route = f"v1/sessions/{task}/decision"
    api(route, decision, token=hub.runner, status=401)
    api(route, decision, token=user)
    api(route, decision, status=409)
    assert hub.poll(progress=progress) == decision
    hub.report(task, "ok")
    assert hub.latest(task)["state"] == "done"
    assert api("sessions/" + task)["session"]["id"] == task
    history = f"sessions/{task}/messages"
    first = api(history + "?afterAt=0&afterSeq=1&limit=1")
    page = first["page"]
    assert page["hasMore"] and first["messages"][0]["id"] == task
    rest = api(
        history + f"?afterAt={page['nextAfterAt']}&afterSeq={page['nextAfterSeq']}"
    )
    assert not rest["page"]["hasMore"] and rest["messages"][-1]["id"] == "reply:" + task
    print(
        "HTTPS REST login, machines, retry, conflict, Q&A and pagination passed (protocol fixture)",
        flush=True,
    )


def fault_checks(hub: Hub, gateway: Gateway, runner: subprocess.Popen) -> None:
    for n, case in enumerate(("invalid", "timeout", "cancel"), 1):
        gateway.started.clear()
        gateway.release.clear()
        gateway.case = case
        task = hub.submit(case)
        try:
            assert gateway.started.wait(25), "Loopback model was not reached"
            started = time.monotonic()
            state = "failed"
            if case == "cancel":
                state = "cancelled"
                for _ in range(2):
                    hub.api(f"v1/sessions/{task}/cancel", {})
            hub.wait_state(task, state)
            if case == "timeout":
                assert time.monotonic() - started >= 2
        finally:
            gateway.release.set()
        previous = hub.latest(task)
        hub.report(task, "late")
        current = hub.latest(task)
        assert current["state"] == state and current["output"] == previous["output"]
        assert gateway.requests == n
        print("Loopback Codex", case, "and late report passed", flush=True)
    runner.send_signal(signal.SIGSTOP)
    try:
        wait_for(lambda: not hub.api("machines")["machines"])
        assert hub.api("v1/fleet")["machines"][0]["online"] == 0
        hub.submit("offline", status=409)
    finally:
        runner.send_signal(signal.SIGCONT)
    wait_for(lambda: bool(hub.api("machines")["machines"]))
    assert hub.latest(task)["state"] == "cancelled"
    print("Runner heartbeat expired and recovered, stale dispatch refused", flush=True)


def run(root: Path, installed: Path, tls: Endpoint, gateway: Gateway) -> None:
    (root / "current").symlink_to(installed)
    (root / "web").symlink_to(installed / "web")
    repo, home = root / "empty", root / "home"
    codex = home / ".codex"
    codex.mkdir(parents=True)
    env = {"HOME": str(home), "PATH": os.environ["PATH"]}
    subprocess.run(["git", "init", "-q", repo], cwd=root, env=env, check=True)
    config = codex / "config.toml"
    provider = f'''model_provider = "gateway"
model = "{MODEL}"
[model_providers.gateway]
name = "gateway"
base_url = "http://127.0.0.1:{gateway.server_port}/v1"
wire_api = "responses"
request_max_retries = 0
stream_max_retries = 0
'''
    config.write_text(provider + "stream_idle_timeout_ms = 3000\n")
    hub = Hub(tls)
    with release.hub(root, hub, hub.owner, hub.runner):
        rest_checks(hub)
        runner_env = dict(
            **env,
            CODEX_HOME=str(codex),
            FUNFLEET_RUNNER_TOKEN=hub.runner,
            FUNFLEET_URL=tls.url,
            FUNFLEET_CA_CERT=str(tls.ca),
        )
        with release.service(
            root, ["runner", "start-sync", repo], runner_env, Path(os.devnull)
        ) as runner:
            wait_for(
                lambda: any(
                    m["metadata"]["platform"] == "linux"
                    for m in hub.api("machines")["machines"]
                )
            )
            assert hub.api("v1/fleet")["machines"][0]["agents"] == ["codex"]
            fault_checks(hub, gateway, runner)
            config.write_text(provider)
            gateway.case = "browser"
            subprocess.run(
                ["node", Path(__file__).with_suffix(".cjs").resolve()],
                cwd=root,
                timeout=240,
                check=True,
                stderr=subprocess.DEVNULL,
                env=dict(
                    **env,
                    NODE_PATH=os.environ["NODE_PATH"],
                    CHROME_BIN=os.environ["CHROME_BIN"],
                    FUNFLEET_URL=tls.url,
                    FUNFLEET_SPKI=tls.spki,
                    FUNFLEET_TOKEN=hub.owner,
                    PROMPTS=json.dumps(gateway.prompts),
                    ANSWERS=json.dumps(gateway.answers),
                ),
            )
            assert gateway.requests == 5 and gateway.turns == 2
            assert gateway.sent == (2 if gateway.key else 0)
            assert not [p for p in repo.iterdir() if p.name != ".git"]


def main() -> None:
    if not __debug__:
        raise SystemExit("Assertions required")
    installed = Path(os.environ["FUNFLEET_HOME"]) / "current"
    with (
        Gateway(provider_key()) as gateway,
        tempfile.TemporaryDirectory() as tmp,
        temporary_https(Path(tmp) / "tls", installed / "web") as tls,
    ):
        threading.Thread(target=gateway.serve_forever, daemon=True).start()
        try:
            run(Path(tmp), installed, tls, gateway)
        finally:
            gateway.release.set()
            gateway.shutdown()
            print(
                "Provider requests including uncertain outcomes:",
                gateway.sent,
                flush=True,
            )
        print(
            "Two real provider replies verified"
            if gateway.key
            else "Loopback rehearsal only"
        )


if __name__ == "__main__":
    main()
