"""A changed source must stop each dependent turn and spare independent topics."""

import json
from copy import copy

from team_im import MEMORIES, inspect_discussion, key, post, project_room
from team_tasks import API


def run(previous, owner, bid, agent):
    suite = copy(previous)
    invite = owner.call("POST", API + "/invitations", {"role": "member"})
    suite.alice = suite.login(key(), invite["invite"])
    alice, bob, model = suite.alice, suite.bob, suite.model
    room = project_room(suite, bid, ["codex", agent])

    def held(*speakers, **fields):
        model.entered.clear()
        message = post(
            alice,
            room,
            "hold-" + key(),
            mentions=list(speakers),
            **{"topic": key(), **fields},
        )
        assert model.entered.wait(5)
        state = inspect_discussion(alice, room, message["id"], "running")
        assert state["calls"] == 1
        return message, json.loads(model.calls[-1]["input"])

    def stopped(trigger, reason):
        state = inspect_discussion(alice, room, trigger["id"], "cancelled")
        assert (
            state["reason"] == reason and not state["preview"] and state["calls"] == 1
        )

    def finished(trigger):
        state = inspect_discussion(alice, room, trigger["id"], "completed")
        assert state["calls"] == 1

    def withdraw(client, message):
        client.call(
            "DELETE", room + f"/messages/{message['id']}?version={message['version']}"
        )

    def answer(speaker, topic):
        message = post(alice, room, key(), mentions=[speaker], topic=topic)
        finished(message)
        history = alice.call("GET", room + "/messages?topic=" + topic)["messages"]
        return next(m for m in history if m["reply_to"] == message["id"])

    # A later ordinary message is outside the frozen request. An older
    # message actually included in history is a dependency.
    topic = key()
    source = post(alice, room, key(), topic=topic)
    model.release.clear()
    try:
        direct, request = held("codex", topic=topic)
        assert request["history"][0]["id"] == source["id"]
        unrelated, _ = held(agent)
        withdraw(alice, post(alice, room, key(), topic=topic))
        inspect_discussion(alice, room, direct["id"], "running")
        alice.call(
            "PATCH", room + "/messages/" + source["id"], {"text": key(), "version": 1}
        )
        stopped(direct, "SOURCE_CHANGED")
        inspect_discussion(alice, room, unrelated["id"], "running")
    finally:
        model.release.set()
    finished(unrelated)

    # A supplement reserved for a future speaker must not be lost simply
    # because the first speaker's payload was frozen before it arrived.
    model.release.clear()
    try:
        planned, _ = held(agent, "codex")
        state = inspect_discussion(bob, room, planned["id"], "running")
        extra = post(
            bob,
            room,
            key(),
            topic=planned["topic"],
            discussion_id=state["id"],
            discussion_generation=state["generation"],
        )
        unrelated, _ = held(agent)
        withdraw(bob, extra)
        stopped(planned, "SOURCE_CHANGED")
        inspect_discussion(alice, room, unrelated["id"], "running")
    finally:
        model.release.set()
    finished(unrelated)

    for change in ("message", "memory"):
        source = post(alice, room, key(), topic=key())
        note = alice.call(
            "POST",
            MEMORIES,
            {
                "scope": "group",
                "target_id": room.split("/")[-1],
                "agent_id": "codex",
                "source_id": source["id"],
                "text": key(),
            },
        )
        topic = key()
        first = answer("codex", topic)
        assert note["id"] in model.calls[-1]["input"]
        second = answer(agent, topic)
        assert first["id"] in model.calls[-1]["input"]
        model.release.clear()
        try:
            direct, request = held("codex")
            assert request["facts"][0]["id"] == note["id"]
            indirect, request = held(agent, reply_to=second["id"])
            assert request["reply_to"]["id"] == second["id"] and not request["facts"]
            planned, request = held(agent, "codex")
            assert not request["facts"]
            unrelated, request = held(agent)
            assert not request["facts"] and not request["history"]
            path = MEMORIES + "/" + note["id"]
            if change == "message":
                withdraw(alice, source)
                reason = "SOURCE_CHANGED"
            else:
                alice.call("PATCH", path, {"action": "forget", "version": 1})
                reason = "MEMORY_CHANGED"
            alice.call("GET", path, status=404)
            for reply in [first, second]:
                assert alice.call("GET", room + "/messages/" + reply["id"])["withdrawn"]
            for trigger in [direct, indirect, planned]:
                stopped(trigger, reason)
            inspect_discussion(alice, room, unrelated["id"], "running")
        finally:
            model.release.set()
        finished(unrelated)

    # A corrupt source journal cannot prove the two turns are independent.
    # Preserve the conservative room-wide stop, without blocking withdrawal.
    model.release.clear()
    try:
        damaged, _ = held(agent)
        other, _ = held("codex")
        with suite.db() as db:
            db.execute(
                "UPDATE im_turns SET sources='broken' WHERE discussion IN "
                "(SELECT id FROM im_discussions WHERE trigger_id=?)",
                [damaged["id"]],
            )
        withdraw(alice, other)
        stopped(damaged, "SOURCE_CHANGED")
        stopped(other, "SOURCE_CHANGED")
    finally:
        model.release.set()
    print(
        "4A05–08 simultaneous topics, frozen plans and supplements, direct and transitive "
        "withdrawal, independent completion and uncertain journal fallback verified",
        flush=True,
    )
