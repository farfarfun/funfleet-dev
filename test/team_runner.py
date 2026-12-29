"""Linux resource isolation using the actual ephemeral Codex executable and a loopback model."""

from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from team_im import AGENTS, SKILLS, asset_action, key, post, project_room
from team_tasks import API, PROPOSALS, TASKS, confirm, resource


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        assert (
            self.path == "/v1/responses"
            and self.headers["Authorization"] == "Bearer local-relay-fixture"
        )
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        body = json.loads(raw)
        assert (
            not body["tools"]
            and body["tool_choice"] == "none"
            and not body["store"]
            and body["model"] == "gpt-5.4"
            and not body.get("previous_response_id")
            and not body.get("conversation")
        )
        assert not any(s.encode() in raw for s in self.server.denied)
        assert b"approved-dirty-source" in raw and b"review-context-only" in raw
        if b"verify invoices" in raw:
            assert b"assigned-reviewer" in raw
            assert b"reviewed-policy-text" in raw
            for policy in ("always", "demand", "manual"):
                assert f"selected-{policy}-text".encode() in raw
        else:
            assert b"Discuss the current topic" in raw
            assert b"selected-" not in raw
            assert b"reviewed-policy-text" not in raw
        self.server.calls += 1
        if b"hold for revocation" in raw:
            self.server.started.set()
            self.server.release.wait(60)
            return
        result = (
            "This is the reviewed summary"
            if b"Review this single file" in raw
            else "// approved-dirty-source\nfn answer() -> u8 { 42 }\n"
        )
        text = json.dumps({"content": result})
        item = {
            "id": "msg_1",
            "type": "message",
            "role": "assistant",
            "content": [{"type": "output_text", "text": text, "annotations": []}],
        }
        response = {"id": "resp_1", "object": "response", "status": "in_progress"}
        self.send_response(200)
        self.send_header("content-type", "text/event-stream")
        self.end_headers()

        def send(kind, **data):
            content = json.dumps({"type": kind, **data})
            self.wfile.write(f"event: {kind}\ndata: {content}\n\n".encode())

        send("response.created", response=response)
        if b"reject mixed stream" in raw:
            # A benign final message must never make a prior tool event safe.
            send(
                "response.output_item.added",
                output_index=0,
                item={"type": "function_call", "name": "unavailable"},
            )
        send("response.output_item.done", output_index=0, item=item)
        send(
            "response.completed",
            response={
                **response,
                "status": "completed",
                "output": [item],
                "usage": {"input_tokens": 10, "output_tokens": 8, "total_tokens": 18},
            },
        )


@contextmanager
def model(denied):
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.denied = denied
        server.calls = 0
        server.started = threading.Event()
        server.release = threading.Event()
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server
        finally:
            server.release.set()
            server.shutdown()
            thread.join()


def wait(client, path, states, process):
    limit = time.monotonic() + 60
    while time.monotonic() < limit:
        task = client.call("GET", path)
        if task["state"] in states:
            return task
        assert process.poll() is None or task["state"] == "stopping", (
            "runner exited",
            task["progress"],
        )
        assert task["state"] in ("running", "queued", "waiting", "stopping"), (
            task["state"],
            task["progress"],
        )
        time.sleep(0.15)
    raise AssertionError(("stuck", task["state"], task["progress"]))


