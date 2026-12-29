"""Native IM and discussion scenarios for the disposable team Hub on Actions."""

from __future__ import annotations

import base64
import json
import threading
import time
import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from team import Client, Suite

GIT = "/repos/example/skills/git/"
COMMIT, ROOT, REVIEW, MAIN, NOTES = [char * 40 for char in "abcde"]
SKILL_TEXT = "Read [references](references/notes.md) before the review."
REFERENCE = "审查受众和证据"


def git_objects(case: str) -> dict[str, dict]:
    """Return GitHub Git Database response shapes, including a nested tree."""

    def blob(sha: str, text: str) -> dict:
        return {
            "sha": sha,
            "encoding": "base64",
            "content": base64.encodebytes(text.encode()).decode(),
        }

    skill = {
        "type": "blob",
        "mode": "100644",
        "path": "SKILL.md",
        "size": len(SKILL_TEXT.encode()),
        "sha": MAIN,
    }
    asset = {
        "type": "blob",
        "mode": "100644",
        "path": "references/notes.md",
        "size": len(REFERENCE.encode()),
        "sha": NOTES,
    }
    asset.update(
        {
            "link": {"mode": "120000"},
            "exec": {"mode": "100755"},
            "submodule": {"mode": "160000", "type": "commit"},
            "outside": {"path": "../secret.txt"},
            "unsafe": {"path": "scripts/tool.py"},
            "collision": {"path": "skill.md"},
            "large": {"size": 196609},
            "size": {"size": 1},
        }.get(case, {})
    )
    return {
        GIT + "commits/" + COMMIT: {
            "sha": ROOT if case == "commit" else COMMIT,
            "tree": {"sha": ROOT},
        },
        GIT + "trees/" + ROOT: {
            "sha": ROOT,
            "truncated": False,
            "tree": [
                {
                    "path": "review",
                    "mode": "120000" if case == "directory" else "040000",
                    "type": "tree",
                    "sha": REVIEW,
                }
            ],
        },
        GIT + "trees/" + REVIEW + "?recursive=1": {
            "sha": ROOT if case == "tree" else REVIEW,
            "truncated": case == "truncated",
            "tree": [
                skill,
                {"type": "tree", "mode": "040000", "path": "references", "sha": ROOT},
                asset,
            ],
        },
        GIT + "blobs/" + MAIN: blob(ROOT if case == "blob" else MAIN, SKILL_TEXT),
        GIT + "blobs/" + NOTES: blob(NOTES, REFERENCE),
    }


@dataclass
class Model:
    env: dict[str, str] = field(default_factory=dict)
    calls: list[dict] = field(default_factory=list)
    participants: list[str] = field(default_factory=list)
    entered: threading.Event = field(default_factory=threading.Event)
    release: threading.Event = field(default_factory=threading.Event)
    git_case: str = ""
    git_paths: list[str] = field(default_factory=list)


