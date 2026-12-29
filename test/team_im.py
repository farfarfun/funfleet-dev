"""Native IM and discussion scenarios for the disposable team Hub on Actions."""

from __future__ import annotations

import base64
import json
import threading
import time
import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from team import Client, Suite


@dataclass
class Model:
    env: dict[str, str] = field(default_factory=dict)
    calls: list[dict] = field(default_factory=list)
    participants: list[str] = field(default_factory=list)
    entered: threading.Event = field(default_factory=threading.Event)
    release: threading.Event = field(default_factory=threading.Event)


@contextmanager
def fixture() -> Iterator[Model]:
    """Record the actual Responses requests without any model key or outbound calls."""
    model = Model()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args: object) -> None:
            pass

        def do_POST(self) -> None:
            if self.path != "/v1/responses" or "Authorization" in self.headers:
                self.send_error(403)
                return
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            model.calls.append(data)
            if any(
                (
                    data.get("tools") != [],
                    data.get("tool_choice") != "none",
                    data.get("store") is not False,
                    "previous_response_id" in data,
                )
            ):
                self.send_error(400)
                return
            prompt = json.loads(data["input"])["request"]
            host = "Propose at most" in data["instructions"]
            answer = (
                json.dumps({"agents": model.participants})
                if host
                else "Reply once @codex"
            )
            message = {
                "type": "message",
                "role": "assistant",
                "content": [{"type": "output_text", "text": answer}],
            }
            output = (
                [{"type": "function_call"}]
                if prompt.startswith("unsafe-")
                else [message]
            )
            result = {
                "status": "completed",
                "output": output,
                "usage": {"total_tokens": 95},
            }
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()

            def emit(value: dict) -> None:
                self.wfile.write(b"data: " + json.dumps(value).encode() + b"\n\n")
                self.wfile.flush()

            try:
                emit({"type": "response.output_text.delta", "delta": "partial"})
                if prompt.startswith("hold-"):
                    model.entered.set()
                    model.release.wait(10)
                if not prompt.startswith("interrupt-"):
                    emit({"type": "response.completed", "response": result})
            except (BrokenPipeError, ConnectionResetError):
                # Expected when the Hub cancels the stream before completion.
                return

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        model.env["FUNFLEET_TEAM_MODEL_URL"] = (
            f"http://127.0.0.1:{server.server_port}/v1/responses"
        )
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield model
        finally:
            model.release.set()
            server.shutdown()
            worker.join()


ROOMS = "/api/v2/conversations"
DISCUSSIONS = "/api/v2/discussions"


def key() -> str:
    return uuid.uuid4().hex


def post(client: Client, room: str, text: str, **options: object) -> dict:
    body = {"client_msg_id": key(), "text": text, **options}
    return client.call("POST", room + "/messages", body)


def inspect_discussion(
    client: Client, room: str, trigger_id: str, *states: str
) -> dict:
    deadline = time.monotonic() + 8
    while True:
        rows = client.call("GET", room + "/discussions")["discussions"]
        record = next(item for item in rows if item["trigger_id"] == trigger_id)
        if record["status"] in states:
            return record
        assert record["status"] in ("queued", "running", "stopping"), record
        assert time.monotonic() < deadline, record
        time.sleep(0.08)


