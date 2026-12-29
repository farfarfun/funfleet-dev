"""Exercise the v2 channel contract with isolated platform substitutes on Actions."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import subprocess
import threading
import time
import uuid
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from select import select as wait_for_input
from typing import TYPE_CHECKING
from urllib.parse import parse_qs, urlencode, urlsplit

if TYPE_CHECKING:
    from team import Client, Suite


CHANNELS = "/api/v2/channels"
ROOMS = "/api/v2/conversations"
TELEGRAM = "/callbacks/telegram/tg"
DINGTALK = "/callbacks/dingtalk/ding"
PRIVATE_CHAT = 12005863
BOT_ID = 429861


def key() -> str:
    return uuid.uuid4().hex


@dataclass
class Platforms:
    env: dict[str, str] = field(default_factory=dict)
    telegram: list[dict] = field(default_factory=list)
    recalled: list[int] = field(default_factory=list)
    ding: list[dict] = field(default_factory=list)
    wechat: list[dict] = field(default_factory=list)
    replies: list[dict] = field(default_factory=list)
    lock: threading.Condition = field(default_factory=threading.Condition)
    release: threading.Event = field(default_factory=threading.Event)
    release_retry: threading.Event = field(default_factory=threading.Event)
    exchanging: threading.Event = field(default_factory=threading.Event)
    finish_exchange: threading.Event = field(default_factory=threading.Event)
    reject_notice: threading.Event = field(default_factory=threading.Event)
    next_id: int = 80

    def wait(self, text: str, count: int = 1) -> list[dict]:
        def found() -> list[dict]:
            return [m for m in self.telegram if text in m["text"]]

        with self.lock:
            assert self.lock.wait_for(lambda: len(found()) >= count, 12), (
                "No Telegram receipt",
                text,
                count,
            )
            return found()

    def grant(
        self, subject: int = PRIVATE_CHAT, age: int = 0, *, issued: int | None = None
    ) -> str:
        fields = {
            "auth_date": str(int(time.time()) - age if issued is None else issued),
            "query_id": key(),
            "user": json.dumps({"id": subject, "first_name": "Shared name"}),
        }
        payload = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
        salt = hmac.digest(
            b"WebAppData", self.env["FUNFLEET_CHANNEL_TG"].encode(), "sha256"
        )
        fields["hash"] = hmac.new(salt, payload.encode(), hashlib.sha256).hexdigest()
        return urlencode(fields)

    def telegram_headers(self) -> dict[str, str]:
        return {"X-Telegram-Bot-Api-Secret-Token": self.env["FUNFLEET_CHANNEL_HOOK"]}

    def ding_headers(self, age: int = 0) -> dict[str, str]:
        stamp = str(int((time.time() - age) * 1000))
        secret = self.env["FUNFLEET_CHANNEL_DING"]
        signature = hmac.digest(
            secret.encode(), f"{stamp}\n{secret}".encode(), "sha256"
        )
        return {"timestamp": stamp, "sign": base64.b64encode(signature).decode()}


@contextmanager
def fixture() -> Iterator[Platforms]:
    """The Hub accepts our endpoint only in its explicit debug loopback mode."""
    fake = Platforms()
    apps = [
        {
            "app": "tg",
            "provider": "telegram",
            "app_id": str(BOT_ID),
            "secret_var": "FUNFLEET_CHANNEL_TG",
            "webhook_var": "FUNFLEET_CHANNEL_HOOK",
            "push": True,
            "topics": True,
        },
        {
            "app": "wx",
            "provider": "wechat",
            "app_id": "wx-test",
            "secret_var": "FUNFLEET_CHANNEL_WX",
            "push": True,
            "template": "notice-safe",
            "field": "thing1",
        },
        {
            "app": "ding",
            "provider": "dingtalk",
            "app_id": "ding-test",
            "secret_var": "FUNFLEET_CHANNEL_DING",
            "tenant": "corp-a",
            "robot_code": "ding-test",
            "push": True,
        },
        {
            "app": "other",
            "provider": "dingtalk",
            "app_id": "other-test",
            "secret_var": "FUNFLEET_CHANNEL_OTHER",
            "tenant": "corp-b",
            "push": False,
        },
    ]
    fake.env = {
        "FUNFLEET_CHANNELS": json.dumps(
            [dict(a, space="default", enabled=True) for a in apps]
        ),
        "FUNFLEET_CHANNEL_TG": f"{BOT_ID}:" + key(),
        "FUNFLEET_CHANNEL_HOOK": key(),
        "FUNFLEET_CHANNEL_WX": key(),
        "FUNFLEET_CHANNEL_DING": key(),
        "FUNFLEET_CHANNEL_OTHER": key(),
    }

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args: object) -> None:
            pass

        def answer(self, body: dict, status: int = 200) -> None:
            raw = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            parsed = urlsplit(self.path)
            args = parse_qs(parsed.query)
            if (
                parsed.path != "/sns/jscode2session"
                or args.get("appid") != ["wx-test"]
                or args.get("secret") != [fake.env["FUNFLEET_CHANNEL_WX"]]
                or args.get("js_code") == ["denied"]
            ):
                self.answer({"errcode": 40029})
                return
            guest = args.get("js_code", [""])[0].startswith("first-guest-")
            self.answer(
                {
                    "openid": "open-guest02" if guest else "open-test01",
                    "session_key": "not-a-hub-credential",
                }
            )

        def do_POST(self) -> None:
            parsed = urlsplit(self.path)
            args = parse_qs(parsed.query)
            data = json.loads(self.rfile.read(int(self.headers["content-length"])))
            bot = "/bot" + fake.env["FUNFLEET_CHANNEL_TG"]
            if parsed.path == bot + "/sendMessage":
                text = data["text"]
                with fake.lock:
                    seen = sum(v["text"] == text for v in fake.telegram)
                    fake.telegram.append(data)
                    fake.lock.notify_all()
                if "slow-recipient" in text and fake.release.wait(8):
                    # The Hub was terminated after handing off this request.
                    # Deliberately drop its receipt on the closed socket.
                    return
                if "retry-after-pair" in text:
                    fake.release_retry.wait(5)
                if ("retry-limited" in text or "retry-after-pair" in text) and not seen:
                    self.answer(
                        {
                            "ok": False,
                            "error_code": 429,
                            "parameters": {"retry_after": 1},
                        },
                        429,
                    )
                    return
                if "reject-permanent" in text:
                    self.answer({"ok": False, "error_code": 403}, 403)
                    return
                if "unknown-receipt" in text:
                    self.answer({"ok": True, "result": {}})
                    return
                with fake.lock:
                    fake.next_id += 1
                    n = fake.next_id
                self.answer(
                    {
                        "ok": True,
                        "result": {
                            "message_id": n,
                            "chat": {"id": int(data["chat_id"])},
                        },
                    }
                )
            elif parsed.path == bot + "/deleteMessage":
                with fake.lock:
                    fake.recalled.append(data["message_id"])
                    fake.lock.notify_all()
                self.answer({"ok": True, "result": True})
            elif parsed.path == "/v1.0/oauth2/accessToken":
                corp = {"ding-test": "DING", "other-test": "OTHER"}[data["appKey"]]
                if data["appSecret"] == fake.env["FUNFLEET_CHANNEL_" + corp]:
                    self.answer({"accessToken": corp, "expireIn": 7200})
                else:
                    self.answer({}, 403)
            elif parsed.path == "/topapi/v2/user/getuserinfo":
                corp = "corp-a" if args["access_token"] == ["DING"] else "corp-b"
                if data["code"] == "hold-across-revocation":
                    fake.exchanging.set()
                    assert fake.finish_exchange.wait(5)
                if data["code"] == "wrong-corp":
                    self.answer(
                        {
                            "errcode": 0,
                            "result": {"userid": "same-staff", "corp_id": "corp-b"},
                        }
                    )
                    return
                self.answer(
                    {"errcode": 0, "result": {"userid": "same-staff", "corpId": corp}}
                )
            elif parsed.path == "/v1.0/robot/oToMessages/batchSend":
                if self.headers["x-acs-dingtalk-access-token"] != "DING":
                    self.answer({}, 403)
                    return
                with fake.lock:
                    repeated = data in fake.ding
                    fake.ding.append(data)
                    fake.lock.notify_all()
                if "ding-limited" in data["msgParam"] and not repeated:
                    self.answer({"flowControlledStaffIdList": ["same-staff"]})
                    return
                self.answer({"processQueryKey": key()})
            elif parsed.path == "/robot/sendBySession":
                with fake.lock:
                    fake.replies.append(data)
                    fake.lock.notify_all()
                self.answer({"errcode": 0})
            elif (
                parsed.path == "/cgi-bin/stable_token"
                and data["secret"] == fake.env["FUNFLEET_CHANNEL_WX"]
            ):
                self.answer({"access_token": "wx-token"})
            elif parsed.path == "/cgi-bin/message/subscribe/send" and args[
                "access_token"
            ] == ["wx-token"]:
                with fake.lock:
                    fake.wechat.append(data)
                    fake.lock.notify_all()
                self.answer({"errcode": 43101 if fake.reject_notice.is_set() else 0})
            else:
                self.answer({}, 404)

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        fake.env["FUNFLEET_CHANNEL_TEST_URL"] = f"http://127.0.0.1:{server.server_port}"
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield fake
        finally:
            fake.release.set()
            fake.release_retry.set()
            server.shutdown()
            worker.join()


@dataclass
class Device:
    caller: Client
    login: dict

    @property
    def headers(self) -> dict:
        return {
            "Authorization": "Bearer " + self.login["token"],
            "X-FunFleet-Space": self.login["space"],
        }

    def call(
        self, method: str, path: str, data: dict | None = None, status: int = 200
    ) -> dict:
        return self.caller.call(method, path, data, status, headers=self.headers)

    @property
    def connection(self) -> str:
        return self.login["connection_id"]


def pair(suite: Suite, owner: Client, alias: str, code: str) -> Device:
    begin = suite.anon.call(
        "POST", CHANNELS + "/pair/start", {"app": alias, "code": code}
    )
    assert "session_key" not in begin and "user_id" not in begin
    proof = {"proof": begin["proof"]}
    assert suite.anon.call("POST", CHANNELS + "/pair/check", proof) == {
        "state": "pending"
    }
    suite.anon.call("POST", CHANNELS + "/pair/finish", dict(proof, confirm=True), 409)
    auth = owner.call("POST", CHANNELS + "/pair/preview", {"code": begin["code"]})
    assert auth["app"] == alias and auth["account"].startswith("••••")
    if alias == "tg":
        suite.bob.call("POST", CHANNELS + "/pair/approve", {"id": auth["id"]}, 410)
        # Re-ordering the signed fields cannot redeem the signed grant again.
        again = "&".join(reversed(code.split("&")))
        suite.anon.call(
            "POST", CHANNELS + "/pair/start", {"app": alias, "code": again}, 409
        )
    owner.call("POST", CHANNELS + "/pair/approve", {"id": auth["id"]})
    suite.anon.call("POST", CHANNELS + "/pair/check", {"proof": key()}, 410)
    identity = suite.anon.call("POST", CHANNELS + "/pair/check", proof)
    expect = owner.call("GET", "/api/v2/me")["id"]
    assert identity["state"] == "ready" and identity["user_id"] == expect
    session = suite.anon.call(
        "POST", CHANNELS + "/pair/finish", dict(proof, confirm=True)
    )
    suite.anon.call("POST", CHANNELS + "/pair/finish", dict(proof, confirm=True), 410)
    client = Device(suite.anon, session)
    assert client.call("GET", "/api/v2/me")["id"] == expect
    return client


def telegram(
    number: int, text: str, *, reply: int | None = None, thread: int | None = None
) -> dict:
    item = {
        "message_id": number + 500,
        "chat": {"type": "private", "id": PRIVATE_CHAT},
        "from": {"id": PRIVATE_CHAT, "is_bot": False},
        "text": text,
        "date": int(time.time()),
    }
    if reply:
        item["reply_to_message"] = {
            "message_id": reply,
            "chat": item["chat"],
            "from": {"id": BOT_ID, "is_bot": True},
        }
    if thread:
        item["message_thread_id"] = thread
    return {"update_id": number, "message": item}


def webhook(suite: Suite, body: dict, status: int = 200) -> dict:
    return suite.anon.call(
        "POST", TELEGRAM, body, status, headers=suite.channels.telegram_headers()
    )


def subscribe(
    client: Client | Device,
    device: Device,
    room: str,
    mode: str,
    thread: str | None = None,
) -> None:
    data = {
        "connection_id": device.connection,
        "room_id": room,
        "mode": mode,
        "thread": thread,
    }
    snapshot = client.call("POST", CHANNELS + "/preview", data)
    assert snapshot["mode"] == mode and snapshot["sample"]
    consent = {"id": snapshot["id"]}
    client.call("POST", CHANNELS + "/confirm", consent)
    client.call("POST", CHANNELS + "/confirm", consent, 410)


def send(client: Client | Device, room: str, text: str, **options: object) -> dict:
    payload = dict(text=text, client_msg_id=key(), **options)
    return client.call("POST", f"{ROOMS}/{room}/messages", payload)


def history(client: Client | Device, room: str) -> list[dict]:
    return client.call("GET", f"{ROOMS}/{room}/messages")["messages"]


def select(client: Client | Device, text: str, room: str) -> dict:
    drafts = client.call("GET", CHANNELS + "/pending")["pending"]
    draft = next(d for d in drafts if d["text"] == text)
    assert room in {r["id"] for r in draft["rooms"]}
    intent = client.call(
        "POST", CHANNELS + "/pending/preview", {"id": draft["id"], "room_id": room}
    )
    assert intent["text"] == text and intent["room_id"] == room
    approval = {"id": intent["id"]}
    result = client.call("POST", CHANNELS + "/pending/confirm", approval)
    client.call("POST", CHANNELS + "/pending/confirm", approval, 410)
    return result


def check_pairs(suite: Suite) -> tuple[Device, Device, Device, Device]:
    fake = suite.channels
    alice, bob = suite.alice, suite.bob
    suite.anon.call("GET", CHANNELS, status=401)
    apps = alice.call("GET", CHANNELS)
    assert apps["manage"] and not bob.call("GET", CHANNELS)["manage"]
    assert {a["app"] for a in apps["apps"]} == {"tg", "wx", "ding", "other"}
    assert not apps["connections"]
    assert fake.env["FUNFLEET_CHANNEL_TG"] not in json.dumps(apps)
    start = CHANNELS + "/pair/start"
    for invalid in (
        fake.grant(age=900),
        fake.grant() + "&hash=00",
        fake.grant() + "&extra=x",
    ):
        suite.anon.call("POST", start, {"app": "tg", "code": invalid}, 401)
    suite.anon.call("POST", start, {"app": "wx", "code": "denied"}, 401)
    suite.anon.call("POST", start, {"app": "ding", "code": "wrong-corp"}, 401)
    suite.anon.call("POST", TELEGRAM, telegram(1, "/start"), 401)
    assert webhook(suite, telegram(1, "/start"))["state"] == "open"
    tg = pair(suite, alice, "tg", fake.grant())
    wx = pair(suite, bob, "wx", "first-login")
    # The same enterprise staff identifier, under different corporations, belongs
    # to two different users. Neither display name nor old bot state can merge them.
    ding = pair(suite, bob, "ding", "dingtalk-login")
    other = pair(suite, alice, "other", "corp-b-login")
    assert wx.login["user_id"] == ding.login["user_id"]
    assert tg.login["user_id"] == other.login["user_id"] != wx.login["user_id"]
    for device in (tg, wx, ding, other):
        own = device.call("GET", CHANNELS)
        assert not own["manage"]
        assert [link["id"] for link in own["connections"]] == [device.connection]
    occupied = suite.anon.call("POST", start, {"app": "wx", "code": "wrong-account"})
    alice.call("POST", CHANNELS + "/pair/preview", {"code": occupied["code"]}, 409)
    bob.call("POST", CHANNELS + "/unlink", {"connection_id": tg.connection}, 404)
    bob.call("POST", CHANNELS + "/admin", {"app": "tg", "paused": True}, 403)
    assert all(
        not c["subscriptions"] for c in alice.call("GET", CHANNELS)["connections"]
    )
    return tg, wx, ding, other


def check_device_permissions(suite: Suite, tg: Device, wx: Device) -> None:
    """The same room owner has a smaller set of operations on a paired device."""
    alice = suite.alice
    member = wx.login["user_id"]
    data = {
        "name": "Device limits",
        "kind": "group",
        "members": [{"kind": "agent", "id": "codex"}],
    }
    tg.call("POST", ROOMS, data, 403)
    room = alice.call("POST", ROOMS, data)
    path = f"{ROOMS}/{room['id']}"
    # A credential allowed to read conversations cannot discover a directory,
    # a model preview or the organizer's invitation list via the same prefix.
    for target in (
        ROOMS + "/contacts",
        path + "/invites",
        path + "/agents/codex/preview",
    ):
        tg.call("GET", target, status=403)
        tg.caller.request("HEAD", target, status=403, headers=tg.headers)
    tg.caller.request("HEAD", path + "/messages", headers=tg.headers)
    version = {"version": room["version"]}
    tg.call("POST", path + "/invites", dict(version, user=member), 403)
    tg.call("POST", path + "/invites", dict(version, ttl=601), 403)
    tg.call("POST", path + "/members", dict(version, kind="user", id=member), 403)
    share = tg.call("POST", path + "/invites", dict(version, ttl=600))
    joined = wx.call("POST", ROOMS + "/invites/accept", {"token": share["token"]})
    revision = joined["version"]
    tg.call("PATCH", path, {"version": revision, "external": "full"}, 403)
    tg.call("PATCH", path, {"version": revision, "allow_model": True}, 403)
    tg.call("DELETE", path + f"?version={revision}", status=403)
    leave = path + f"/members/user/{member}?version={revision}"
    tg.call("DELETE", leave, status=403)
    tg.call("DELETE", path + f"/members/agent/codex?version={revision}", status=403)
    # An encoded dynamic segment must still be checked against the decoded
    # target. Both the GET and DELETE handlers are real matched routes.
    encoded = path + f"/members/%75ser/{member}?version={revision}"
    tg.call("DELETE", encoded, status=403)
    current = tg.call("GET", path)
    assert current["external"] == "off" and not current["allow_model"]
    assert current["version"] == revision
    first = send(wx, room["id"], "Member sent this")
    first_path = path + "/messages/" + first["id"]
    tg.call("DELETE", first_path + "?version=1", status=403)
    wx.call("PATCH", first_path, {"version": 1, "text": "changed"}, 403)
    assert tg.call("GET", first_path) == first
    reply = send(tg, room["id"], "Explicit reply", reply_to=first["id"])
    wx.call(
        "PUT",
        path + "/receipt",
        {"generation": joined["generation"], "seq": reply["seq"]},
    )
    assert history(wx, room["id"])[-1]["reply_to"] == first["id"]
    assert wx.call("DELETE", first_path + "?version=1")["withdrawn"]
    assert wx.call("DELETE", encoded)["left"]
    wx.call("GET", path, status=404)
    version = alice.call("GET", path)["version"]
    alice.call("DELETE", path + f"?version={version}")
    direct = alice.call(
        "POST",
        ROOMS,
        {
            "name": "One-to-one",
            "kind": "direct",
            "members": [{"kind": "user", "id": member}],
        },
    )
    path = f"{ROOMS}/{direct['id']}"
    wx.call(
        "DELETE",
        path + f"/members/user/{member}?version={direct['version']}",
        status=403,
    )
    alice.call("DELETE", path + f"?version={direct['version']}")
    print(
        "6A01–04 paired devices restricted to chat, short invitations, own withdrawal and group exit",
        flush=True,
    )


def check_invited_guest(suite: Suite) -> None:
    """A new WeChat guest uses a room code on Web, then pairs before joining."""
    from team_im import AGENTS, inspect_discussion
    from team_tasks import API, publish_case

    alice = suite.alice
    project = alice.call("POST", API + "/projects", {"name": key()})
    alice.call(
        "POST",
        f"{API}/projects/{project['id']}/members",
        {"user": suite.bob.call("GET", API + "/me")["id"], "role": "developer"},
    )
    agent = alice.call(
        "POST",
        AGENTS,
        {"scope": "space", "name": "老王", "persona": key(), "guest_persona": key()},
    )
    room = alice.call(
        "POST",
        ROOMS,
        {
            "kind": "group",
            "name": "First invitation",
            "allow_model": True,
            "project_id": project["id"],
            "members": [{"kind": "agent", "id": agent["id"]}],
        },
    )
    target = ROOMS + "/" + room["id"]
    send(alice, room["id"], "Private history")
    ticket = alice.call("POST", target + "/invites", {"version": room["version"]})
    guest = suite.login("wx-guest", ticket["token"])
    assert guest.call("GET", "/api/v2/me")["role"] == "guest"
    wx = pair(suite, guest, "wx", "first-guest-onboarding")
    listing = wx.call("GET", ROOMS)
    assert not listing["conversations"] and len(listing["invitations"]) == 1
    invitation = listing["invitations"][0]
    assert invitation["invitation_id"] == ticket["invitation_id"]
    wx.call("GET", target, status=404)
    accepted = wx.call(
        "POST",
        ROOMS + "/invites/respond",
        {"invitation_id": ticket["invitation_id"], "accept": True},
    )
    assert not accepted["internal"] and not history(wx, room["id"])
    assert accepted["has_guests"] and accepted["project_id"] is None
    assert accepted["can_discuss"] and not accepted["can_execute"]
    need = send(wx, room["id"], "请整理积分兑换需求", mentions=[agent["id"]])
    assert need["author_id"] == wx.login["user_id"]
    inspect_discussion(alice, target, need["id"], "completed")
    model = suite.model.calls[-1]
    assert agent["guest_persona"] in model["instructions"]
    assert (
        agent["persona"] not in json.dumps(model)
        and "Private history" not in model["input"]
    )
    assert history(wx, room["id"])[-1]["author_id"] == agent["id"]
    reviewed = publish_case(
        suite, room["id"], [need["id"]], agent["id"], "经核对的兑换规则"
    )
    visible = history(wx, room["id"])
    assert visible[-1] == reviewed and len(visible) == 3
    assert "/srv/private" not in json.dumps(visible)
    assert guest.call("GET", API + "/tasks")["tasks"] == []
    wx.call("GET", API + "/tasks", status=403)
    attempt = suite.anon.call(
        "POST", CHANNELS + "/pair/start", {"app": "wx", "code": "first-guest-conflict"}
    )
    suite.bob.call("POST", CHANNELS + "/pair/preview", {"code": attempt["code"]}, 409)
    assert guest.call("GET", "/api/v2/projects")["projects"] == []
    print(
        "6A04 WeChat guest enrollment, group consent, public AI profile and reviewed-only delivery verified",
        flush=True,
    )


def create_rooms(suite: Suite, wx: Device) -> tuple[str, str]:
    alice = suite.alice
    conversation = alice.call(
        "POST", ROOMS, {"name": "需求群", "kind": "group", "external": "full"}
    )
    first = conversation["id"]
    old = send(alice, first, "before-invitation")
    invitation = alice.call(
        "POST",
        f"{ROOMS}/{first}/invites",
        {"version": conversation["version"], "ttl": 600},
    )
    token = {"token": invitation["token"]}
    preview = wx.call("POST", ROOMS + "/invites/preview", token)
    assert preview["visible_from"] > old["seq"] and preview["external"] == "full"
    accepted = wx.call("POST", ROOMS + "/invites/accept", token)
    assert (
        wx.call("POST", ROOMS + "/invites/accept", token)["generation"]
        == accepted["generation"]
    )
    assert not history(wx, first)
    other = alice.call(
        "POST",
        ROOMS,
        {
            "name": "研发群",
            "kind": "group",
            "external": "full",
            "members": [{"kind": "user", "id": wx.login["user_id"]}],
        },
    )
    return first, other["id"]


def delivery(
    suite: Suite, device: Device, message: dict, state: str
) -> tuple[str, str | None, int]:
    """Check the committed receipt, not just arrival at the test HTTP listener."""
    import sqlite3

    deadline = time.monotonic() + 15
    uri = (suite.root / "funfleet.team.sqlite").as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True, timeout=2)) as db:
        while True:
            row = db.execute(
                "SELECT id,receipt,attempts,state,reason FROM channel_deliveries "
                "WHERE connection=? AND message=? AND version=?",
                (device.connection, message["id"], message["version"]),
            ).fetchone()
            if row and row[3] == state:
                return row[:3]
            assert time.monotonic() < deadline, (state, row)
            time.sleep(0.08)


def check_routing(
    suite: Suite, tg: Device, wx: Device, ding: Device, first: str, second: str
) -> None:
    fake = suite.channels
    wx.call(
        "POST",
        CHANNELS + "/preview",
        {"connection_id": ding.connection, "room_id": first, "mode": "full"},
        404,
    )
    subscribe(suite.alice, tg, first, "full", "11")
    subscribe(suite.alice, tg, second, "full", "22")
    first_message = send(wx, first, "支持积分加现金", topic="积分")
    from team_im import export_request

    room_path = f"{ROOMS}/{first}"
    wx.call(
        "POST",
        room_path + "/export",
        export_request(wx.call("GET", room_path), first_message),
        403,
    )
    assert delivery(suite, tg, first_message, "sent")[1] == "81"
    second_message = send(ding, second, "内部成本估算")
    assert delivery(suite, tg, second_message, "sent")[1] == "82"
    assert "真人" in fake.telegram[0]["text"] and "需求群" in fake.telegram[0]["text"]
    assert [m["message_thread_id"] for m in fake.telegram[:2]] == [11, 22]
    assert all(m["protect_content"] for m in fake.telegram)
    before = len(history(wx, first))
    response = telegram(9, "对 81 的回复", reply=81)
    assert webhook(suite, response)["state"] == "accepted"
    assert webhook(suite, response)["state"] == "accepted"
    assert webhook(suite, dict(response, update_id=10))["state"] == "accepted"
    duplicate = telegram(9, "不一致", reply=82)
    webhook(suite, duplicate, 409)
    # Non-monotonic update_id must not overwrite the chosen room.
    webhook(suite, telegram(8, "对 82 的回复", reply=82))
    first_history = history(wx, first)
    second_history = history(ding, second)
    assert len(first_history) == before + 1
    assert first_history[-1]["reply_to"] == first_message["id"]
    assert first_history[-1]["topic"] == "积分"
    assert second_history[-1]["reply_to"] == second_message["id"]
    assert second_history[-1]["author_id"] == tg.login["user_id"]
    assert webhook(suite, telegram(11, "话题消息", thread=22))["state"] == "accepted"
    assert history(tg, second)[-1]["text"] == "话题消息"
    for n, params in [
        (12, {"reply": 81, "thread": 22}),
        (13, {"reply": 888}),
        (14, {}),
    ]:
        draft = "重新选群-" + str(n)
        result = webhook(suite, telegram(n, draft, **params))
        assert result["state"] == "choose" and draft not in json.dumps(
            result, ensure_ascii=False
        )
        assert not any(
            m["text"] == draft for m in history(tg, first) + history(tg, second)
        )
        assert not wx.call("GET", CHANNELS + "/pending")["pending"]
        assert select(tg, draft, first)["text"] == draft
    echo = telegram(16, "机器人回显")
    echo["message"]["from"]["is_bot"] = True
    assert webhook(suite, echo)["state"] == "ignored"
    stale = telegram(17, "迟到事件")
    stale["message"]["date"] -= 600
    webhook(suite, stale, 410)
    foreign = telegram(18, "非私聊")
    foreign["message"]["chat"]["type"] = "group"
    webhook(suite, foreign, 403)
    assert len(fake.telegram) == 2, (
        "the sending user's bot must not echo their own messages"
    )


def check_ding(
    suite: Suite, ding: Device, other: Device, wx: Device, room: str
) -> None:
    fake = suite.channels
    now = int(time.time() * 1000)
    data = {
        "createAt": now,
        "msgId": key(),
        "senderCorpId": "corp-a",
        "robotCode": "ding-test",
        "senderStaffId": "same-staff",
        "msgtype": "text",
        "conversationType": "1",
        "text": {"content": "请补充退款规则"},
        "sessionWebhook": "https://oapi.dingtalk.com/robot/sendBySession?session=expired",
        "sessionWebhookExpiredTime": now - 1,
    }
    suite.anon.call("POST", DINGTALK, data, 401, headers=fake.ding_headers(600))
    suite.anon.call(
        "POST", DINGTALK, data, 401, headers={"sign": "invalid", "timestamp": str(now)}
    )
    suite.anon.call(
        "POST",
        DINGTALK,
        dict(data, senderCorpId="corp-b"),
        403,
        headers=fake.ding_headers(),
    )
    for _ in range(2):
        assert (
            suite.anon.call("POST", DINGTALK, data, headers=fake.ding_headers())[
                "state"
            ]
            == "choose"
        )
    draft = ding.call("GET", CHANNELS + "/pending")["pending"][0]
    assert not wx.call("GET", CHANNELS + "/pending")["pending"]
    wx.call(
        "POST",
        CHANNELS + "/pending/preview",
        {"id": draft["id"], "room_id": room},
        404,
    )
    assert (
        select(ding, data["text"]["content"], room)["author_id"]
        == ding.login["user_id"]
    )
    assert not other.call("GET", CHANNELS + "/pending")["pending"]
    assert not fake.replies
    valid = dict(
        data,
        msgId=key(),
        text={"content": "再确认一次"},
        sessionWebhook="https://oapi.dingtalk.com/robot/sendBySession?session=ephemeral",
        sessionWebhookExpiredTime=now + 120000,
    )
    suite.anon.call("POST", DINGTALK, valid, headers=fake.ding_headers())
    with fake.lock:
        assert fake.lock.wait_for(lambda: len(fake.replies) == 1, 4)
    assert valid["text"]["content"] not in fake.replies[0]["text"]["content"]
    select(ding, valid["text"]["content"], room)
    other.call(
        "POST",
        CHANNELS + "/preview",
        {"connection_id": other.connection, "room_id": room, "mode": "full"},
        403,
    )
    subscribe(ding, ding, room, "full")
    message = send(suite.alice, room, "请核对企业应用")
    delivery(suite, ding, message, "sent")
    assert fake.ding[-1]["userIds"] == ["same-staff"]
    assert message["text"] in json.loads(fake.ding[-1]["msgParam"])["content"]
    limited = send(suite.alice, room, "ding-limited")
    assert delivery(suite, ding, limited, "sent")[2] == 2


def wechat_decision(wx: Device, room: str, accepted: bool = True) -> dict:
    target = {"connection_id": wx.connection, "room_id": room}
    preview = wx.call("POST", CHANNELS + "/preview", dict(target, mode="notice"))
    return dict(
        target, accepted=accepted, template="notice-safe", preview_id=preview["id"]
    )


def check_wechat(suite: Suite, wx: Device, room: str, other: str) -> None:
    fake = suite.channels
    wx.call(
        "POST",
        CHANNELS + "/preview",
        {"connection_id": wx.connection, "room_id": room, "mode": "full"},
        403,
    )
    subscribe(wx, wx, room, "notice")
    # The browser replaces this exact subscription while a platform prompt is open.
    # Its stale answer cannot grant or cancel a replacement, even in the same room.
    stale = wechat_decision(wx, room)
    subscribe(suite.bob, wx, room, "notice")
    wx.call("POST", CHANNELS + "/consent", stale, 409)
    wx.call("POST", CHANNELS + "/consent", dict(stale, accepted=False), 409)
    reject = wechat_decision(wx, room, False)
    wx.call("POST", CHANNELS + "/consent", dict(reject, room_id=other), 409)
    wx.call("POST", CHANNELS + "/consent", reject)
    wx.call("POST", CHANNELS + "/consent", dict(reject, accepted=True), 410)
    denied = send(suite.alice, room, "用户拒绝订阅")
    delivery(suite, wx, denied, "cancelled")
    assert not fake.wechat
    subscribe(wx, wx, other, "notice")
    grant = wechat_decision(wx, room)
    wx.call("POST", CHANNELS + "/consent", grant)
    elsewhere = send(suite.alice, other, "不得借用另一群的微信授权")
    delivery(suite, wx, elsewhere, "cancelled")
    assert not fake.wechat
    next_message = send(suite.alice, room, "不能放进微信提醒的敏感正文")
    delivery(suite, wx, next_message, "sent")
    assert fake.wechat == [
        {
            "template_id": "notice-safe",
            "touser": "open-test01",
            "page": "pages/index/index",
            "data": {"thing1": {"value": "群聊有新消息"}},
        }
    ]
    wx.call("POST", CHANNELS + "/consent", grant, 410)
    later = send(suite.alice, room, "次数已用尽")
    delivery(suite, wx, later, "cancelled")
    assert len(fake.wechat) == 1
    delta = wx.call("GET", f"{ROOMS}/{room}/events?after={denied['seq']}")
    assert later["id"] in {e.get("message", {}).get("id") for e in delta["events"]}
    assert wx.call("GET", f"{ROOMS}/{room}")["unread"] > 0
    # The platform can refuse an already consumed subscription. A fresh grant
    # must remain usable without an administrator re-sending the denied one.
    fake.reject_notice.set()
    try:
        wx.call("POST", CHANNELS + "/consent", wechat_decision(wx, room))
        refused = send(suite.alice, room, "微信端拒绝送达")
        delivery(suite, wx, refused, "cancelled")
        assert len(fake.wechat) == 2
    finally:
        fake.reject_notice.clear()
    wx.call("POST", CHANNELS + "/consent", wechat_decision(wx, room))
    granted = send(suite.alice, room, "再次同意后可正常送达")
    delivery(suite, wx, granted, "sent")
    assert fake.wechat == [fake.wechat[0]] * 3


def check_review(suite: Suite, tg: Device, wx: Device, ding: Device) -> None:
    """The same ordered, attributed room is read with four independent sessions."""
    from team_im import inspect_discussion
    from team_tasks import publish_case

    alice = suite.alice
    agent = alice.call(
        "POST",
        "/api/v2/agents",
        {
            "name": "老王",
            "scope": "space",
            "persona": "总结已确认需求",
            "rules": "只讨论",
        },
    )
    project = alice.call("POST", "/api/v2/projects", {"name": "积分交付 " + key()})
    alice.call(
        "POST",
        f"/api/v2/projects/{project['id']}/members",
        {"user": wx.login["user_id"], "role": "developer"},
    )
    room = alice.call(
        "POST",
        ROOMS,
        {
            "name": "积分需求",
            "kind": "group",
            "external": "full",
            "allow_model": True,
            "project_id": project["id"],
            "members": [
                {"kind": "agent", "id": agent["id"]},
                {"kind": "user", "id": wx.login["user_id"]},
            ],
        },
    )["id"]
    subscribe(alice, tg, room, "full")
    need = send(wx, room, "支持积分加现金")
    note = send(ding, room, "补充退款规则")
    receipt = delivery(suite, tg, need, "sent")[1]
    assert receipt
    delivery(suite, tg, note, "sent")
    event = telegram(91, "请核对积分返还", reply=int(receipt))
    for _ in range(2):
        assert webhook(suite, event)["state"] == "accepted"
    trigger = send(alice, room, "老王，请总结", mentions=[agent["id"]])
    discuss = inspect_discussion(alice, f"{ROOMS}/{room}", trigger["id"], "completed")
    assert discuss["calls"] == 1
    messages = history(wx, room)
    assert len(messages) == 5
    assert messages[2]["reply_to"] == need["id"]
    assert (
        messages[-1]["author_name"] == "老王" and messages[-1]["author_kind"] == "agent"
    )
    delivery(suite, tg, messages[-1], "sent")
    assert "AI · 老王" in suite.channels.telegram[-1]["text"]
    subscribe(ding, ding, room, "full")
    approved = "经核对，退款按原支付组成处理。"
    published = publish_case(
        suite, room, [need["id"], note["id"]], agent["id"], approved
    )
    assert published["kind"] == "summary" and published["author_kind"] == "system"
    assert published["text"] == approved and published["task_id"] is None
    delivery(suite, ding, published, "sent")
    ding_summary = json.loads(suite.channels.ding[-1]["msgParam"])["content"]
    assert approved in ding_summary and "已审阅摘要 · alice" in ding_summary
    delivery(suite, tg, published, "sent")
    telegram_summary = suite.channels.wait(approved)
    assert len(telegram_summary) == 1
    assert "已审阅摘要 · alice" in telegram_summary[0]["text"]
    assert "/srv/private" not in json.dumps(
        [suite.channels.telegram, suite.channels.ding, suite.channels.wechat]
    )
    observed = []
    for client in (alice, tg, wx, ding):
        reported = history(client, room)
        observed.append(
            [(m["id"], m["author_id"], m["seq"], m["text"]) for m in reported]
        )
    assert observed.count(observed[0]) == 4
    assert [m[2] for m in observed[0]] == sorted({m[2] for m in observed[0]})
    # Membership loss invalidates both the direct client and future notifications.
    version = alice.call("GET", f"{ROOMS}/{room}")["version"]
    alice.call(
        "DELETE", f"{ROOMS}/{room}/members/user/{wx.login['user_id']}?version={version}"
    )
    for client in (wx, ding):
        client.call("GET", f"{ROOMS}/{room}/events?after=0", status=404)
        client.call(
            "POST",
            f"{ROOMS}/{room}/messages",
            {"client_msg_id": key(), "text": "stale"},
            404,
        )


def check_outbox(suite: Suite, tg: Device, wx: Device, first: str, second: str) -> None:
    fake = suite.channels
    path = f"{ROOMS}/{first}"
    upload = {
        "name": "private-notes.txt",
        "mime": "text/plain",
        "data": base64.b64encode(b"private-data").decode(),
    }
    wx.call("POST", path + "/attachments", upload, 403)
    file = suite.bob.call("POST", path + "/attachments", upload)
    for options in (
        {"attachments": [file["id"]]},
        {"skills": [key()]},
        {"limits": {"budget": 100}},
        {"discussion_id": key(), "discussion_generation": 1},
    ):
        wx.call(
            "POST",
            path + "/messages",
            {"client_msg_id": key(), "text": key(), **options},
            403,
        )
    attached = send(suite.bob, first, "私有附件说明", attachments=[file["id"]])
    assert attached["attachments"][0]["name"] == upload["name"]
    wx.call("GET", path + "/attachments/" + file["id"], status=403)
    for client in (wx, tg):
        message = client.call("GET", path + "/messages/" + attached["id"])
        assert message["attachments"] == [{"private": True}]
        assert history(client, first)[-1] == message
        events = client.call("GET", path + f"/events?after={attached['seq'] - 1}")
        assert events["events"][0]["message"] == message
    delivery(suite, tg, attached, "sent")
    assert fake.telegram[-1]["text"] == "群聊有新消息，请登录 FunFleet 查看。"
    limited = send(wx, first, "retry-limited")
    assert delivery(suite, tg, limited, "sent")[2] == 2
    assert len(fake.wait("retry-limited", 2)) == 2
    failure = send(wx, first, "reject-permanent")
    rejected = delivery(suite, tg, failure, "failed")
    assert rejected[2] == 1
    # A stopped route cannot hold up independent rooms.
    still_live = send(wx, second, "独立路由正常")
    delivery(suite, tg, still_live, "sent")
    suite.bob.call(
        "POST", CHANNELS + "/resolve", {"id": rejected[0], "decision": "cancel"}, 403
    )
    suite.alice.call(
        "POST", CHANNELS + "/resolve", {"id": rejected[0], "decision": "cancel"}
    )
    missing = send(wx, first, "unknown-receipt")
    lost = delivery(suite, tg, missing, "unknown")
    issues = suite.alice.call("GET", CHANNELS)["deliveries"]
    assert any(row["id"] == lost[0] and row["state"] == "unknown" for row in issues)
    assert missing["text"] not in json.dumps(issues)
    suite.alice.call("POST", CHANNELS + "/resolve", {"id": lost[0], "decision": "sent"})
    assert len(fake.wait("unknown-receipt")) == 1
    published = send(wx, first, "withdraw-this")
    receipt = delivery(suite, tg, published, "sent")[1]
    wx.call("DELETE", f"{ROOMS}/{first}/messages/{published['id']}?version=1")
    delivery(suite, tg, published, "recalled")
    assert receipt and int(receipt) in fake.recalled
    expired = telegram(33, "已撤回引用", reply=int(receipt))
    assert webhook(suite, expired)["state"] == "choose"
    assert history(wx, first)[-1]["withdrawn"]
    # Force a genuine crash boundary after HTTP delivery but before the receipt.
    fake.release.clear()
    try:
        pending = send(wx, second, "slow-recipient")
        fake.wait("slow-recipient")
        independent = send(wx, first, "blocked-destination-independent")
        delivery(suite, tg, independent, "sent")
        assert not fake.release.is_set()
        suite.restart()
    finally:
        fake.release.set()
    restored = delivery(suite, tg, pending, "unknown")
    assert restored[2] == 1 and len(fake.wait("slow-recipient")) == 1
    suite.alice = suite.login("alice")
    suite.bob = suite.login("bob")
    suite.alice.call(
        "POST", CHANNELS + "/resolve", {"id": restored[0], "decision": "cancel"}
    )
    assert webhook(suite, expired)["state"] == "choose"
    assert len(tg.call("GET", CHANNELS + "/pending")["pending"]) == 1


def topic_grant(suite: Suite, tg: Device, room: str) -> int:
    with closing(suite.db()) as db:
        return db.execute(
            "SELECT granted_at FROM channel_routes WHERE connection=? AND room=?",
            (tg.connection, room),
        ).fetchone()[0]


def check_configuration(
    suite: Suite, tg: Device, wx: Device, ding: Device, other: Device, room: str
) -> None:
    """Change operational grants across an actual process restart."""
    fake = suite.channels
    original = suite.env["FUNFLEET_CHANNELS"]
    old_hook = suite.env["FUNFLEET_CHANNEL_HOOK"]
    choices = json.loads(original)
    for item in choices:
        if item["app"] == "tg":
            item["topics"] = False
        if item["app"] == "wx":
            item["template"] = "notice-next"
        if item["app"] == "ding":
            item["enabled"] = False
        if item["app"] == "other":
            item["tenant"] = "corp-new"
    grant = wechat_decision(wx, room)
    wx.call("POST", CHANNELS + "/consent", grant)
    prompt = wechat_decision(wx, room)
    before = len(fake.wechat)
    # Simulate the previous schema on this isolated, stopped Hub.
    suite.stop()
    with closing(suite.db()) as db, db:
        db.execute("ALTER TABLE channel_routes DROP COLUMN granted_at")
    migration_start = int(time.time())
    suite.env["FUNFLEET_CHANNELS"] = json.dumps(choices)
    suite.env["FUNFLEET_CHANNEL_HOOK"] = key()
    try:
        suite.restart()
        migrated = topic_grant(suite, tg, room)
        assert migration_start <= migrated <= int(time.time())
        ding.call("GET", ROOMS, status=503)
        other.call("GET", ROOMS, status=401)
        wx.call("POST", CHANNELS + "/confirm", {"id": prompt["preview_id"]}, 409)
        wx.call("POST", CHANNELS + "/consent", prompt, 403)
        wx.call(
            "POST", CHANNELS + "/consent", dict(prompt, template="notice-next"), 409
        )
        message = send(suite.login("alice"), room, "旧模板同意不可用于新模板")
        delivery(suite, wx, message, "cancelled")
        assert len(fake.wechat) == before
        start = telegram(37, "/start")
        webhook(suite, start, 401)
        headers = {
            "X-Telegram-Bot-Api-Secret-Token": suite.env["FUNFLEET_CHANNEL_HOOK"]
        }
        assert (
            suite.anon.call("POST", TELEGRAM, start, headers=headers)["state"] == "open"
        )
        # A previously authorized topic becomes ambiguous after a capability
        # downgrade, even if its old route and receipt remain in the database.
        for event in (
            telegram(38, "关闭话题后重新选群", thread=11),
            telegram(39, "旧话题引用仍需确认", reply=81),
        ):
            result = suite.anon.call("POST", TELEGRAM, event, headers=headers)
            assert result["state"] == "choose"
            text = event["message"]["text"]
            assert select(tg, text, room)["text"] == text
    finally:
        suite.env["FUNFLEET_CHANNELS"] = original
        suite.env["FUNFLEET_CHANNEL_HOOK"] = old_hook
        suite.restart()
    assert topic_grant(suite, tg, room) == migrated
    suite.alice = suite.login("alice")
    suite.bob = suite.login("bob")


def check_topic_reassignment(
    suite: Suite, tg: Device, wx: Device, first: str, second: str
) -> None:
    """A late thread message must never switch destinations with a subscription."""

    def choose(event):
        text = event["message"]["text"]
        assert webhook(suite, event)["state"] == "choose"
        duplicate = dict(event, update_id=event["update_id"] + 1000)
        assert webhook(suite, duplicate)["state"] == "choose"
        drafts = tg.call("GET", CHANNELS + "/pending")["pending"]
        assert sum(d["text"] == text for d in drafts) == 1
        assert all(m["text"] != text for m in history(tg, first) + history(tg, second))
        assert select(tg, text, first)["text"] == text
        assert webhook(suite, event)["state"] == "accepted"
        assert sum(m["text"] == text for m in history(tg, first)) == 1
        assert all(m["text"] != text for m in history(tg, second))

    old = telegram(120, "Before migration", thread=22)
    old["message"]["date"] = topic_grant(suite, tg, second) - 1
    choose(old)
    # Move topic 11 from the first room to the second, keeping the same
    # account and device. The old receipt and the old topic grant both expire.
    subscribe(tg, tg, first, "off")
    subscribe(tg, tg, second, "full", "11")
    stamp = topic_grant(suite, tg, second)
    for number, date in ((121, stamp - 1), (122, stamp)):
        event = telegram(number, "Delayed " + str(number), thread=11)
        event["message"]["date"] = date
        choose(event)
    choose(telegram(123, "Reassigned reply", thread=11, reply=81))
    current = telegram(124, "After binding", thread=11)
    current["message"]["date"] = stamp + 1
    for _ in range(2):
        assert webhook(suite, current)["state"] == "accepted"
    assert sum(m["text"] == "After binding" for m in history(tg, second)) == 1
    sent = send(wx, second, "New mapping")
    receipt = int(delivery(suite, tg, sent, "sent")[1])
    verified = telegram(125, "Current receipt", thread=11, reply=receipt)
    verified["message"]["date"] = stamp
    assert webhook(suite, verified)["state"] == "accepted"
    assert history(tg, second)[-1]["reply_to"] == sent["id"]
    choose(telegram(126, "Conflicting topic", thread=22, reply=receipt))
    subscribe(tg, tg, second, "full", "22")
    subscribe(tg, tg, first, "full", "11")
    print(
        "6A02–03 migrated, reassigned and same-second topic grants, deduplication and explicit replies verified",
        flush=True,
    )


def revocation_second(suite: Suite, provider: str, *, app: bool = False) -> int:
    with closing(suite.db()) as db:
        stamp = db.execute(
            """SELECT max(revoked_at) FROM channel_revocations
               WHERE json_extract(scope,'$[0]')=? AND (subject_hash='')=?""",
            (provider, app),
        ).fetchone()[0]
    assert stamp is not None
    return stamp


def wait_after_cutoff(timestamp: int) -> None:
    # The Hub and both synthetic providers share the runner's clock.
    time.sleep(max(0, timestamp + 1 - time.time()))


def check_telegram_revocation(
    suite: Suite, number: int, subject: int = PRIVATE_CHAT, *, app: bool = False
) -> None:
    """A queued Bot command or a still-unused Mini App proof predating revocation."""
    stamp = revocation_second(suite, "telegram", app=app)
    grants = []
    for offset in (0, 5):
        start = telegram(number + offset, "/start")
        start["message"]["date"] = stamp + offset
        # An application revocation also covers identities with no device yet.
        who = subject + 100 if app and offset == 0 else subject
        start["message"]["from"]["id"] = start["message"]["chat"]["id"] = who
        for _ in range(2):
            assert webhook(suite, start)["state"] == "ignored"
        grants.append(suite.channels.grant(who, issued=stamp + offset))
    wait_after_cutoff(stamp + 5)
    for old in grants:
        suite.anon.call(
            "POST", CHANNELS + "/pair/start", {"app": "tg", "code": old}, 410
        )


def check_enterprise_revoke(suite: Suite, ding: Device, room: str) -> None:
    """An enterprise admin controls delivery, not ownership of a staff identity."""
    alice, bob = suite.alice, suite.bob
    event = {
        "createAt": int(time.time() * 1000),
        "msgId": key(),
        "senderCorpId": "corp-a",
        "robotCode": "ding-test",
        "senderStaffId": "same-staff",
        "msgtype": "text",
        "conversationType": "1",
        "text": {"content": "Pending before enterprise revocation"},
    }
    suite.anon.call("POST", DINGTALK, event, headers=suite.channels.ding_headers())
    assert ding.call("GET", CHANNELS + "/pending")["pending"]
    challenge = suite.anon.call(
        "POST", CHANNELS + "/pair/start", {"app": "ding", "code": "pending-renewal"}
    )
    pending = bob.call("POST", CHANNELS + "/pair/preview", {"code": challenge["code"]})
    bob.call("POST", CHANNELS + "/pair/approve", {"id": pending["id"]})
    stop = {"app": "ding", "paused": True}
    with ThreadPoolExecutor(max_workers=1) as pool:
        inflight = pool.submit(
            suite.anon.call,
            "POST",
            CHANNELS + "/pair/start",
            {"app": "ding", "code": "hold-across-revocation"},
            410,
        )
        try:
            assert suite.channels.exchanging.wait(5)
            alice.call("POST", CHANNELS + "/admin", stop)
            queued = send(alice, room, "Pending enterprise delivery")
            delivery(suite, ding, queued, "pending")
            alice.call("POST", CHANNELS + "/admin", dict(stop, revoke=True))
            delivery(suite, ding, queued, "cancelled")
            ding.call("GET", ROOMS, status=401)
            alice.call("POST", CHANNELS + "/admin", dict(stop, paused=False))
        finally:
            suite.channels.finish_exchange.set()
        inflight.result(timeout=5)
    ding.call("GET", ROOMS, status=401)
    suite.anon.call(
        "POST",
        CHANNELS + "/pair/finish",
        {"proof": challenge["proof"], "confirm": True},
        410,
    )
    previous = next(
        c
        for c in bob.call("GET", CHANNELS)["connections"]
        if c["id"] == ding.connection
    )
    assert not previous["active"] and not previous["subscriptions"]
    wait_after_cutoff(revocation_second(suite, "dingtalk", app=True))
    occupied = suite.anon.call(
        "POST", CHANNELS + "/pair/start", {"app": "ding", "code": "wrong-owner"}
    )
    alice.call("POST", CHANNELS + "/pair/preview", {"code": occupied["code"]}, 409)
    renewed = pair(suite, bob, "ding", "original-owner")
    assert renewed.connection == ding.connection
    assert not renewed.call("GET", CHANNELS + "/pending")["pending"]
    assert not renewed.call("GET", CHANNELS)["connections"][0]["subscriptions"]
    bob.call("POST", CHANNELS + "/unlink", {"connection_id": renewed.connection})
    stamp = revocation_second(suite, "dingtalk")
    wait_after_cutoff(stamp)
    reassigned = pair(suite, alice, "ding", "approved-transfer")
    assert reassigned.connection != renewed.connection
    assert not reassigned.call("GET", CHANNELS + "/pending")["pending"]
    assert not reassigned.call("GET", CHANNELS)["connections"][0]["subscriptions"]
    renewed.call("GET", ROOMS, status=401)
    # A delayed callback, even at the upper bound of platform clock skew,
    # cannot transfer one user's private draft to the next staff-ID owner.
    for offset in (0, 5):
        old = dict(event, msgId=key(), createAt=(stamp + offset) * 1000 + 999)
        suite.anon.call(
            "POST", DINGTALK, old, 410, headers=suite.channels.ding_headers()
        )
    assert not reassigned.call("GET", CHANNELS + "/pending")["pending"]
    fresh = dict(
        event,
        msgId=key(),
        createAt=max(stamp + 6, int(time.time())) * 1000,
        text={"content": "New staff message"},
    )
    result = suite.anon.call(
        "POST", DINGTALK, fresh, headers=suite.channels.ding_headers()
    )
    assert result["state"] == "choose"
    drafts = reassigned.call("GET", CHANNELS + "/pending")["pending"]
    assert [draft["text"] for draft in drafts] == ["New staff message"]
    alice.call("POST", CHANNELS + "/unlink", {"connection_id": reassigned.connection})
    alice.call("POST", CHANNELS + "/admin", stop)
    print(
        "6A06 enterprise revocation kept ownership, rejected in-flight pairing and isolated old staff drafts",
        flush=True,
    )


def check_revocation(
    suite: Suite,
    tg: Device,
    wx: Device,
    ding: Device,
    other: Device,
    room: str,
    second: str,
) -> None:
    alice, bob = suite.alice, suite.bob
    fake = suite.channels
    # Renew one identity without transferring its device proof or approvals.
    old = tg
    pending = old.call("GET", CHANNELS + "/pending")["pending"][0]
    preview = old.call(
        "POST", CHANNELS + "/pending/preview", {"id": pending["id"], "room_id": room}
    )
    # Received, unknown and in-flight deliveries each lose authority when
    # the same person replaces their device without changing preferences.
    receipt = delivery(suite, old, send(wx, room, "before-pair"), "sent")[1]
    lost = delivery(
        suite, old, send(wx, room, "unknown-receipt-before-pair"), "unknown"
    )
    late = send(wx, second, "retry-after-pair")
    fake.wait("retry-after-pair")
    try:
        tg = pair(suite, alice, "tg", fake.grant())
    finally:
        fake.release_retry.set()
    assert delivery(suite, tg, late, "cancelled")[2] == 1
    alice.call("POST", CHANNELS + "/resolve", {"id": lost[0], "decision": "retry"}, 409)
    delivery(suite, tg, send(wx, room, "after-pair"), "sent")
    alice.call("POST", CHANNELS + "/resolve", {"id": lost[0], "decision": "cancel"})
    assert old.connection == tg.connection
    old.call("GET", ROOMS, status=401)
    refreshed = telegram(127, "New device requires a route choice", thread=11)
    refreshed["message"]["date"] = topic_grant(suite, tg, room)
    assert webhook(suite, refreshed)["state"] == "choose"
    tg.call("POST", CHANNELS + "/pending/confirm", {"id": preview["id"]}, 410)
    tg.call("POST", CHANNELS + "/unlink", {"connection_id": tg.connection}, 403)
    tg.call("POST", CHANNELS + "/admin", {"app": "ding", "paused": True}, 403)
    assert tg.call("GET", CHANNELS + "/pending")["pending"][0]["id"] == pending["id"]
    assert (
        receipt
        and webhook(suite, telegram(40, "旧设备引用", reply=int(receipt)))["state"]
        == "choose"
    )
    check_enterprise_revoke(suite, ding, room)
    assert wx.call("GET", "/api/v2/me")["id"] == bob.call("GET", "/api/v2/me")["id"]
    assert other.call("GET", "/api/v2/me")["id"] == tg.login["user_id"]
    # Pausing a platform also stops direct conversations from an already paired
    # client. A paused credential can still sign out itself, never another login.
    alice.call("POST", CHANNELS + "/admin", {"app": "other", "paused": True})
    other.call("GET", ROOMS, status=503)
    other.call("POST", "/api/v2/auth/logout", {"all": True}, 403)
    web_session = alice.call("GET", "/api/v2/me")["session"]
    other.call("POST", "/api/v2/auth/logout", {"session": web_session}, 403)
    other.call("POST", "/api/v2/auth/logout", {})
    other.call("GET", ROOMS, status=401)
    assert alice.call("GET", "/api/v2/me")["session"] == web_session
    alice.call("POST", CHANNELS + "/admin", {"app": "tg", "paused": True})
    tg.call("GET", f"{ROOMS}/{room}/events?after=0", status=503)
    tg.call(
        "POST",
        f"{ROOMS}/{room}/messages",
        {"client_msg_id": key(), "text": "暂停时拒绝直连"},
        503,
    )
    alice.call("POST", CHANNELS + "/admin", {"app": "tg", "paused": False})
    assert not any(m["text"] == "暂停时拒绝直连" for m in history(tg, room))
    alice.call("POST", CHANNELS + "/admin", {"app": "tg", "paused": True})
    webhook(suite, telegram(35, "暂停后拒绝"), 503)
    queued = send(wx, room, "不得在解绑后发送")
    delivery(suite, tg, queued, "pending")
    alice.call("POST", CHANNELS + "/unlink", {"connection_id": tg.connection})
    tg.call("GET", ROOMS, status=401)
    delivery(suite, tg, queued, "cancelled")
    alice.call("POST", CHANNELS + "/admin", {"app": "tg", "paused": False})
    webhook(suite, telegram(36, "已解绑", thread=11), 403)
    check_telegram_revocation(suite, 5100)
    again = pair(suite, alice, "tg", fake.grant())
    assert again.connection != tg.connection
    restored = alice.call("GET", CHANNELS)
    assert not next(
        c["subscriptions"]
        for c in restored["connections"]
        if c["id"] == again.connection
    )
    assert not again.call("GET", CHANNELS + "/pending")["pending"]
    alice.call(
        "POST",
        CHANNELS + "/preview",
        {"connection_id": again.connection, "room_id": room, "mode": "full"},
        409,
    )
    assert all(queued["text"] not in v["text"] for v in fake.telegram)
    check_bot_commands(suite, again, room)


def check_bot_commands(suite: Suite, tg: Device, room: str) -> None:
    """Delayed commands within a single second must respect private-chat order."""
    alice = suite.alice
    target = {"connection_id": tg.connection, "room_id": room, "mode": "full"}
    assert webhook(suite, telegram(100, "/start"))["state"] == "open"
    preview = alice.call("POST", CHANNELS + "/preview", target)
    stop = telegram(102, "/stop")
    assert webhook(suite, stop)["state"] == "stopped"
    late = telegram(101, "/start")
    late["message"]["date"] = stop["message"]["date"]
    assert webhook(suite, late)["state"] == "ignored"
    alice.call("POST", CHANNELS + "/preview", target, 409)
    start = telegram(104, "/start")
    assert webhook(suite, start)["state"] == "open"
    alice.call("POST", CHANNELS + "/confirm", {"id": preview["id"]}, 410)
    subscribe(alice, tg, room, "full")
    delayed = telegram(103, "/stop")
    delayed["message"]["date"] = start["message"]["date"]
    assert webhook(suite, delayed)["state"] == "ignored"
    assert tg.call("GET", CHANNELS)["connections"][0]["subscriptions"]
    assert webhook(suite, telegram(105, "/stop"))["state"] == "stopped"
    assert not tg.call("GET", CHANNELS)["connections"][0]["subscriptions"]
    assert webhook(suite, telegram(106, "/start"))["state"] == "open"
    subscribe(alice, tg, room, "full")
    alice.call(
        "POST", CHANNELS + "/admin", {"app": "tg", "paused": True, "revoke": True}
    )
    alice.call("POST", CHANNELS + "/admin", {"app": "tg", "paused": False})
    tg.call("GET", ROOMS, status=401)
    check_telegram_revocation(suite, 5200, app=True)
    fresh = pair(suite, alice, "tg", suite.channels.grant())
    assert fresh.connection == tg.connection
    alice.call("POST", CHANNELS + "/preview", target, 409)
    assert webhook(suite, telegram(107, "/start"))["state"] == "open"
    subscribe(alice, fresh, room, "notice")
    assert webhook(suite, telegram(108, "/stop"))["state"] == "stopped"
    print(
        "6A02–03 rejected late Telegram starts and unused proofs after unlink and app revocation",
        flush=True,
    )


def run(suite: Suite) -> None:
    tg, wx, ding, other = check_pairs(suite)
    check_device_permissions(suite, tg, wx)
    check_invited_guest(suite)
    first, second = create_rooms(suite, wx)
    check_routing(suite, tg, wx, ding, first, second)
    check_ding(suite, ding, other, wx, first)
    check_wechat(suite, wx, first, second)
    check_review(suite, tg, wx, ding)
    check_outbox(suite, tg, wx, first, second)
    check_configuration(suite, tg, wx, ding, other, second)
    check_topic_reassignment(suite, tg, wx, first, second)
    check_revocation(suite, tg, wx, ding, other, first, second)


def browser_callbacks(suite: Suite) -> list[str]:
    """Route two repeated private texts through the real callback endpoints."""
    texts = ["积分退回原账户", "现金原路退回"]
    tg = telegram(71, texts[0])
    ding = {
        "createAt": int(time.time() * 1000),
        "msgId": key(),
        "senderCorpId": "corp-a",
        "robotCode": "ding-test",
        "senderStaffId": "same-staff",
        "msgtype": "text",
        "conversationType": "1",
        "text": {"content": texts[1]},
    }
    for _ in range(2):
        assert webhook(suite, tg)["state"] == "choose"
        result = suite.anon.call(
            "POST", DINGTALK, ding, headers=suite.channels.ding_headers()
        )
        assert result["state"] == "choose"
    return texts


def browser_task(suite: Suite, room: str, agent: str, texts: list[str]) -> str:
    """Approve the two H5 choices as the only sources of an internal task."""
    from team_im import inspect_discussion
    from team_tasks import complete, resource

    messages = history(suite.alice, room)
    assert [m["text"] for m in messages[3:5]] == texts
    assert messages[5]["mentions"] == [agent]
    discussion = inspect_discussion(
        suite.alice, f"{ROOMS}/{room}", messages[5]["id"], "completed"
    )
    assert discussion["calls"] == 1
    messages = history(suite.alice, room)
    assert len(messages) == 7 and messages[6]["author_id"] == agent
    sources = [m["id"] for m in messages[3:5]]
    request, token, worker = resource(suite, room, sources, agent)
    task = complete(suite, request, token, worker)
    internal = history(suite.alice, request["recipient"])
    assert any(m["task_id"] == task.rsplit("/", 1)[-1] for m in internal)
    assert history(suite.alice, room) == messages
    return task


def browser(suite: Suite) -> None:
    """Start with an independent database, even after a partial UI sign-in."""
    suite.alice = alice = suite.login(
        "alice", bootstrap=suite.env["FUNFLEET_TEAM_BOOTSTRAP"]
    )
    invite = alice.call("POST", "/api/v2/invitations", {"role": "member"})["invite"]
    suite.bob = bob = suite.login("bob", invite)
    project = alice.call("POST", "/api/v2/projects", {"name": "四端联调项目"})
    member = bob.call("GET", "/api/v2/me")["id"]
    alice.call(
        "POST",
        f"/api/v2/projects/{project['id']}/members",
        {"user": member, "role": "developer"},
    )
    agent = alice.call(
        "POST",
        "/api/v2/agents",
        {
            "name": "老王",
            "scope": "space",
            "persona": "总结已确认需求",
            "rules": "只讨论",
        },
    )
    twin = alice.call(
        "POST",
        ROOMS,
        {
            "kind": "group",
            "name": "四端联调",
            "members": [{"kind": "user", "id": member}],
        },
    )
    room = alice.call(
        "POST",
        ROOMS,
        {
            "kind": "group",
            "name": "四端联调",
            "external": "notice",
            "allow_model": True,
            "project_id": project["id"],
            "members": [
                {"kind": "user", "id": member},
                {"kind": "agent", "id": agent["id"]},
            ],
        },
    )
    # Only the fixture sees the callback secrets and internal Runner token.
    # A line on the private pipe marks each completed user interaction.
    with subprocess.Popen(
        ["node", "apps/funfleet-client/channels/test/clients.cjs"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        encoding="utf-8",
        env=dict(
            os.environ,
            TEAM_URL=suite.url,
            TEST_ALICE=alice.cookie,
            TEST_BOB=bob.cookie,
            TEST_TG_GRANT=suite.channels.grant(),
            ROOM_ID=room["id"],
            TWIN_ID=twin["id"],
        ),
    ) as process:

        def expect(step: str) -> None:
            assert (
                process.stdout and wait_for_input([process.stdout], [], [], 100)[0]
            ), step
            assert process.stdout.readline().strip() == step, step

        try:
            expect("webhooks")
            texts = browser_callbacks(suite)
            assert len(history(alice, room["id"])) == 3
            print(json.dumps(texts), file=process.stdin, flush=True)
            expect("notice")
            assert not history(alice, twin["id"])
            assert [m["text"] for m in history(alice, room["id"])[3:]] == texts
            fake = suite.channels
            with fake.lock:
                assert fake.lock.wait_for(lambda: bool(fake.wechat), 12)
                assert fake.wechat == [
                    {
                        "template_id": "notice-safe",
                        "touser": "open-test01",
                        "page": "pages/index/index",
                        "data": {"thing1": {"value": "群聊有新消息"}},
                    }
                ]
                print(json.dumps(fake.wechat[0]), file=process.stdin, flush=True)
            expect("task")
            task = browser_task(suite, room["id"], agent["id"], texts)
            print(json.dumps(task), file=process.stdin, flush=True)
            assert process.stdin
            process.stdin.close()
            assert process.wait(timeout=150) == 0
        finally:
            if process.poll() is None:
                process.kill()
    assert not history(alice, twin["id"])
    assert len(fake.wechat) == 1
    messages = history(alice, room["id"])
    assert len(messages) == 8
    assert messages[1]["reply_to"] == messages[0]["id"]
    assert messages[1]["author_id"] == messages[2]["author_id"]
    assert messages[0]["author_id"] != messages[1]["author_id"]
    assert messages[3]["author_id"] == messages[0]["author_id"]
    assert messages[4]["author_id"] == messages[1]["author_id"]
    assert messages[-1]["kind"] == "summary" and messages[-1]["author_kind"] == "system"
    assert "/srv/private" not in json.dumps(messages)
    print(
        "Verified four clients, duplicate callbacks, same-name room selection, WeChat "
        "consent and re-authentication, AI reply, Flutter-reviewed publication, "
        "draft audience changes, stale acknowledgements, cross-device withdrawal, "
        "group exit and re-entry via a short invitation",
        flush=True,
    )
