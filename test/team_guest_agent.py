"""Exercise one opt-in customer-facing Agent alongside its internal identity."""

import json
from contextlib import contextmanager
from copy import copy

from team_agent_projects import ACTIONS, assignment
from team_agent_skills import discussion, pin, publish
from team_im import (
    AGENTS,
    MEMORIES,
    ROLES,
    ROOMS,
    SKILLS,
    asset_action,
    inspect_discussion,
    key,
    post,
    project_room,
)
from team_tasks import API, PROPOSALS, resource


def check_scope(alice, project):
    # A declaration is explicit, byte bounded and belongs only to a space
    # Agent. Editing scope in either direction cannot restore an old opt-in.
    base = {"name": key(), "scope": "space", "guest_persona": key()}
    for invalid in (
        {"scope": "personal"},
        {"scope": "project", "project_id": project},
        {"guest_persona": "   "},
        {"guest_persona": "API_KEY=" + key()},
        {"guest_persona": "https://example.invalid"},
        {"guest_persona": "字" * 1366},
        {"guest_persona": "a" * 4097},
    ):
        alice.call("POST", AGENTS, {**base, **invalid}, 400)
    row = alice.call("POST", AGENTS, dict(base, guest_persona="a" * 4096))
    assert len(row["guest_persona"]) == 4096
    for scope in ("personal", "space"):
        path = AGENTS + "/" + row["id"]
        change = {"version": row["version"], "scope": scope}
        alice.call(
            "PATCH",
            path,
            dict(change, guest_persona=key()),
            400,
        )
        row = alice.call("PATCH", path, change)
        assert not row.get("guest_persona")