def check_history(suite: Suite, bob_id: str) -> None:
    alice, bob = suite.alice, suite.bob
    first = alice.call(
        "POST",
        ROOMS,
        {
            "kind": "direct",
            "name": "private",
            "members": [{"kind": "user", "id": bob_id}],
        },
    )
    private = ROOMS + "/" + first["id"]
    hidden = post(alice, private, "Hidden direct message")
    alice.call(
        "POST",
        private + "/members",
        {"kind": "agent", "id": "codex", "version": 1},
        403,
    )
    c = alice.call("POST", ROOMS, {"kind": "group", "name": "history"})
    room = ROOMS + "/" + c["id"]
    suite.anon.call("GET", room, status=401)
    bob.call("GET", room, status=404)
    past = post(alice, room, "before-join")
    c = alice.call(
        "POST",
        room + "/members",
        {"kind": "user", "id": bob_id, "version": c["version"]},
    )
    me = bob.call("GET", room)
    assert me["visible_from"] > past["seq"]
    assert bob.call("GET", room + "/messages")["messages"] == []
    for mid in [past["id"], hidden["id"]]:
        bob.call(
            "POST",
            room + "/messages",
            {"client_msg_id": key(), "text": "denied", "reply_to": mid},
            404,
        )
    before = alice.call("GET", room)["seq"]
    request = {"client_msg_id": key(), "text": "only-once"}
    with ThreadPoolExecutor(4) as pool:
        sent = list(
            pool.map(
                lambda _: alice.call("POST", room + "/messages", request), range(4)
            )
        )
    assert sent.count(sent[0]) == 4 and sent[0]["seq"] == before + 1
    alice.call("POST", room + "/messages", {**request, "text": "conflict"}, 409)
    alice.call(
        "POST",
        room + "/messages",
        {"client_msg_id": key(), "text": "invalid target", "mentions": ["not-member"]},
        404,
    )
    assert alice.call("GET", room)["seq"] == sent[0]["seq"]
    with ThreadPoolExecutor(4) as pool:
        batch = list(pool.map(lambda n: post(alice, room, f"item-{n}"), range(6)))
    ids = [item["id"] for item in [sent[0], *sorted(batch, key=lambda row: row["seq"])]]
    assert len(set(ids)) == 7
    cursor = me["visible_from"] - 1
    visible = []
    while True:
        data = bob.call("GET", room + f"/events?after={cursor}&limit=2")
        assert data["next"] > cursor
        cursor = data["next"]
        visible.extend(e["message"]["id"] for e in data["events"] if "message" in e)
        if not data["more"]:
            break
    assert visible == ids
    assert bob.call("GET", room)["unread"] == 7
    assert alice.call("GET", room)["unread"] == 0
    assert bob.call("GET", room + "/events?after=9999999")["reset"]
    receipt = {"generation": me["generation"], "seq": cursor}
    bob.call("PUT", room + "/receipt", {**receipt, "seq": cursor + 1}, 400)
    bob.call("PUT", room + "/receipt", receipt)
    assert (
        bob.call("PUT", room + "/receipt", {**receipt, "seq": sent[0]["seq"]})[
            "last_read_seq"
        ]
        == cursor
    )
    assert bob.call("GET", room)["unread"] == 0
    ref = post(bob, room, "reply", reply_to=ids[0])
    assert ref["reply_to"] == ids[0]
    assert alice.call("GET", room)["unread"] == 1
    path = room + "/messages/" + ids[0]
    bob.call("PATCH", path, {"version": 1, "text": "spoof"}, 403)
    assert alice.call("PATCH", path, {"version": 1, "text": "changed"})["version"] == 2
    alice.call("DELETE", path + "?version=1", status=409)
    assert alice.call("DELETE", path + "?version=2")["withdrawn"]
    assert not bob.call("GET", path)["text"]
    assert not bob.call("GET", room + "/messages?q=changed")["messages"]
    assert not bob.call("GET", room + "/messages?q=before-join")["messages"]
    upload = {
        "name": "notes.txt",
        "mime": "text/plain",
        "data": base64.b64encode(b"private").decode(),
    }
    alice.call("POST", room + "/attachments", {**upload, "name": "../bad"}, 400)
    alice.call("POST", room + "/attachments", {**upload, "mime": "image/png"}, 400)
    attachment = alice.call("POST", room + "/attachments", upload)
    file = room + "/attachments/" + attachment["id"]
    bob.call("GET", file, status=404)
    image = post(alice, room, "notes", attachments=[attachment["id"]])
    assert image["kind"] == "file" and bob.call("GET", file)["data"] == upload["data"]
    alice.call("GET", private + "/attachments/" + attachment["id"], status=404)
    alice.call("DELETE", room + "/messages/" + image["id"] + "?version=1")
    bob.call("GET", file, status=404)
    member_path = room + "/members/user/" + bob_id
    bob.call("DELETE", member_path + f"?version={c['version']}")
    for suffix in ["", "/messages", "/events?after=0", "/messages?q=item"]:
        bob.call("GET", room + suffix, status=404)
    assert c["id"] not in {
        entry["id"] for entry in bob.call("GET", ROOMS)["conversations"]
    }
    latest = alice.call("GET", room)
    token = alice.call("POST", room + "/invites", {"version": latest["version"]})[
        "token"
    ]
    invite = {"token": token}
    info = bob.call("POST", ROOMS + "/invites/preview", invite)
    assert info["id"] == c["id"] and not info["allow_model"]
    joined = bob.call("POST", ROOMS + "/invites/accept", invite)
    assert joined["generation"] == me["generation"] + 1 and joined["unread"] == 0
    assert not bob.call("GET", room + "/messages")["messages"]
    bob.call("PUT", room + "/receipt", receipt, 409)
    alice.call("DELETE", room + f"?version={joined['version']}")
    bob.call("GET", room, status=404)


