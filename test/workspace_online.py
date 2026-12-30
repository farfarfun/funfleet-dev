"""Manual Actions only. Two bounded synthetic samples, no user or repository input."""

import hashlib
import http.client
import json
import os
import re
import secrets
import subprocess
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from console_login import fixture
from team import API, BIN, BOOTSTRAP, provider
from team_im import post, project_room
from team_runner import wait
from team_tasks import PROPOSALS, TASKS, confirm, resource

MODEL = "gpt-5.6-luna"
BASE = "fn answer() -> u8 { 41 }\n"
EDIT = "Replace 41 with 42. Preserve all whitespace including the final newline."
MARKER = "FF" + secrets.token_hex(6)
QUESTION = "Respond with exactly " + MARKER + " and no other text."


def check_stream(stream):
    """Record protocol metadata only. Never log generated text, ids or headers."""
    kinds = set()
    for line in stream.splitlines():
        if not line.startswith(b"data:"):
            continue
        raw = line[5:].strip()
        if raw == b"[DONE]":
            continue
        event = json.loads(raw)
        kind = event.get("type", "")
        if re.fullmatch(r"response\.[a-z_.]{1,60}", kind):
            kinds.add(kind)
        if kind != "response.completed":
            continue
        response = event["response"]
        usage = response.get("usage") or {}
        total = usage.get("total_tokens")
        print("Metered tokens", total if type(total) is int else "missing", flush=True)
        try:
            [item] = [m for m in response["output"] if m["type"] != "reasoning"]
            [part] = item["content"]
            matched = json.loads(part["text"]) == {"content": BASE.replace("41", "42")}
        except (ValueError, KeyError, TypeError):
            matched = False
        print("Provider edit matched", matched, flush=True)
    print("Response events", sorted(kinds), flush=True)


class Relay(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        size = int(self.headers.get("Content-Length", 0))
        if self.path != "/v1/responses" or not 0 < size <= 524288:
            return self.send_error(400)
        body = json.loads(self.rfile.read(size))
        assert body["stream"] and body["model"] == MODEL and body["tools"] == []
        assert body["tool_choice"] == "none" and body["store"] is False
        if self.server.calls == 0 and not self.headers.get("Authorization"):
            assert json.loads(body["input"])["request"] == QUESTION
            prompt = QUESTION
        elif (
            self.server.calls == 1
            and self.headers.get("Authorization") == "Bearer local-test"
        ):
            text = "\n".join(
                part["text"]
                for item in body["input"]
                if item.get("role") == "user"
                for part in item["content"]
                if part.get("type") == "input_text"
            )
            assert EDIT in text and BASE.strip() in text and QUESTION in text
            prompt = (
                EDIT
                + ' Return only JSON with exactly one string field "content" containing the entire updated file.\n'
                + BASE
            )
        else:
            return self.send_error(403)

        # Never proxy the original request. Only the constants above are sent.
        self.server.calls += 1
        data = dict(
            model=MODEL,
            stream=True,
            store=False,
            max_output_tokens=256,
            instructions="Follow the user instruction exactly. Never use tools.",
            input=[{"role": "user", "content": prompt}],
        )
        if self.server.calls == 2:
            # Preserve the worker's structured-output constraint. Never forward
            # the actual CLI request, its instructions or any local paths.
            data["text"] = {
                "format": {
                    "type": "json_schema",
                    "name": "file_edit",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": {"content": {"type": "string"}},
                        "additionalProperties": False,
                        "required": ["content"],
                    },
                }
            }
        print(f"Reserved provider request {self.server.calls}/2", flush=True)
        conn = http.client.HTTPSConnection("ai.farfarfun.com", timeout=40)
        try:
            conn.request(
                "POST",
                "/v1/responses",
                json.dumps(data),
                {
                    "Content-Type": "application/json",
                    "Authorization": "Bearer " + self.server.key,
                },
            )
            response = conn.getresponse()
            print("Provider HTTP", response.status, flush=True)
            assert response.status == 200
            stream = response.read(524289)
            assert len(stream) <= 524288
            if self.server.calls == 2:
                check_stream(stream)
        finally:
            conn.close()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        self.wfile.write(stream)


