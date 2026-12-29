"""Verify audience and expiry fences on actual model inputs in the isolated Hub."""

from __future__ import annotations

import json
import time
from urllib.parse import quote

import team_topic_sources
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
    suite.bob.call("GET", MEMORIES + "/" + fact["id"], status=404)
    assert not suite.bob.call("GET", MEMORIES + "?q=" + fact["text"])["memories"]
    check(fact, False)
    alice.call("POST", members, {"user": bid, "role": "developer"})
    assert suite.bob.call("GET", MEMORIES + "/" + fact["id"])["text"] == fact["text"]
    check(fact, True)
    version = alice.call("GET", room)["version"]
    widened = alice.call("PATCH", room, {"version": version, "external": "full"})
    after = note()
    check(after, False)
    alice.call("PATCH", room, {"version": widened["version"], "external": "off"})
    check(after, True)
    assert fact["id"] not in alice.call("GET", preview)["memory_ids"]
    # Even the space owner is a guest when joining a foreign project room
    # through a share code. Create a note *after* joining to test the ACL.
    version = alice.call("GET", room)["version"]
    code = alice.call("POST", room + "/invites", {"version": version})
    joined = owner.call("POST", ROOMS + "/invites/accept", {"token": code["token"]})
    assert not joined["internal"]
    recent = note()
    owner.call("GET", MEMORIES + "/" + recent["id"], status=404)
    assert not owner.call("GET", MEMORIES + "?q=" + recent["text"])["memories"]
    check(recent, False)


def check_recall(suite, bid):
    alice, bob, model = suite.alice, suite.bob, suite.model
    room = project_room(suite, bid, ["codex"])
    data = {"scope": "group", "agent_id": "codex", "target_id": room.split("/")[-1]}
    prompt = "hold-积分兑换"
    target = alice.call(
        "POST", MEMORIES, dict(data, text=prompt + " API   Review\n审核 " + key())
    )
    private = alice.call(
        "POST", MEMORIES, {"scope": "user", "agent_id": "codex", "text": prompt + key()}
    )
    for _ in range(65):
        alice.call("POST", MEMORIES, dict(data, text="无关条目-" + key()))
    for term in ("积", "积分", "积分兑", "积分兑换", "api REVIEW   审核"):
        search = MEMORIES + "?agent_id=codex&q=" + quote(term)
        results = {m["id"] for m in bob.call("GET", search)["memories"]}
        assert target["id"] in results and private["id"] not in results
    preview = room + "/agents/codex/preview"
    selected = alice.call("POST", preview, {"text": prompt})["memory_ids"]
    assert len(selected) == 8 and selected[0] == target["id"]
    assert private["id"] not in selected
    model.entered.clear()
    model.release.clear()
    try:
        trigger = post(alice, room, prompt, topic=key(), mentions=["codex"])
        assert model.entered.wait(5)
        facts = json.loads(model.calls[-1]["input"])["facts"]
        assert [fact["id"] for fact in facts] == selected
        assert facts[0]["text"] == target["text"]
        # A ranking change is not a revocation of existing references.
        for _ in range(8):
            alice.call("POST", MEMORIES, dict(data, text=prompt + key()))
        assert (
            target["id"]
            not in alice.call("POST", preview, {"text": prompt})["memory_ids"]
        )
    finally:
        model.release.set()
    inspect_discussion(alice, room, trigger["id"], "completed")
    path = MEMORIES + "/" + target["id"]
    update = alice.call("PATCH", path, {"version": 1, "action": "edit", "text": key()})
    search = MEMORIES + "?agent_id=codex&q=" + quote("api review 审核")
    assert not bob.call("GET", search)["memories"]
    search = MEMORIES + "?agent_id=codex&q=" + update["text"]
    assert bob.call("GET", search)["memories"][0]["id"] == target["id"]
    alice.call("PATCH", path, {"version": update["version"], "action": "forget"})
    assert not bob.call("GET", search)["memories"]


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
    check_recall(suite, bid)
    team_topic_sources.run(suite, owner, bid, agent)
    print(
        "4A05 guest, viewer and channel memory restrictions, restored access, "
        "expiry, transitive withdrawal, Chinese recall, ranking and frozen turns verified",
        flush=True,
    )
