"""Verify audience and expiry fences on actual model inputs in the isolated Hub."""

from __future__ import annotations

import json
import time

from team_im import MEMORIES, ROOMS, inspect_discussion, key, post, project_room
from team_tasks import API


def check_audience(suite, owner, bid):
    alice, model = suite.alice, suite.model
    room = project_room(suite, bid, ["codex"])
    info = alice.call("GET", room)
    preview = room + "/agents/codex/preview"
    invitation = owner.call("POST", API + "/invitations", {"role": "guest"})
    guest = suite.login(key(), invitation["invite"])
    outsider = guest.call("GET", API + "/me")
    assert outsider["role"] == "guest"
    token = alice.call("POST", room + "/invites", {"version": info["version"]})
    joined = guest.call("POST", ROOMS + "/invites/accept", {"token": token["token"]})

    def note():
        return alice.call(
            "POST",
            MEMORIES,
            {
                "scope": "group",
                "agent_id": "codex",
                "target_id": info["id"],
                "text": key(),
            },
        )

    def check(fact, allowed):
        visible = alice.call("GET", preview)["memory_ids"]
        assert (fact["id"] in visible) == allowed
        trigger = post(alice, room, key(), topic=key(), mentions=["codex"])
        inspect_discussion(alice, room, trigger["id"], "completed")
        payload = model.calls[-1]["input"]
        assert (fact["text"] in payload) == allowed
        assert (fact["id"] in payload) == allowed

    # Create the note after admission, so the common history floor alone
    # cannot hide a defect in the audience check.
    fact = note()
    guest.call("GET", MEMORIES + "/" + fact["id"], status=404)
    check(fact, False)
    guest.call(
        "DELETE",
        room + f"/members/user/{outsider['id']}?version={joined['version']}",
    )
    check(fact, True)
    members = API + "/projects/" + info["project_id"] + "/members"
    alice.call("POST", members, {"user": bid, "role": "viewer"})
    check(fact, False)
    alice.call("POST", members, {"user": bid, "role": "developer"})
    check(fact, True)
    version = alice.call("GET", room)["version"]
    widened = alice.call("PATCH", room, {"version": version, "external": "full"})
    after = note()
    check(after, False)
    alice.call("PATCH", room, {"version": widened["version"], "external": "off"})
    check(after, True)
    assert fact["id"] not in alice.call("GET", preview)["memory_ids"]


def check_expiry(suite, bid, agent):
    alice, model = suite.alice, suite.model
    room = project_room(suite, bid, ["codex", agent])
    note = alice.call(
        "POST",
        MEMORIES,
        {
            "scope": "group",
            "agent_id": "codex",
            "target_id": room.split("/")[-1],
            "text": "积分兑换-" + key(),
            "expires": int(time.time()) + 180,
        },
    )
    topic = key()

    def answer(speaker):
        trigger = post(alice, room, key(), topic=topic, mentions=[speaker])
        inspect_discussion(alice, room, trigger["id"], "completed")
        rows = alice.call("GET", room + "/messages?topic=" + topic)["messages"]
        return next(m for m in rows if m["reply_to"] == trigger["id"])

    first = answer("codex")
    assert note["text"] in model.calls[-1]["input"]
    second = answer(agent)
    payload = model.calls[-1]["input"]
    assert first["id"] in payload and note["text"] not in payload
    model.entered.clear()
    model.release.clear()
    try:
        trigger = post(alice, room, "hold-" + key(), topic=key(), mentions=["codex"])
        assert model.entered.wait(5)
        assert note["text"] in model.calls[-1]["input"]
        with suite.db() as db:
            db.execute("UPDATE team_memories SET expires=0 WHERE id=?", [note["id"]])
        # Even a failed first request after expiry cannot undo the cleanup.
        alice.call("GET", MEMORIES + "/" + note["id"], status=404)
        for item in (first, second):
            entry = alice.call("GET", room + "/messages/" + item["id"])
            assert entry["withdrawn"] and not entry["text"]
        stopped = inspect_discussion(alice, room, trigger["id"], "cancelled")
        assert not stopped["preview"] and stopped["reason"] == "MEMORY_CHANGED"
    finally:
        model.release.set()
    answer("codex")
    payload = json.loads(model.calls[-1]["input"])
    assert not payload["facts"]
    assert all(row["author_kind"] == "user" for row in payload["history"])
    with suite.db() as db:
        assert db.execute(
            "SELECT status,text FROM team_memories WHERE id=?", [note["id"]]
        ).fetchone() == ("forgotten", "")
        assert (
            db.execute(
                "SELECT count(*) FROM audit_log WHERE user='system' AND action='memory.expire' AND target=?",
                [note["id"]],
            ).fetchone()[0]
            == 1
        )


def run(suite, owner, bid, agent):
    check_audience(suite, owner, bid)
    check_expiry(suite, bid, agent)
    print(
        "4A05 guest, viewer and channel memory restrictions, restored access, "
        "expiry during inference and transitive reply withdrawal verified",
        flush=True,
    )