def run(suite):
    # Give the project owner a separate discussion quota. Only the existing
    # site owner issues invitations and reviews the shared Skill.
    site = suite.alice
    suite = copy(suite)
    member = site.call("POST", API + "/invitations", {"role": "member"})
    suite.alice = suite.login(key(), member["invite"])
    alice, bob, model = suite.alice, suite.bob, suite.model
    bid = bob.call("GET", API + "/me")["id"]
    invite = site.call("POST", API + "/invitations", {"role": "guest"})
    guest = suite.login(key(), invite["invite"])
    skill = publish(site, name="invoices " + key(), content=key())
    role = alice.call(
        "POST",
        ROLES,
        {
            "scope": "space",
            "name": key(),
            "persona": "architecture " + key(),
            "rules": key(),
            "skills": [pin(skill, "always")],
        },
    )
    agent = alice.call(
        "POST",
        AGENTS,
        {
            "scope": "space",
            "name": key(),
            "role_id": role["id"],
            "model": "codex-test",
            "proactive": True,
        },
    )
    aid = agent["id"]
    path = AGENTS + "/" + aid
    public = key()
    assert not agent.get("guest_persona")
    internal = project_room(suite, bid, [aid])
    room = project_room(suite, bid, [aid, "codex"], mode="active")
    group = alice.call("GET", room)
    assert not group["has_guests"]
    check_scope(alice, group["project_id"])
    preview = room + "/agents/" + aid + "/preview"

    def note(target):
        return alice.call(
            "POST",
            MEMORIES,
            {
                "agent_id": aid,
                "scope": "group",
                "target_id": target.split("/")[-1],
                "text": key(),
            },
        )

    def join(client, target):
        version = alice.call("GET", target)["version"]
        code = alice.call("POST", target + "/invites", {"version": version})
        joined = client.call(
            "POST", ROOMS + "/invites/accept", {"token": code["token"]}
        )
        assert not joined["internal"] and joined["has_guests"]

    @contextmanager
    def membership_change():
        before = guest.call("GET", room)["seq"]
        yield
        after = guest.call("GET", room)["seq"]
        assert after > before
        delta = guest.call("GET", room + f"/events?after={before}")
        assert not delta["reset"] and delta["next"] >= after
        assert any(e["kind"] == "member" and e["seq"] > before for e in delta["events"])

    def hidden():
        assert aid not in {m["id"] for m in guest.call("GET", room)["members"]}
        guest.call("GET", preview, status=404)
        guest.call(
            "POST",
            room + "/messages",
            {"client_msg_id": key(), "text": key(), "mentions": [aid], "topic": key()},
            404,
        )

    ordinary = note(internal)
    topic = key()
    before = post(alice, room, key(), topic=topic, mentions=[aid])
    inspect_discussion(alice, room, before["id"], "completed")
    history = alice.call("GET", room + "/messages")["messages"]
    previous = next(row for row in history if row["reply_to"] == before["id"])
    join(guest, room)
    assert alice.call("GET", room)["has_guests"]
    hidden()
    guest.call("GET", room + "/messages/" + previous["id"], status=404)
    bob.call("PATCH", path, {"version": 1, "guest_persona": public}, 403)
    with membership_change():
        enabled = alice.call("PATCH", path, {"version": 1, "guest_persona": public})
    assert enabled["guest_persona"] == public
    copied = asset_action(alice, AGENTS, enabled, "copy")
    assert not copied.get("guest_persona")
    # Project grants can still turn off all guest discussion modes. A read
    # grant alone must not let the guest discover or address this Agent.
    policy = f"{API}/projects/{group['project_id']}/agents"
    untouched = alice.call("GET", internal)["seq"]
    for version, actions in enumerate(([], ["read"], ACTIONS)):
        with membership_change():
            alice.call("POST", policy, assignment(aid, version, actions))
        if "mention" not in actions:
            hidden()
    assert alice.call("GET", internal)["seq"] == untouched
    recent = note(room)
    private = [
        role["id"],
        role["name"],
        role["persona"],
        role["rules"],
        skill["id"],
        skill["name"],
        skill["content"],
        ordinary["id"],
        ordinary["text"],
        recent["id"],
        recent["text"],
        before["id"],
        before["text"],
        previous["id"],
    ]

    def assert_public(request):
        assert all(marker not in json.dumps(request) for marker in private)
        assert request["model"] == "codex-test" and public in request["instructions"]
        payload = json.loads(request["input"])
        assert payload["speaker"]["id"] == aid
        assert payload["speaker"]["name"] == agent["name"]
        assert not payload["skills"] and not payload["facts"]

    def assert_internal():
        assert not alice.call("GET", internal)["has_guests"]
        trigger = post(alice, internal, key(), topic=key(), mentions=[aid])
        inspect_discussion(alice, internal, trigger["id"], "completed")
        raw = json.dumps(model.calls[-1])
        assert all(
            token in raw
            for token in [
                role["persona"],
                role["rules"],
                skill["content"],
                ordinary["text"],
            ]
        )
        assert public not in raw and recent["text"] not in raw

    shown = guest.call("GET", room)
    assert shown["has_guests"] and shown["can_discuss"]
    assert aid in {m["id"] for m in shown["members"] if m["guest_ready"]}
    assert not shown["can_execute"] and public not in json.dumps(shown)
    assert all(marker not in json.dumps(shown) for marker in private)
    for url in [
        path,
        path + "/versions",
        ROLES + "/" + role["id"],
        SKILLS + "/" + skill["id"],
        MEMORIES + "/" + recent["id"],
    ]:
        guest.call("GET", url, status=404)
    guest.call("POST", preview, {"action": "read"}, 403)
    for sender in [guest, alice]:
        summary = sender.call("GET", preview)
        assert not summary["skills"] and not summary["memory_ids"]
        sender.call("POST", preview, {"skills": [skill["id"]]}, 422)
        # Even an explicit quote from the owner cannot lift the shared
        # history floor or reveal a private reply to the new audience.
        quote = {"reply_to": previous["id"]} if sender is alice else {}
        trigger = post(sender, room, key(), topic=topic, mentions=[aid], **quote)
        state = inspect_discussion(guest, room, trigger["id"], "completed")
        assert (
            not state["turns"] and not state["preview"] and not state["can_interject"]
        )
        assert_public(model.calls[-1])
    assert_internal()
    request, _, _ = resource(suite, group["id"], [trigger["id"]], aid)
    # The receiving team uses the same identity in the same project. Only
    # that room's preview may include the internal Skill and its group fact.
    recipient = ROOMS + "/" + request["recipient"]
    room_info = alice.call("GET", recipient)
    joined = alice.call(
        "POST",
        recipient + "/members",
        {"version": room_info["version"], "kind": "agent", "id": aid},
    )
    assert joined["project_id"] == group["project_id"] and not joined["has_guests"]
    fact = note(recipient)
    private.extend([fact["id"], fact["text"]])
    target = recipient + "/agents/" + aid + "/preview"
    internal_preview = alice.call("GET", target)
    assert internal_preview["memory_ids"] == [fact["id"]]
    assert [s["id"] for s in internal_preview["skills"]] == [skill["id"]]
    guest.call("GET", recipient, status=404)
    guest.call("GET", target, status=404)
    assert not alice.call("GET", preview)["memory_ids"]
    guest.call("POST", PROPOSALS, request, 403)
    alice.call("POST", PROPOSALS, dict(request, skills=[skill["id"]]), 422)
    proposal = alice.call("POST", PROPOSALS, request)["agent"]
    assert proposal["id"] == aid and not proposal["skills"]
    assert not {"persona", "rules", "guest_persona"}.intersection(proposal)

    # The same audience filter precedes matching. A role or Skill keyword
    # alone cannot signal interest or enter a host's candidate list.
    for text in ("architecture", "invoices"):
        assert discussion(alice, room, text)["reason"] == "NO_MATCH"
    result = discussion(guest, room, public)
    assert result["calls"] == 1 and not result["turns"]
    assert_public(model.calls[-1])
    version = alice.call("GET", room)["version"]
    alice.call("PATCH", room, {"version": version, "mode": "host", "host_id": "codex"})
    saved = model.participants
    model.participants = [aid]
    try:
        start = len(model.calls)
        result = discussion(alice, room, key(), mode="host")
        assert result["calls"] == 3
        host, speaker, recap = model.calls[start:]
        candidates = json.loads(host["input"])["candidates"]
        assert [item["id"] for item in candidates] == [aid]
        assert public in candidates[0]["profile"]
        assert all(marker not in json.dumps([host, recap]) for marker in private)
        assert_public(speaker)
    finally:
        model.participants = saved

    # A regular account invited from outside the project is a room guest too.
    outside = project_room(suite, bid, [aid])
    join(site, outside)
    trigger = post(alice, outside, key(), mentions=[aid])
    inspect_discussion(alice, outside, trigger["id"], "completed")
    assert_public(model.calls[-1])

    model.entered.clear()
    model.release.clear()
    try:
        trigger = post(guest, room, "hold-" + key(), topic=key(), mentions=[aid])
        assert model.entered.wait(5)
        assert_public(model.calls[-1])
        with membership_change():
            disabled = alice.call(
                "PATCH", path, {"version": enabled["version"], "guest_persona": ""}
            )
        stopped = inspect_discussion(alice, room, trigger["id"], "cancelled")
        assert not stopped["preview"] and stopped["reason"] == "CONFIGURATION_CHANGED"
        hidden()
        message = guest.call("GET", room + "/messages/" + trigger["id"])
        assert aid not in message["mentions"]
    finally:
        model.release.set()
    rolled = asset_action(
        alice, AGENTS, disabled, "rollback", target_version=enabled["version"]
    )
    assert not rolled.get("guest_persona")
    hidden()
    assert_internal()
    assert not any(
        item["reply_to"] == trigger["id"]
        for item in alice.call("GET", room + "/messages")["messages"]
    )
    print(
        "4A03–08 scoped guest persona, all senders and modes, internal isolation, "
        "explicit opt-in, rollback and revocation during inference verified",
        flush=True,
    )