def run(suite, binary, bootstrap):
    suite.alice = suite.login("alice", bootstrap=bootstrap)
    suite.bob = suite.login("bob", suite.invite())
    alice, bob = suite.alice, suite.bob
    bob_id = bob.call("GET", API + "/me")["id"]
    pins = []
    for policy, name in [
        ("always", "style"),
        ("demand", "invoices"),
        ("manual", "audit"),
        ("manual", "unselected"),
    ]:
        body = "unused-secret" if name == "unselected" else f"selected-{policy}-text"
        files = []
        if policy == "demand":
            body += " [Reviewed policy](refs/checks.md)"
            files = [
                {"path": "refs/checks.md", "content": "reviewed-policy-text"},
                {"path": "unselected.txt", "content": "unselected-resource-text"},
            ]
        draft = alice.call(
            "POST",
            SKILLS,
            {
                "name": name,
                "scope": "space",
                "content": body,
                "files": files,
            },
        )
        asset_action(alice, SKILLS, draft, "publish")
        pins.append({"id": draft["id"], "version": 1, "policy": policy})
    reviewer = alice.call(
        "POST",
        AGENTS,
        {
            "name": "reviewer",
            "scope": "space",
            "persona": "assigned-reviewer",
            "skills": pins,
        },
    )
    path = project_room(suite, bob_id, ["codex", reviewer["id"]])
    message = post(alice, path, "review-context-only")
    secret = key()
    post(bob, path, secret)
    root = suite.root / "project"
    private = suite.root / "copies"
    other = suite.root / "other"
    private.mkdir(mode=0o700)
    other.mkdir(mode=0o700)
    subprocess.run(["git", "init", "-q", root], check=True)
    (root / "src").mkdir()
    file = root / "src" / "main.rs"
    file.write_text("fn answer() -> u8 { 41 }\n")
    (other / "hidden.rs").write_text(secret)
    (root / "link.rs").symlink_to(other / "hidden.rs")
    (root / "AGENTS.md").write_text(secret)
    (root / "src" / "sibling.rs").write_text(secret)
    (root / "hard.rs").hardlink_to(other / "hidden.rs")
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run(
        [
            "git",
            "-c",
            "user.name=CI",
            "-c",
            "user.email=ci@example.org",
            "commit",
            "-qm",
            "fixture",
        ],
        cwd=root,
        check=True,
    )
    dirty = "// approved-dirty-source\nfn answer() -> u8 { 41 }\n"
    file.write_text(dirty)
    (root / "untracked.rs").write_text(secret)
    request, token, worker = resource(
        suite, path.split("/")[-1], [message["id"]], root=str(root)
    )
    write = dict(
        request, action="write", agent=reviewer["id"], instruction="verify invoices"
    )
    auto = alice.call("POST", PROPOSALS, write)
    assert [v["loaded"] for v in auto["agent"]["skills"]] == [True, True, False, False]
    alice.call("POST", PROPOSALS, dict(write, skills=[key()]), 422)
    write["skills"] = [pins[2]["id"]]
    selected = alice.call("POST", PROPOSALS, write)
    assert [v["loaded"] for v in selected["agent"]["skills"]] == [
        True,
        True,
        True,
        False,
    ]
    assert all(
        v["source"] == "manual" and v["digest"] for v in selected["agent"]["skills"]
    )
    assert "selected-" not in json.dumps(selected)
    assert "reviewed-policy-text" not in json.dumps(selected)
    assert selected["agent"]["skills"][1]["reference_count"] == 1
    args = [binary, "runner", "team", root]
    with model(
        [
            token,
            secret,
            str(root),
            suite.owner,
            bootstrap,
            "local-relay-fixture",
            "unused-secret",
            "unselected-resource-text",
        ]
    ) as server:
        provider = f"http://127.0.0.1:{server.server_port}"
        env = {
            "FUNFLEET_TEAM_TEST": "1",
            "FUNFLEET_TEAM_MACHINE": worker["machine"],
            "FUNFLEET_TEAM_RUNNER_TOKEN": token,
            "FUNFLEET_URL": suite.url,
            "FUNFLEET_WRITE_ROOT": str(private),
            "FUNFLEET_WRITE_IMAGE": os.environ["FUNFLEET_TEST_IMAGE"],
            "FUNFLEET_WRITE_MODEL_URL": provider + "/v1/responses",
            "FUNFLEET_WRITE_MODEL_KEY": "local-relay-fixture",
            "FUNFLEET_PROJECT": "1",
            "FUNFLEET_WRITES": "1",
            "HOME": str(other),
            "PATH": os.environ["PATH"],
        }
        (other / ".codex").mkdir()
        (other / ".codex" / "AGENTS.md").write_text(secret)

        def rejected(**options):
            result = subprocess.run(
                args,
                env={**env, **options},
                cwd=suite.root,
                check=False,
                capture_output=True,
                timeout=40,
            )
            assert result.returncode != 0 and token.encode() not in result.stderr

        rejected(FUNFLEET_TOKEN=suite.owner)
        rejected(FUNFLEET_TEAM_MODEL_KEY="hub-only-fixture")
        rejected(FUNFLEET_WRITE_IMAGE="latest")
        rejected(FUNFLEET_TEAM_MACHINE="wrong-resource")
        with subprocess.Popen(args, cwd=suite.root, env=env) as runner:
            try:

                def enqueue(**values):
                    plan = alice.call("POST", PROPOSALS, {**request, **values})
                    return TASKS + "/" + confirm(alice, plan)

                def approve(task):
                    info = wait(alice, task, ["waiting"], runner)
                    approval = info["approval"]
                    assert (
                        approval["operation"]["provider"] == provider
                        and approval["operation"]["dirty"]
                    )
                    alice.call(
                        "POST",
                        task + "/approve",
                        {
                            "generation": info["generation"],
                            "id": approval["id"],
                            "digest": approval["digest"],
                            "allow": True,
                        },
                    )

                for bad in ("link.rs", "hard.rs", "missing.rs", "untracked.rs"):
                    wait(alice, enqueue(path=bad), ["failed"], runner)
                assert not server.calls
                drift = enqueue()
                wait(alice, drift, ["waiting"], runner)
                file.write_text(dirty + "// drift\n")
                approve(drift)
                wait(alice, drift, ["failed"], runner)
                assert not server.calls
                file.write_text(dirty)
                for action in ("read", "write"):
                    current = enqueue(**write) if action == "write" else enqueue()
                    approve(current)
                    report = wait(alice, current, ["completed"], runner)
                    if action == "write":
                        assert report["agent_snapshot"] == selected["agent"]
                        assert (
                            "+++ b/src/main.rs" in report["result"]
                            and "+fn answer() -> u8 { 42 }" in report["result"]
                        )
                    else:
                        assert report["result"] == "This is the reviewed summary"
                    assert file.read_text() == dirty
                assert server.calls == 2
                mixed = enqueue(instruction="reject mixed stream")
                approve(mixed)
                refused = wait(alice, mixed, ["failed"], runner)
                assert refused["result"] is None and server.calls == 3
                assert file.read_text() == dirty
                pending = enqueue(instruction="hold for revocation")
                approve(pending)
                assert server.started.wait(45)
                alice.call(
                    "POST",
                    f"{API}/projects/{request['project']}/resources/{request['resource']}/revoke",
                    {},
                )
                stopped = wait(alice, pending, ["cancelled"], runner)
                assert stopped["result"] is None and server.calls == 4
                assert (
                    file.read_text() == dirty
                    and (other / "hidden.rs").read_text() == secret
                )
                server.release.set()
                assert runner.wait(timeout=25) != 0
                assert sorted(x.name for x in private.iterdir()) == ["team-resource"]
                print(
                    "2A07 / 4A04 / 5A03 offline Codex: dedicated resource, pinned file and skills, no ambient context, review, diff, tool rejection, revocation and cleanup passed",
                    flush=True,
                )
            finally:
                server.release.set()
                runner.terminate()