def exercise(s, relay):
    address = f"http://127.0.0.1:{relay.server_port}"
    s.env.update(
        FUNFLEET_LOGIN="casdoor",
        FUNFLEET_TEAM_MODEL=MODEL,
        FUNFLEET_TEAM_MODEL_URL=address + "/v1/responses",
    )
    s.restart()
    alice = s.alice = s.login("alice", bootstrap=BOOTSTRAP)
    bob = s.bob = s.login("bob", invite=s.invite())
    me = alice.call("GET", API + "/me")
    assert me["console"]
    alice.call("GET", "/api/v1/fleet", headers={"X-FunFleet-Session": me["session"]})
    room = project_room(s, bob.call("GET", API + "/me")["id"], ["codex"])
    message = post(
        bob,
        room,
        QUESTION,
        mentions=["codex"],
        room_version=bob.call("GET", room)["version"],
    )
    deadline = time.monotonic() + 55
    while True:
        row = alice.call("GET", room + "/discussions")["discussions"][0]
        if row["status"] == "completed":
            break
        assert (
            row["status"] in ("queued", "running") and time.monotonic() < deadline
        ), row.get("reason")
        time.sleep(0.25)
    assert row["calls"] == 1 and row["tokens"] > 0
    assert [
        m["text"].strip()
        for m in alice.call("GET", room + "/messages")["messages"]
        if m["author_kind"] == "agent"
    ] == [MARKER]
    print("Team discussion matched, metered tokens", row["tokens"], flush=True)

    root, copies = s.root / "repo", s.root / "copies"
    copies.mkdir(mode=0o700)
    (root / "src").mkdir(parents=True)
    source = root / "src/main.rs"
    source.write_text(BASE)
    for command in [
        ["init", "-q"],
        ["add", "src/main.rs"],
        [
            "-c",
            "user.name=CI",
            "-c",
            "user.email=ci@example.org",
            "commit",
            "-qm",
            "sample",
        ],
    ]:
        subprocess.run(["git", *command], cwd=root, check=True)
    plan, token, worker = resource(
        s, room.split("/")[-1], [message["id"]], root=str(root)
    )
    plan.update(action="write", instruction=EDIT)
    proposal = alice.call("POST", PROPOSALS, plan)
    task = confirm(alice, proposal)
    assert confirm(alice, proposal) == task
    path = TASKS + "/" + task
    env = {
        "HOME": str(s.root),
        "PATH": os.environ["PATH"],
        "FUNFLEET_URL": s.url,
        "FUNFLEET_TEAM_TEST": "1",
        "FUNFLEET_TEAM_MACHINE": worker["machine"],
        "FUNFLEET_TEAM_RUNNER_TOKEN": token,
        "FUNFLEET_PROJECT": "1",
        "FUNFLEET_WRITES": "1",
        "FUNFLEET_WRITE_ROOT": str(copies),
        "FUNFLEET_WRITE_IMAGE": os.environ["FUNFLEET_TEST_IMAGE"],
        "FUNFLEET_WRITE_MODEL_URL": address + "/v1/responses",
        "FUNFLEET_WRITE_MODEL_KEY": "local-test",
    }
    with subprocess.Popen([BIN, "runner", "team", root], cwd=s.root, env=env) as runner:
        try:
            pending = wait(alice, path, ["waiting"], runner)
            approval = pending["approval"]
            op = approval["operation"]
            assert op["path"] == "src/main.rs" and op["model"] == MODEL
            assert (
                op["provider"] == address
                and op["action"] == "write"
                and op["calls"] == 1
            )
            assert op["file_digest"] == hashlib.sha256(BASE.encode()).hexdigest()
            assert relay.calls == 1
            decision = dict(
                id=approval["id"],
                digest=approval["digest"],
                allow=True,
                generation=pending["generation"],
            )
            alice.call("POST", path + "/approve", decision)
            report = wait(alice, path, ["completed"], runner)
            assert relay.calls == 2 and source.read_bytes() == BASE.encode()
            assert report["result"].splitlines()[-2:] == [
                "-" + BASE.strip(),
                "+" + BASE.replace("41", "42").strip(),
            ]
            summary = "Reviewed the isolated change."
            preview = alice.call(
                "POST", path + "/preview", {"room": plan["room"], "summary": summary}
            )
            publication = {"id": preview["id"], "version": preview["version"]}
            posted = alice.call("POST", path + "/publish", publication)
            assert alice.call("POST", path + "/publish", publication) == posted
            assert posted["text"] == summary and posted["task_id"] is None
            print(
                "Verified one approval, expected isolated diff, unchanged source and reviewed summary"
            )
        finally:
            runner.terminate()


if __name__ == "__main__":
    key = os.environ.pop("MODEL_KEY", "")
    if not (
        __debug__
        and key
        and os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch"
        and os.getenv("GITHUB_RUN_ATTEMPT") == "1"
        and os.getenv("MODEL_URL") == "https://ai.farfarfun.com/v1"
    ):
        raise SystemExit("Manual Actions verification requires the configured provider")
    with tempfile.TemporaryDirectory() as temp, provider() as issuer, HTTPServer(
        ("127.0.0.1", 0), Relay
    ) as relay:
        relay.calls, relay.key = 0, key
        threading.Thread(target=relay.serve_forever, daemon=True).start()
        suite = fixture(Path(temp), issuer)
        try:
            exercise(suite, relay)
        finally:
            suite.stop()
            relay.shutdown()
            print("Requests reserved", relay.calls, flush=True)