@contextmanager
def fixture() -> Iterator[Model]:
    """Record the actual Responses requests without any model key or outbound calls."""
    model = Model()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args: object) -> None:
            pass

        def do_GET(self) -> None:
            model.git_paths.append(self.path)
            if "Authorization" in self.headers:
                self.send_error(403)
                return
            if model.git_case == "redirect" and self.path.startswith(GIT):
                self.send_response(307)
                self.send_header("Location", "/must-not-follow")
                self.end_headers()
                return
            data = git_objects(model.git_case).get(self.path)
            if data is None:
                self.send_error(404)
                return
            body = json.dumps(data).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self) -> None:
            if (
                self.path not in ("/v1/responses", "/v1/chat/completions")
                or "Authorization" in self.headers
            ):
                self.send_error(403)
                return
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            model.calls.append(data)
            if self.path == "/v1/chat/completions":
                import team_engines

                team_engines.chat(self, model, data)
                return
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
            if prompt.startswith("missing-usage-"):
                del result["usage"]
            if prompt.startswith("excess-usage-"):
                result["usage"]["total_tokens"] = 20_000
            if prompt.startswith("incomplete-item-"):
                message["status"] = "in_progress"
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()

            def emit(value: dict) -> None:
                self.wfile.write(b"data: " + json.dumps(value).encode() + b"\n\n")
                self.wfile.flush()

            try:
                if prompt.startswith("mixed-tool-"):
                    emit(
                        {
                            "type": "response.output_item.added",
                            "item": {"type": "function_call", "name": "forbidden"},
                        }
                    )
                if prompt.startswith("split-"):
                    # Split a multibyte character across writes and stop the
                    # stream after a second preview, without a terminal frame.
                    event = json.dumps(
                        {"type": "response.output_text.delta", "delta": "片段"},
                        ensure_ascii=False,
                    ).encode()
                    cut = event.index("片".encode()) + 1
                    self.wfile.write(b"data: " + event[:cut])
                    self.wfile.flush()
                    time.sleep(0.02)
                    self.wfile.write(event[cut:] + b"\r\n\r\n")
                    self.wfile.flush()
                    time.sleep(0.24)
                    emit({"type": "response.output_text.delta", "delta": "续写"})
                    model.entered.set()
                    model.release.wait(10)
                    return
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
        model.env["FUNFLEET_TEAM_GIT_TEST_PORT"] = str(server.server_port)
        model.env["FUNFLEET_TEAM_MODELS"] = "gpt-5.4,codex-test"
        model.env["FUNFLEET_TEAM_MODEL_URL"] = (
            f"http://127.0.0.1:{server.server_port}/v1/responses"
        )
        model.env["FUNFLEET_TEAM_CHAT_URL"] = (
            f"http://127.0.0.1:{server.server_port}/v1/chat/completions"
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


def export_request(room: dict, *messages: dict) -> dict:
    return {
        "generation": room["generation"],
        "messages": [{"id": m["id"], "version": m["version"]} for m in messages],
    }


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
    second = suite.login("bob")
    assert second.cookie != bob.cookie and second.call("GET", room)["unread"] == 7
    with closing(HTTPConnection("127.0.0.1", suite.port, timeout=6)) as stream:
        stream.request("GET", "/api/v2/events", headers={"Cookie": second.cookie})
        with stream.getresponse() as events:
            assert events.status == 200
            first = events.readline()
            assert (
                first.startswith(b"id:")
                and events.readline().strip() == b"data: refresh"
            )
            assert events.readline() == b"\n"
            bob.call("PUT", room + "/receipt", receipt)
            changed = events.readline()
            assert changed.startswith(b"id:") and changed != first
            assert events.readline().strip() == b"data: refresh"
            assert second.call("GET", room)["unread"] == 0
    assert (
        second.call("PUT", room + "/receipt", {**receipt, "seq": sent[0]["seq"]})[
            "last_read_seq"
        ]
        == cursor
    )
    assert bob.call("GET", room)["unread"] == 0
    ref = post(bob, room, "reply", reply_to=ids[0])
    assert ref["reply_to"] == ids[0]
    assert alice.call("GET", room)["unread"] == 1
    export = room + "/export"
    selected = export_request(me, ref, sent[0])
    response, payload = bob.request("POST", export, selected)
    assert "no-store" in response.getheader("Cache-Control")
    data = json.loads(payload)
    assert data["room"] == c["id"] and data["schemaVersion"] == 1
    assert [m["text"] for m in data["messages"]] == ["only-once", "reply"]
    assert all(
        set(m)
        == {"id", "seq", "version", "created", "author_name", "author_kind", "text"}
        for m in data["messages"]
    )
    for messages, status in [
        ([], 400),
        ([ref, ref], 400),
        ([ref] * 33, 400),
        ([ref, past], 404),
        ([ref, hidden], 404),
    ]:
        bob.call("POST", export, export_request(me, *messages), status)
    suite.login("bob", problem="old").call("POST", export, selected, 403)
    suite.anon.call(
        "POST", export, selected, 401, {"Authorization": "Bearer " + suite.owner}
    )
    suite.issuer.offline = True
    try:
        bob.call("POST", export, selected, 503)
    finally:
        suite.issuer.offline = False
    path = room + "/messages/" + ids[0]
    bob.call("PATCH", path, {"version": 1, "text": "spoof"}, 403)
    assert alice.call("PATCH", path, {"version": 1, "text": "changed"})["version"] == 2
    bob.call("POST", export, selected, 409)
    alice.call("DELETE", path + "?version=1", status=409)
    assert alice.call("DELETE", path + "?version=2")["withdrawn"]
    assert not bob.call("GET", path)["text"]
    bob.call("POST", export, export_request(me, bob.call("GET", path)), 409)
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
    transcript = bob.call("POST", export, export_request(me, image))["messages"]
    assert transcript[0]["text"] == "notes" and "attachments" not in transcript[0]
    alice.call("GET", private + "/attachments/" + attachment["id"], status=404)
    alice.call("DELETE", room + "/messages/" + image["id"] + "?version=1")
    bob.call("GET", file, status=404)
    # Real 1x1 PNG. Binary data is absent from chat JSON and fetched separately.
    png = {
        "name": "示例.png",
        "mime": "image/png",
        "data": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=",
    }
    photo = alice.call("POST", room + "/attachments", png)
    download = room + "/attachments/" + photo["id"]
    bob.call("GET", download, status=404)
    bob.call(
        "POST",
        room + "/messages",
        {"client_msg_id": key(), "attachments": [photo["id"]]},
        404,
    )
    picture = post(alice, room, "", attachments=[photo["id"]])
    bob.call("POST", export, export_request(me, picture), 403)
    assert picture["kind"] == "image" and png["data"] not in json.dumps(picture)
    assert bob.call("GET", download)["data"] == png["data"]
    alice.call(
        "POST",
        room + "/messages",
        {"client_msg_id": key(), "attachments": [photo["id"]]},
        404,
    )
    member_path = room + "/members/user/" + bob_id
    bob.call("DELETE", member_path + f"?version={c['version']}")
    bob.call("POST", export, export_request(me, ref), 404)
    bob.call("GET", download, status=404)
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
    bob.call("POST", export, export_request(me, ref), 409)
    bob.call("POST", export, export_request(joined, ref), 404)
    assert not bob.call("GET", room + "/messages")["messages"]
    bob.call("GET", download, status=404)
    alice.call("DELETE", room + "/messages/" + picture["id"] + "?version=1")
    alice.call("GET", download, status=404)
    bob.call("PUT", room + "/receipt", receipt, 409)
    alice.call("DELETE", room + f"?version={joined['version']}")
    bob.call("GET", room, status=404)
    print(
        "2A06 selected text export verified across versions, sessions, memberships and attachment boundaries",
        flush=True,
    )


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


def check_reply_context(suite: Suite, room: str) -> None:
    alice, bob = suite.alice, suite.bob
    topic = key()
    parent = post(alice, room, key(), topic=topic)
    for _ in range(24):
        tail = post(bob, room, key(), topic=topic)
    trigger = post(
        bob, room, key(), mentions=["codex"], reply_to=parent["id"], topic=topic
    )
    inspect_discussion(alice, room, trigger["id"], "completed")
    payload = json.loads(suite.model.calls[-1]["input"])
    assert payload["speaker"]["id"] == "codex"
    assert payload["reply_to"]["text"] == parent["text"]
    assert parent["id"] not in {m["id"] for m in payload["history"]}
    for source, original in [
        (payload["reply_to"], parent),
        (payload["request_source"], trigger),
        (payload["history"][-1], tail),
    ]:
        for key_name in ["id", "version", "author_id", "author_name", "author_kind"]:
            assert source[key_name] == original[key_name]
    rows = alice.call("GET", room + "/messages?topic=" + topic)["messages"]
    reply = next(m for m in rows if m["reply_to"] == trigger["id"])
    alice.call("DELETE", room + "/messages/" + parent["id"] + "?version=1")
    assert bob.call("GET", room + "/messages/" + reply["id"])["withdrawn"]
    assert (
        bob.call("GET", room + "/messages/" + trigger["id"])["text"] == trigger["text"]
    )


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
    for prefix, reason in [
        ("missing-usage-", "METERING_UNAVAILABLE"),
        ("excess-usage-", "BUDGET_EXHAUSTED"),
        ("incomplete-item-", "INCOMPLETE"),
        ("mixed-tool-", "UNSAFE_OUTPUT"),
    ]:
        message = post(bob, room1, prefix + key(), mentions=["codex"], topic=key())
        failed = inspect_discussion(bob, room1, message["id"], "failed")
        assert (
            failed["reason"] == reason
            and not failed["preview"]
            and failed["calls"] == 1
        )
        if prefix == "excess-usage-":
            assert failed["tokens"] == failed["turns"][0]["used"] == 20_000
        else:
            assert failed["tokens"] == failed["turns"][0]["reserved"]
        assert (
            len(
                alice.call("GET", room1 + "/messages?topic=" + message["topic"])[
                    "messages"
                ]
            )
            == 1
        )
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
    check_reply_context(suite, room1)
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
    hidden = key()
    private = post(alice, room1, hidden)
    details = alice.call("GET", room1)
    assert details["internal"]
    updated = alice.call(
        "PATCH", room1, {"version": details["version"], "allow_model": True}
    )
    accepted = post(alice, room1, key(), mentions=["codex"], reply_to=private["id"])
    restricted = inspect_discussion(alice, room1, accepted["id"], "completed")
    payload = model.calls[-1]["input"]
    assert private["id"] not in payload and "reply_to" not in json.loads(payload)
    assert (
        accepted["text"] in payload and marker not in payload and hidden not in payload
    )
    reply = next(
        entry
        for entry in bob.call("GET", room1 + "/messages")["messages"]
        if entry["reply_to"] == accepted["id"]
    )
    alice.call(
        "POST",
        f"/api/v2/projects/{details['project_id']}/members",
        {"user": bob_id, "role": "viewer"},
    )
    assert not bob.call("GET", room1)["internal"]
    bob.call(
        "POST", room1 + "/export", export_request(bob.call("GET", room1), accepted), 403
    )
    redacted = bob.call("GET", DISCUSSIONS + "/" + restricted["id"])
    assert not redacted["turns"] and redacted["preview"] is None
    bob.call("GET", room1 + "/messages/" + reply["id"], status=404)
    filtered = bob.call("GET", room1 + f"/events?after={reply['seq'] - 1}&limit=1")
    assert not filtered["events"] and filtered["next"] == reply["seq"]
    assert reply["id"] not in json.dumps(bob.call("GET", room1 + "/events"))
    assert reply["id"] not in json.dumps(bob.call("GET", room1 + "/messages"))
    alice.call("PATCH", room1, {"version": updated["version"], "external": "full"})
    current = post(alice, room1, key(), mentions=["codex"])
    inspect_discussion(alice, room1, current["id"], "completed")
    payload = model.calls[-1]["input"]
    assert current["text"] in payload and accepted["text"] not in payload
    assert hidden not in payload and "Reply once" not in payload


def run(suite: Suite) -> None:
    bob_id = suite.bob.call("GET", "/api/v2/me")["id"]
    check_history(suite, bob_id)
    check_discussion(suite, bob_id)
    check_git_import(suite, bob_id)
    agents = check_catalog(suite, bob_id)
    check_memory(suite, bob_id, agents)
    for mode in ["mention", "host", "active"]:
        check_mode(suite, bob_id, agents, mode)
    check_source_invalidation(suite, bob_id, agents)


SKILLS = "/api/v2/skills"
AGENTS = "/api/v2/agents"
ROLES = "/api/v2/roles"
MEMORIES = "/api/v2/memories"


def asset_action(
    client: Client, collection: str, asset: dict, action: str, **payload: object
) -> dict:
    return client.call(
        "POST",
        collection + "/" + asset["id"] + "/action",
        {"version": asset["version"], "action": action, **payload},
    )


def check_git_import(suite: Suite, bob_id: str) -> None:
    alice, bob, model = suite.alice, suite.bob, suite.model
    request = {
        "name": "Git review",
        "scope": "space",
        "source": "git",
        "repository": "https://github.com/example/skills",
        "commit": COMMIT,
        "path": "review/SKILL.md",
    }
    model.git_paths.clear()
    for override in [
        {"repository": "https://127.0.0.1/org/skills"},
        {"commit": "main"},
        {"path": "../SKILL.md"},
        {"path": 42},
        {"content": "substitution"},
        {"files": []},
    ]:
        bob.call("POST", SKILLS, {**request, **override}, 400)
    assert not model.git_paths
    for case in [
        "redirect",
        "commit",
        "directory",
        "tree",
        "truncated",
        "link",
        "exec",
        "submodule",
        "outside",
        "unsafe",
        "collision",
        "large",
        "size",
        "blob",
    ]:
        model.git_case = case
        model.git_paths.clear()
        bob.call("POST", SKILLS, request, 503 if case == "redirect" else 400)
        assert model.git_paths and "/must-not-follow" not in model.git_paths
        if case not in ("size", "blob"):
            assert not any("/blobs/" in path for path in model.git_paths), case
    model.git_case = ""
    model.git_paths.clear()
    assert not alice.call("GET", SKILLS + "?q=Git")["skills"]
    draft = bob.call("POST", SKILLS, request)
    assert model.git_paths == list(git_objects(""))
    assert draft["status"] == "draft" and draft["commit"] == COMMIT
    assert draft["content"] == SKILL_TEXT and draft["files"] == [
        {"path": "references/notes.md", "content": REFERENCE}
    ]
    pinned = {"id": draft["id"], "version": 1, "policy": "always"}
    profile = {"name": "Git reviewer", "scope": "space", "skills": [pinned]}
    alice.call("POST", AGENTS, profile, 404)
    asset_action(alice, SKILLS, draft, "publish")
    agent = alice.call("POST", AGENTS, profile)
    room = project_room(suite, bob_id, [agent["id"]])
    path = room + "/agents/" + agent["id"] + "/preview"
    preview = bob.call("GET", path)["skills"][0]
    assert preview["source"] == "git" and preview["digest"] == draft["digest"]
    changed = bob.call(
        "PATCH",
        SKILLS + "/" + draft["id"],
        {"version": 1, "content": "manually edited"},
    )
    assert (
        changed["source"] == "manual"
        and "commit" not in changed
        and "repository" not in changed
    )
    assert bob.call("GET", path)["skills"][0] == preview
    print(
        "4A02 loopback Git imported the pinned subtree, rejected redirects, unsafe paths and object mismatches, pinned reviewed version retained",
        flush=True,
    )


def check_transfer(suite: Suite, project: str, bob_id: str) -> None:
    alice, bob = suite.alice, suite.bob
    alice_id = alice.call("GET", "/api/v2/me")["id"]
    guest_id = suite.login("guest").call("GET", "/api/v2/me")["id"]
    draft = bob.call(
        "POST", SKILLS, {"scope": "space", "name": "handoff", "content": key()}
    )
    path = SKILLS + "/" + draft["id"]
    action = {"action": "transfer", "version": 1, "owner_id": alice_id}
    suite.login("bob", problem="old").call("POST", path + "/action", action, 403)
    for receiver, status in [(bob_id, 403), (guest_id, 403), (key(), 404)]:
        bob.call("POST", path + "/action", {**action, "owner_id": receiver}, status)
    bob.call("POST", path + "/action", {**action, "version": 2}, 409)
    assert bob.call("POST", path + "/action", action) == {
        "id": draft["id"],
        "owner_id": alice_id,
        "version": 1,
    }
    bob.call("GET", path, status=404)
    bob.call("GET", path + "/versions", status=404)
    bob.call("POST", path + "/action", action, 404)
    assert alice.call("GET", path)["content"] == draft["content"]
    assert asset_action(alice, SKILLS, draft, "publish")["owner_id"] == alice_id
    assert bob.call("GET", path)["status"] == "published"

    agent = alice.call(
        "POST", AGENTS, {"name": "handoff", "scope": "project", "project_id": project}
    )
    path = AGENTS + "/" + agent["id"]
    receipt = asset_action(alice, AGENTS, agent, "transfer", owner_id=bob_id)
    assert receipt["id"] == agent["id"] and receipt["owner_id"] == bob_id
    change = {"version": 1, "name": "new owner"}
    alice.call("PATCH", path, change, 403)
    assert bob.call("PATCH", path, change)["version"] == 2
    private = alice.call("POST", AGENTS, {"name": "personal"})
    alice.call(
        "POST",
        AGENTS + "/" + private["id"] + "/action",
        {**action, "owner_id": bob_id},
        403,
    )
    print(
        "4A02–03 draft and Agent ownership transferred, former access rechecked",
        flush=True,
    )


def check_agent_scope(suite: Suite, project: str, agent: dict, direct: dict) -> None:
    alice, bob = suite.alice, suite.bob
    path = AGENTS + "/" + agent["id"]
    share = {"scope": "space", "version": 1}
    alice.call("PATCH", path, share, 409)
    alice.call("DELETE", f"{ROOMS}/{direct['id']}?version={direct['version']}")
    marker = key()
    template = alice.call("POST", ROLES, {"name": "private", "persona": marker})
    alice.call(
        "PATCH", path, {"version": 1, "role_id": template["id"], "persona": marker}
    )
    # A personal Agent cannot own shared project knowledge. Keep an actual
    # private note to check it is retired on both subsequent scope changes.
    alice.call(
        "POST",
        MEMORIES,
        {
            "scope": "project",
            "target_id": project,
            "agent_id": agent["id"],
            "text": marker,
        },
        404,
    )
    note = alice.call(
        "POST", MEMORIES, {"scope": "user", "agent_id": agent["id"], "text": marker}
    )
    alice.call("PATCH", path, share, 409)
    alice.call("PATCH", path, {**share, "version": 2}, 403)
    bob.call("GET", path, status=404)
    assert alice.call("GET", MEMORIES + "/" + note["id"])["text"] == marker
    public = alice.call(
        "PATCH",
        path,
        {
            **share,
            "version": 2,
            "role_id": None,
            "role_version": None,
            "persona": "Public role",
        },
    )
    assert public["id"] == agent["id"] and public["version"] == 3
    assert bob.call("GET", path)["persona"] == "Public role"
    for user in (alice, bob):
        history = user.call("GET", path + "/versions")
        assert [v["version"] for v in history["versions"]] == [3]
        assert marker not in json.dumps(history)
        assert not user.call("GET", MEMORIES + "?agent_id=" + agent["id"])["memories"]
        user.call("GET", MEMORIES + "/" + note["id"], status=404)
    alice.call(
        "POST",
        path + "/action",
        {
            "version": 3,
            "action": "rollback",
            "target_version": 2,
        },
        404,
    )
    internal = {"version": 3, "scope": "project", "project_id": project}
    bob.call("PATCH", path, internal, 403)
    updated = alice.call("PATCH", path, internal)
    assert updated["project_id"] == project and updated["version"] == 4
    individual = {"version": 4, "scope": "personal", "project_id": None}
    assert alice.call("PATCH", path, individual)["project_id"] is None
    bob.call("GET", path, status=404)
    assert not alice.call("GET", MEMORIES + "?agent_id=" + agent["id"])["memories"]
    developer = bob.call(
        "POST",
        AGENTS,
        {
            "name": "project-only",
            "scope": "project",
            "project_id": project,
        },
    )
    bob.call("PATCH", AGENTS + "/" + developer["id"], share, 403)
    print(
        "4A03 scope changes preserve identity and isolate previous versions and memories",
        flush=True,
    )


def check_catalog(suite: Suite, bob_id: str) -> list[str]:
    alice, bob = suite.alice, suite.bob
    first_marker, second_marker = key(), key()
    sample = {
        "name": "architecture",
        "source": "local",
        "scope": "space",
        "category": "review",
        "content": first_marker,
        "path": "SKILL.md",
        "files": [{"path": "references/notes.md", "content": "Only plain text"}],
    }
    for invalid in [
        {"path": "../SKILL.md"},
        {"files": [{"path": "install.sh", "content": "exit"}]},
        {"files": [{"path": "data.txt", "content": "data", "link": "outside"}]},
        {"content": "[external](https://example.invalid/)"},
        {"content": "---\nrequires: [shell]\n---\nNo"},
        {"dependencies": ["missing"]},
        {"content": "X" * 100_000},
    ]:
        alice.call("POST", SKILLS, {**sample, **invalid}, 400)
    for repo, commit in [
        ("https://127.0.0.1/org/repo", "a" * 40),
        ("https://github.com/example/skill", "main"),
    ]:
        alice.call(
            "POST",
            SKILLS,
            {"name": "pinned", "source": "git", "repository": repo, "commit": commit},
            400,
        )
    personal = alice.call("POST", SKILLS, {**sample, "scope": "personal"})
    bob.call("GET", SKILLS + "/" + personal["id"], status=404)
    private_agent = alice.call(
        "POST", AGENTS, {"scope": "personal", "name": "my notes"}
    )
    member = {"kind": "agent", "id": private_agent["id"]}
    alice.call(
        "POST", ROOMS, {"name": "not shared", "kind": "group", "members": [member]}, 403
    )
    private_room = alice.call(
        "POST", ROOMS, {"name": "my notes", "kind": "direct", "members": [member]}
    )
    assert private_agent["id"] in {user["id"] for user in private_room["members"]}
    bob.call("GET", ROOMS + "/" + private_room["id"], status=404)
    group = alice.call("POST", ROOMS, {"name": "new group", "kind": "group"})
    alice.call(
        "POST",
        ROOMS + "/" + group["id"] + "/members",
        {**member, "version": group["version"]},
        403,
    )
    project_room_path = project_room(suite, bob_id, [])
    project_room_info = alice.call("GET", project_room_path)
    project = project_room_info["project_id"]
    check_transfer(suite, project, bob_id)
    check_agent_scope(suite, project, private_agent, private_room)
    project_skill = asset_action(
        alice,
        SKILLS,
        alice.call(
            "POST",
            SKILLS,
            {
                **sample,
                "name": "project limits",
                "scope": "project",
                "project_id": project,
            },
        ),
        "publish",
    )
    project_pin = {"id": project_skill["id"], "version": 1, "policy": "always"}
    alice.call(
        "POST",
        AGENTS,
        {"scope": "space", "name": "public", "skills": [project_pin]},
        403,
    )
    project_agent = alice.call(
        "POST",
        AGENTS,
        {
            "scope": "project",
            "project_id": project,
            "name": "confidential",
            "skills": [project_pin],
        },
    )
    alice.call(
        "POST",
        project_room_path + "/members",
        {
            "kind": "agent",
            "id": project_agent["id"],
            "version": project_room_info["version"],
        },
    )
    assert "confidential" in json.dumps(bob.call("GET", project_room_path))
    assert (
        bob.call("GET", SKILLS + "/" + project_skill["id"])["content"] == first_marker
    )
    project_preview = project_room_path + "/agents/" + project_agent["id"] + "/preview"
    assert bob.call("GET", project_preview)["skills"][0]["id"] == project_skill["id"]
    alice.call(
        "POST",
        f"/api/v2/projects/{project}/members",
        {"user": bob_id, "role": "viewer"},
    )
    bob.call("GET", AGENTS + "/" + project_agent["id"], status=404)
    bob.call("GET", SKILLS + "/" + project_skill["id"], status=404)
    bob.call("GET", project_preview, status=404)
    alice.call("GET", project_preview, status=403)
    assert project_agent["id"] not in json.dumps(bob.call("GET", project_room_path))
    # The organizer cannot propose a project-only assistant to this audience,
    # even if the initiating owner normally has access to its catalog entry.
    info = alice.call("GET", project_room_path)
    info = alice.call(
        "POST",
        project_room_path + "/members",
        {"version": info["version"], "kind": "agent", "id": "codex"},
    )
    alice.call(
        "PATCH",
        project_room_path,
        {"version": info["version"], "mode": "host", "host_id": "codex"},
    )
    suite.model.participants = [project_agent["id"]]
    request = post(alice, project_room_path, "only explicitly authorized participants")
    alice.call(
        "POST",
        DISCUSSIONS,
        {"conversation_id": info["id"], "trigger_id": request["id"], "mode": "host"},
    )
    rejected = inspect_discussion(alice, project_room_path, request["id"], "failed")
    assert rejected["reason"] == "INVALID_PROPOSAL" and rejected["calls"] == 1
    assert project_agent["id"] not in json.dumps(suite.model.calls[-1])
    assert project_skill["id"] not in json.dumps(suite.model.calls[-1])
    assert first_marker not in json.dumps(suite.model.calls[-1])
    suite.model.participants = []
    skill = bob.call("POST", SKILLS, sample)
    assert skill["status"] == "draft" and len(skill["digest"]) == 64
    pin = {"id": skill["id"], "version": 1, "policy": "always"}
    alice.call("POST", AGENTS, {"name": "premature", "skills": [pin]}, 404)
    bob.call(
        "POST",
        SKILLS + "/" + skill["id"] + "/action",
        {"action": "publish", "version": 1},
        403,
    )
    skill = asset_action(alice, SKILLS, skill, "publish")
    assert skill["status"] == "published"
    matches = alice.call("GET", SKILLS + "?q=architecture&category=review&scope=space")[
        "skills"
    ]
    assert [s["id"] for s in matches] == [skill["id"]]
    manual = asset_action(
        alice,
        SKILLS,
        alice.call(
            "POST",
            SKILLS,
            {"name": "special", "content": "MANUAL_LOGIC", "scope": "space"},
        ),
        "publish",
    )
    demand = asset_action(
        alice,
        SKILLS,
        alice.call(
            "POST",
            SKILLS,
            {
                "name": "database",
                "tags": ["数据库"],
                "content": "DEMAND_LOGIC",
                "scope": "space",
            },
        ),
        "publish",
    )
    pins = [
        pin,
        {"id": manual["id"], "version": 1, "policy": "manual"},
        {"id": demand["id"], "version": 1, "policy": "demand"},
    ]
    alice.call(
        "POST", ROLES, {"name": "conflict", "scope": "space", "skills": [pin, pin]}, 409
    )
    role = alice.call(
        "POST",
        ROLES,
        {
            "name": "engineer",
            "scope": "space",
            "persona": "架构和数据库设计",
            "rules": "cite facts",
            "skills": pins,
        },
    )
    profile = {
        "name": "老王",
        "scope": "space",
        "role_id": role["id"],
        "role_version": 1,
        "proactive": True,
        "model": "codex-test",
    }
    agents = [alice.call("POST", AGENTS, profile) for _ in range(3)]
    ids = [agent["id"] for agent in agents]
    assert len(set(ids)) == 3 and all(agent["skills"] == pins for agent in agents)
    other = alice.call("POST", AGENTS, {**profile, "model": "not-enabled"})
    blocked_room = project_room(suite, bob_id, [other["id"]])
    calls = len(suite.model.calls)
    trigger = post(alice, blocked_room, key(), mentions=[other["id"]])
    denied = inspect_discussion(alice, blocked_room, trigger["id"], "failed")
    assert denied["reason"] == "MODEL_NOT_ALLOWED" and len(suite.model.calls) == calls
    agent = agents[0]
    renamed = alice.call(
        "PATCH", AGENTS + "/" + ids[0], {"version": 1, "name": "reviewer"}
    )
    assert renamed["id"] == agent["id"] and renamed["version"] == 2
    restored = asset_action(alice, AGENTS, renamed, "rollback", target_version=1)
    assert (
        restored["name"] == agent["name"]
        and restored["version"] == 3
        and restored["id"] == ids[0]
    )
    updated = bob.call(
        "PATCH", SKILLS + "/" + skill["id"], {"version": 1, "content": second_marker}
    )
    assert updated["status"] == "draft" and updated["published_version"] == 1
    impact = alice.call("GET", SKILLS + "/" + skill["id"] + "/versions")
    assert {r["id"] for r in impact["references"]}.issuperset(ids)
    assert (
        impact["diff"]["before"]["content"] == first_marker
        and impact["diff"]["after"]["content"] == second_marker
    )
    latest = asset_action(alice, SKILLS, updated, "publish")
    room = project_room(suite, bob_id, ids)
    path = room + "/agents/" + ids[0] + "/preview"
    assert [s["loaded"] for s in alice.call("GET", path)["skills"]] == [
        True,
        False,
        False,
    ]
    preview = alice.call(
        "POST", path, {"text": "数据库如何设计？", "skills": [manual["id"]]}
    )
    assert [s["loaded"] for s in preview["skills"]] == [True, True, True]
    alice.call("POST", path, {"text": "test", "skills": [key()]}, 422)
    trigger = post(
        bob, room, "数据库如何设计？", mentions=[ids[0]], skills=[manual["id"]]
    )
    outcome = inspect_discussion(alice, room, trigger["id"], "completed")
    assert (
        outcome["turns"][0]["version"] == 3
        and outcome["turns"][0]["model"] == "codex-test"
    )
    payload = suite.model.calls[-1]["input"]
    assert first_marker in payload and second_marker not in payload
    assert "DEMAND_LOGIC" in payload and "MANUAL_LOGIC" in payload
    recovered = asset_action(alice, SKILLS, latest, "rollback", target_version=1)
    assert recovered["version"] == 3 and recovered["content"] == first_marker
    asset_action(alice, SKILLS, recovered, "disable")
    bob.call("GET", path, status=422)
    asset_action(alice, SKILLS, recovered, "enable")
    assert alice.call("GET", path)["skills"][0]["version"] == 1
    asset_action(alice, SKILLS, personal, "archive")
    return ids


def check_memory(suite: Suite, bob_id: str, ids: list[str]) -> None:
    from urllib.parse import quote

    alice, bob = suite.alice, suite.bob
    room = project_room(suite, bob_id, ids)
    details = alice.call("GET", room)
    source = post(alice, room, "积分兑换后限制退款")
    record = {
        "scope": "group",
        "agent_id": ids[0],
        "target_id": details["id"],
        "source_id": source["id"],
        "source_version": source["version"],
        "text": "积分兑换后不退积分",
        "kind": "relationship",
    }
    alice.call(
        "POST", MEMORIES, {**record, "source_version": source["version"] + 1}, 409
    )
    alice.call("POST", MEMORIES, {**record, "source_id": None}, 400)
    fact = alice.call("POST", MEMORIES, record)
    assert fact["source_version"] == source["version"]
    path = MEMORIES + "/" + fact["id"]
    assert bob.call("GET", path)["source_id"] == source["id"]
    results = bob.call("GET", MEMORIES + "?q=" + quote("兑换"))["memories"]
    assert fact["id"] in {entry["id"] for entry in results}
    assert not bob.call("GET", MEMORIES + "?agent_id=" + ids[1])["memories"]
    bob.call("PATCH", path, {"version": 1, "action": "edit", "text": "wrong"}, 403)
    corrected = alice.call(
        "PATCH", path, {"version": 1, "action": "edit", "text": "以订单退款规则为准"}
    )
    assert corrected["version"] == 2
    personal = alice.call(
        "POST",
        MEMORIES,
        {"scope": "user", "agent_id": ids[0], "text": "PRIVATE " + key()},
    )
    bob.call("GET", MEMORIES + "/" + personal["id"], status=404)
    project = alice.call(
        "POST",
        MEMORIES,
        {
            "scope": "project",
            "agent_id": ids[0],
            "target_id": details["project_id"],
            "text": "internal " + key(),
        },
    )
    preview = room + "/agents/" + ids[0] + "/preview"
    relevant = bob.call("GET", preview)["memory_ids"]
    assert (
        fact["id"] in relevant
        and project["id"] in relevant
        and personal["id"] not in relevant
    )
    direct = alice.call(
        "POST",
        ROOMS,
        {
            "kind": "direct",
            "name": "private assistant",
            "members": [{"kind": "agent", "id": ids[0]}],
        },
    )
    session = alice.call(
        "POST",
        MEMORIES,
        {
            "scope": "session",
            "agent_id": ids[0],
            "target_id": direct["id"],
            "text": "Only this conversation",
        },
    )
    private = alice.call(
        "GET", ROOMS + "/" + direct["id"] + "/agents/" + ids[0] + "/preview"
    )["memory_ids"]
    assert (
        personal["id"] in private
        and session["id"] in private
        and fact["id"] not in private
    )
    alice.call("DELETE", room + "/messages/" + source["id"] + "?version=1")
    bob.call("GET", path, status=404)
    assert fact["id"] not in alice.call("GET", preview)["memory_ids"]
    proposal = alice.call(
        "POST",
        MEMORIES,
        {
            "scope": "self",
            "agent_id": ids[0],
            "kind": "experience",
            "text": "requires review",
        },
    )
    assert (
        proposal["status"] == "pending"
        and proposal["id"] not in alice.call("GET", preview)["memory_ids"]
    )
    change = MEMORIES + "/" + proposal["id"]
    for rejected_text in [
        "password=example",
        'authorization : "example"',
        '{"client_secret" : "example"}',
        "Access_Token = example",
        "临时密钥：示例",
        "Bearer\texample",
        "-----BEGIN PRIVATE KEY-----",
    ]:
        alice.call(
            "PATCH",
            change,
            {"version": 1, "action": "approve", "text": rejected_text},
            400,
        )
    approved = alice.call(
        "PATCH",
        change,
        {"version": 1, "action": "approve", "text": "Check idempotency"},
    )
    assert approved["status"] == "active"
    assert proposal["id"] in alice.call("GET", preview)["memory_ids"]
    duplicate = asset_action(
        alice, AGENTS, alice.call("GET", AGENTS + "/" + ids[0]), "copy"
    )
    assert not alice.call("GET", MEMORIES + "?agent_id=" + duplicate["id"])["memories"]
    alice.call("PATCH", change, {"version": 2, "action": "forget"})
    alice.call("GET", change, status=404)
    suggestion = alice.call(
        "POST",
        MEMORIES,
        {"scope": "self", "agent_id": ids[0], "kind": "skill", "text": "candidate"},
    )
    rejected = alice.call(
        "PATCH", MEMORIES + "/" + suggestion["id"], {"version": 1, "action": "reject"}
    )
    assert (
        rejected["status"] == "rejected"
        and suggestion["id"] not in alice.call("GET", preview)["memory_ids"]
    )
    source = post(alice, room, "Old source")
    old = alice.call("POST", MEMORIES, {**record, "source_id": source["id"]})
    current = alice.call("GET", room)
    alice.call("DELETE", room + f"/members/user/{bob_id}?version={current['version']}")
    current = alice.call("GET", room)
    alice.call(
        "POST",
        room + "/members",
        {"version": current["version"], "kind": "user", "id": bob_id},
    )
    bob.call("GET", MEMORIES + "/" + old["id"], status=404)
    assert old["id"] not in alice.call("GET", preview)["memory_ids"]
    current = alice.call("GET", room)
    alice.call("PATCH", room, {"external": "full", "version": current["version"]})
    assert project["id"] not in alice.call("GET", preview)["memory_ids"]


def check_source_invalidation(suite: Suite, bob_id: str, agents: list[str]) -> None:
    from urllib.parse import quote

    room = project_room(suite, bob_id, ["codex", *agents[:2]])
    topic = key()
    marker = "核对积分兑换与退款规则-" + key()
    original = post(suite.alice, room, "积分用于抵扣", topic=key())
    data = {
        "scope": "group",
        "target_id": room.split("/")[-1],
        "agent_id": "codex",
        "source_id": original["id"],
        "source_version": original["version"],
        "text": marker,
    }
    memory = suite.alice.call("POST", MEMORIES, data)
    search = MEMORIES + "?agent_id=codex&q=" + quote("积分兑换")
    assert [r["id"] for r in suite.bob.call("GET", search)["memories"]] == [
        memory["id"]
    ]

    def answer(agent: str, subject: str) -> dict:
        trigger = post(
            suite.bob, room, "check-" + key(), mentions=[agent], topic=subject
        )
        inspect_discussion(suite.bob, room, trigger["id"], "completed")
        rows = suite.alice.call("GET", room + "/messages?topic=" + subject)["messages"]
        return next(row for row in rows if row["reply_to"] == trigger["id"])

    first = answer("codex", topic)
    assert marker in suite.model.calls[-1]["input"]
    second = answer(agents[0], topic)
    assert (
        marker not in suite.model.calls[-1]["input"]
        and first["text"] in suite.model.calls[-1]["input"]
    )
    manual = post(suite.alice, room, "人工独立意见", topic=topic, reply_to=second["id"])
    independent = answer(agents[1], key())
    cursor_room = project_room(suite, bob_id, [])
    checkpoint = post(suite.alice, cursor_room, "before reset")
    previous = suite.bob.call("GET", cursor_room)
    end = checkpoint["seq"] + 4100
    # Model an older v1 database that has turn records, but no reverse index.
    # Repeat login because upstream grants never survive a real Hub restart.
    suite.stop()
    with closing(suite.db()) as db:
        sql = "SELECT kind,source,reply FROM im_reply_inputs ORDER BY kind,source,reply"
        inputs = db.execute(sql).fetchall()
        assert ("memory", memory["id"], first["id"]) in inputs
        assert ("message", first["id"], second["id"]) in inputs
        db.execute("DROP TABLE im_reply_inputs")
        # Advance the actual events table beyond the 4,096-event cursor
        # window without bypassing the user-facing message rate limit.
        db.executemany(
            "INSERT INTO im_events(room,seq,kind) VALUES(?,?,'settings')",
            ((previous["id"], n) for n in range(checkpoint["seq"] + 1, end + 1)),
        )
        db.execute("UPDATE im_rooms SET seq=? WHERE id=?", (end, previous["id"]))
        db.commit()
    suite.restart()
    suite.alice = alice = suite.login("alice")
    suite.bob = bob = suite.login("bob")
    with closing(suite.db()) as db:
        assert db.execute(sql).fetchall() == inputs
    latest = post(alice, cursor_room, "after reset")
    reset = bob.call(
        "GET",
        cursor_room
        + f"/events?after={checkpoint['seq']}&generation={previous['generation']}&limit=3",
    )
    assert reset["reset"] and reset["next"] == latest["seq"] and not reset["more"]
    assert [event["seq"] for event in reset["events"]] == [end - 1, end, end + 1]
    assert reset["events"][-1]["message"] == latest
    assert bob.call("GET", cursor_room + "/messages")["messages"] == [
        checkpoint,
        latest,
    ]
    assert not bob.call("GET", cursor_room + f"/events?after={latest['seq']}")["events"]
    print(
        "3A04 hidden event advanced cursor, 4100-event gap recovered after Hub restart",
        flush=True,
    )
    before = bob.call("GET", room)["seq"]
    alice.call("DELETE", room + "/messages/" + original["id"] + "?version=1")
    events = bob.call("GET", room + f"/events?after={before}")["events"]
    assert {e["message"]["id"] for e in events if e["kind"] == "withdraw"} == {
        original["id"],
        first["id"],
        second["id"],
    }
    bob.call("GET", MEMORIES + "/" + memory["id"], status=404)
    assert not bob.call("GET", search)["memories"]
    for m in [first, second]:
        visible = bob.call("GET", room + "/messages/" + m["id"])
        assert visible["withdrawn"] and not visible["text"] and visible["version"] == 2
    for m in [manual, independent]:
        assert bob.call("GET", room + "/messages/" + m["id"])["text"] == m["text"]
    assert [
        m["id"] for m in bob.call("GET", room + "/messages?q=Reply")["messages"]
    ] == [independent["id"]]
    assert "reply.invalidate" in json.dumps(alice.call("GET", "/api/v2/audit"))
    answer("codex", topic)
    payload = suite.model.calls[-1]["input"]
    assert (
        marker not in payload
        and first["text"] not in payload
        and manual["text"] in payload
    )
    # A manual correction/forget must purge only the replies that read it.
    note = alice.call(
        "POST",
        MEMORIES,
        {
            "scope": "group",
            "target_id": data["target_id"],
            "agent_id": "codex",
            "text": marker,
        },
    )
    path = MEMORIES + "/" + note["id"]
    previous = answer("codex", key())
    assert marker in suite.model.calls[-1]["input"]
    alice.call("PATCH", path, {"version": 1, "action": "edit", "text": "已更正"})
    assert bob.call("GET", room + "/messages/" + previous["id"])["withdrawn"]
    current = answer("codex", key())
    assert (
        "已更正" in suite.model.calls[-1]["input"]
        and marker not in suite.model.calls[-1]["input"]
    )
    alice.call("PATCH", path, {"version": 2, "action": "forget"})
    assert bob.call("GET", room + "/messages/" + current["id"])["withdrawn"]
    print(
        "4A05 exact Chinese search, v1 reverse index rebuild, source withdrawal, indirect reply invalidation, correction and forgetting verified",
        flush=True,
    )


def check_task_memory(suite: Suite) -> None:
    """Run after the task suite's initial empty-list check. No Runner is started."""
    from team_tasks import confirm, resource

    alice, bob = suite.alice, suite.bob
    bob_id = bob.call("GET", "/api/v2/me")["id"]
    room = project_room(suite, bob_id, ["codex"])
    source = post(alice, room, "原始边界")
    request, _, _ = resource(suite, room.split("/")[-1], [source["id"]])
    proposal = alice.call("POST", "/api/v2/proposals", request)
    task = confirm(alice, proposal)
    path = "/api/v2/tasks/" + task
    detail = alice.call("GET", path)
    alice.call("POST", path + "/cancel", {"generation": detail["generation"]})
    body = {
        "agent_id": "codex",
        "scope": "task",
        "target_id": task,
        "text": "仅限已核实的原任务",
    }
    alice.call("POST", MEMORIES, {**body, "target_id": key()}, 404)
    bob.call("POST", MEMORIES, body, 404)
    note = alice.call("POST", MEMORIES, body)
    target = MEMORIES + "/" + note["id"]
    assert alice.call("GET", target)["target_id"] == task
    assert (
        note["id"]
        not in alice.call("GET", room + "/agents/codex/preview")["memory_ids"]
    )
    bob.call("GET", target, status=404)
    bob.call("PATCH", target, {"action": "forget", "version": 42}, 404)
    members = "/api/v2/projects/" + request["project"] + "/members"
    alice.call("POST", members, {"user": bob_id, "role": "admin"})
    assert bob.call("GET", target)["id"] == note["id"]
    recipient = ROOMS + "/" + request["recipient"]
    version = alice.call("GET", recipient)["version"]
    alice.call("DELETE", recipient + f"/members/user/{bob_id}?version={version}")
    bob.call("GET", target, status=404)
    version = alice.call("GET", recipient)["version"]
    alice.call(
        "POST",
        recipient + "/members",
        {"kind": "user", "id": bob_id, "version": version},
    )
    bob.call("GET", target, status=404)
    alice.call(
        "PATCH",
        room + "/messages/" + source["id"],
        {"version": 1, "text": "边界已变更"},
    )
    alice.call("GET", target, status=404)
    assert note["id"] not in json.dumps(alice.call("GET", MEMORIES + "?scope=task"))
    print(
        "4A05 task facts honor source versions, original result history and project authorization",
        flush=True,
    )


def check_mode(suite: Suite, bob_id: str, agents: list[str], mode: str) -> None:
    alice, bob, model = suite.alice, suite.bob, suite.model
    options = {"mode": mode}
    if mode == "host":
        options["host_id"] = agents[0]
    room = project_room(suite, bob_id, agents, **options)
    model.participants = agents[1:]

    def begin(prefix: str, topic: str, **limits: int) -> str:
        text = f"{prefix}架构讨论 {key()}"
        if mode == "mention":
            return post(alice, room, text, mentions=agents, topic=topic, limits=limits)[
                "id"
            ]
        trigger = post(alice, room, text, topic=topic)["id"]
        data = {
            "conversation_id": room.split("/")[-1],
            "trigger_id": trigger,
            **options,
            **limits,
        }
        record = alice.call("POST", DISCUSSIONS, data)
        assert alice.call("POST", DISCUSSIONS, data)["id"] == record["id"]
        return trigger

    topic = key()
    later = key()
    first_call = len(model.calls)
    model.entered.clear()
    model.release.clear()
    try:
        normal = begin("hold-", topic)
        assert model.entered.wait(5)
        replay = {
            "conversation_id": room.split("/")[-1],
            "trigger_id": normal,
            **options,
        }
        changes = [
            {"budget": 11000},
            {"timeout": 90},
            {"max_calls": 5},
            {"skills": [key()]},
        ]
        if mode == "host":
            changes.append({"host_id": agents[1]})
        for change in changes:
            alice.call("POST", DISCUSSIONS, {**replay, **change}, 409)
        post(bob, room, later, topic=topic)
        active = inspect_discussion(bob, room, normal, "running")
        assert active["can_interject"]
        extra = {
            "client_msg_id": key(),
            "text": "请补查这一项-" + key(),
            "topic": topic,
            "discussion_id": active["id"],
            "discussion_generation": active["generation"],
        }
        serial = bob.call("GET", room)["seq"]
        for override, status in [
            ({"topic": key()}, 409),
            ({"discussion_id": key()}, 409),
            ({"discussion_generation": active["generation"] + 1}, 409),
            ({"discussion_generation": None}, 400),
            ({"mentions": [agents[0]]}, 400),
            ({"reply_to": normal}, 400),
            ({"text": "重" * 700}, 400),
        ]:
            bob.call("POST", room + "/messages", {**extra, **override}, status)
        supplement = bob.call("POST", room + "/messages", extra)
        assert supplement["seq"] == serial + 1
        assert supplement["discussion_id"] == active["id"]
        assert bob.call("POST", room + "/messages", extra) == supplement
    finally:
        model.release.set()
    done = inspect_discussion(alice, room, normal, "completed")
    expected = 4 if mode == "host" else 3
    assert done["calls"] == expected and done["tokens"] == expected * 95
    assert not done["can_interject"]
    assert bob.call("POST", room + "/messages", extra) == supplement
    bob.call("POST", room + "/messages", {**extra, "client_msg_id": key()}, 409)
    assert "supplements" not in json.loads(model.calls[first_call]["input"])
    for call in model.calls[first_call + 1 :]:
        payload = json.loads(call["input"])
        assert payload["supplements"] == [extra["text"]]
        assert payload["supplement_sources"][0]["id"] == supplement["id"]
        assert payload["supplement_sources"][0]["author_id"] == bob_id
    assert all(later not in call["input"] for call in model.calls[first_call:])
    assert "Reply once @codex" in model.calls[-1]["input"]
    payload = json.loads(model.calls[-1]["input"])
    speakers = [m for m in payload["history"] if m["author_kind"] == "agent"]
    assert len({m["author_id"] for m in speakers}) == 2
    assert {m["author_name"] for m in speakers} == {"老王"}
    assert {turn["agent_id"] for turn in done["turns"]} == set(agents)
    assert (
        len(
            [
                m
                for m in bob.call("GET", room + "/messages")["messages"]
                if m["author_kind"] == "agent"
            ]
        )
        == 3
    )
    count = len(model.calls)
    short = begin("budget-", key(), budget=8)
    failed = inspect_discussion(alice, room, short, "failed")
    assert (
        failed["reason"] == "BUDGET_EXHAUSTED"
        and failed["calls"] == 0
        and len(model.calls) == count
    )

    if mode == "host":
        model.participants = ["not-a-member"]
        invalid = begin("not-member-", key())
        rejected = inspect_discussion(alice, room, invalid, "failed")
        assert rejected["reason"] == "INVALID_PROPOSAL"
        assert rejected["tokens"] == rejected["turns"][0]["used"] == 95
        model.participants = agents[1:]
    if mode == "active":
        empty = post(alice, room, key(), topic=key())
        no_match = alice.call(
            "POST",
            DISCUSSIONS,
            {
                "conversation_id": room.split("/")[-1],
                "trigger_id": empty["id"],
                "mode": "active",
            },
        )
        assert no_match["reason"] == "NO_MATCH" and no_match["calls"] == 0

    topic = key()
    before = len(model.calls)
    model.release.clear()
    model.entered.clear()
    try:
        trigger = begin("split-", topic)
        assert model.entered.wait(5)
        deadline = time.monotonic() + 4
        while True:
            active = inspect_discussion(bob, room, trigger, "running")
            if mode == "host":
                assert active["preview"] is None
                break
            if active["preview"] == "片段续写":
                break
            assert time.monotonic() < deadline
            time.sleep(0.05)
        bob.call(
            "POST",
            room + "/messages",
            {
                "client_msg_id": key(),
                "text": "busy",
                "topic": topic,
                "mentions": [agents[0]],
            },
            409,
        )
    finally:
        model.release.set()
    failed = inspect_discussion(alice, room, trigger, "failed")
    assert failed["reason"] == "INCOMPLETE" and failed["preview"] is None
    assert len(model.calls) == before + 1 and failed["calls"] == 1
    assert len(bob.call("GET", room + "/messages?topic=" + topic)["messages"]) == 1

    for reason in ["STOPPED", "TIMEOUT", "AUDIENCE_CHANGED"]:
        topic = key()
        model.entered.clear()
        model.release.clear()
        try:
            trigger = begin("hold-", topic, timeout=2 if reason == "TIMEOUT" else 30)
            assert model.entered.wait(5)
            active = inspect_discussion(alice, room, trigger, "running")
            url = DISCUSSIONS + "/" + active["id"] + "/stop"
            if reason == "STOPPED":
                post(bob, room, "真人插话", topic=topic)
                bob.call("POST", url, {"generation": active["generation"]}, 403)
                alice.call("POST", url, {"generation": active["generation"] + 1}, 409)
                alice.call("POST", url, {"generation": active["generation"]})
            elif reason == "AUDIENCE_CHANGED":
                record = alice.call("GET", room)
                alice.call(
                    "DELETE",
                    room + f"/members/agent/{agents[0]}?version={record['version']}",
                )
            stopped = inspect_discussion(alice, room, trigger, "cancelled", "failed")
            assert stopped["reason"] == reason and stopped["calls"] == 1
            assert not stopped["preview"]
        finally:
            model.release.set()
        final = alice.call("GET", room + "/messages?topic=" + topic)
        assert all(m["author_kind"] == "user" for m in final["messages"])
    print(
        f"4A07–08 {mode} two people, three agents, explicit follow-up, frozen topic, failed stream, timeout, budget, cancellation and revocation verified",
        flush=True,
    )