def project_room(
    suite: Suite, bob_id: str, agents: list[str], **options: object
) -> str:
    alice = suite.alice
    project = alice.call("POST", "/api/v2/projects", {"name": "Review " + key()})["id"]
    alice.call(
        "POST",
        f"/api/v2/projects/{project}/members",
        {"user": bob_id, "role": "developer"},
    )
    data = {
        "kind": "group",
        "name": "Discussion",
        "project_id": project,
        "members": [{"kind": "user", "id": bob_id}]
        + [{"kind": "agent", "id": agent} for agent in agents],
        "allow_model": True,
        **options,
    }
    result = alice.call("POST", ROOMS, data)
    return ROOMS + "/" + result["id"]


def check_discussion(suite: Suite, bob_id: str) -> None:
    alice, bob = suite.alice, suite.bob
    model = suite.model
    assert any(
        item["id"] == "codex" for item in alice.call("GET", "/api/v2/agents")["agents"]
    )
    room1 = project_room(suite, bob_id, ["codex"])
    room2 = project_room(suite, bob_id, ["codex"])
    marker, other = key(), key()
    before = len(model.calls)
    for room, current in [(room1, marker), (room2, other)]:
        request = {
            "client_msg_id": key(),
            "text": current,
            "mentions": ["codex", "codex"],
        }
        message = bob.call("POST", room + "/messages", request)
        assert bob.call("POST", room + "/messages", request) == message
        discussion = inspect_discussion(alice, room, message["id"], "completed")
        assert discussion["calls"] == 1 and discussion["tokens"] == 95
        assert len(discussion["turns"]) == 1
        replies = [
            m
            for m in alice.call("GET", room + "/messages")["messages"]
            if m["author_kind"] == "agent"
        ]
        assert len(replies) == 1 and replies[0]["author_id"] == "codex"
        assert replies[0]["text"] == "Reply once @codex" and not replies[0]["mentions"]
    assert len(model.calls) == before + 2
    first, second = (json.dumps(call) for call in model.calls[-2:])
    assert marker in first and marker not in second
    assert other in second and other not in first
    for prefix, reason in [("interrupt-", "INCOMPLETE"), ("unsafe-", "UNSAFE_OUTPUT")]:
        message = post(alice, room1, prefix + key(), mentions=["codex"])
        failed = inspect_discussion(alice, room1, message["id"], "failed")
        assert failed["reason"] == reason and not failed["preview"]
    model.entered.clear()
    model.release.clear()
    try:
        message = post(alice, room2, "hold-" + key(), mentions=["codex"])
        assert model.entered.wait(4)
        active = inspect_discussion(alice, room2, message["id"], "running")
        details = alice.call("GET", room2)
        alice.call(
            "DELETE", room2 + f"/members/agent/codex?version={details['version']}"
        )
        assert (
            inspect_discussion(alice, room2, message["id"], "cancelled")["generation"]
            > active["generation"]
        )
    finally:
        model.release.set()
    assert (
        len(
            [
                m
                for m in alice.call("GET", room2 + "/messages")["messages"]
                if m["author_kind"] == "agent"
            ]
        )
        == 1
    )
    details = alice.call("GET", room1)
    alice.call("PATCH", room1, {"version": details["version"], "allow_model": False})
    count = len(model.calls)
    bob.call(
        "POST",
        room1 + "/messages",
        {"client_msg_id": key(), "text": "blocked", "mentions": ["codex"]},
        403,
    )
    assert len(model.calls) == count


def run(suite: Suite) -> None:
    bob_id = suite.bob.call("GET", "/api/v2/me")["id"]
    check_history(suite, bob_id)
    check_discussion(suite, bob_id)
