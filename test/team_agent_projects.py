"""Exercise project-local Agent permissions against the isolated Actions Hub."""

from __future__ import annotations

import json
from copy import copy

import team_agent_memory
import team_agent_skills
from team_im import (
    AGENTS,
    DISCUSSIONS,
    MEMORIES,
    ROOMS,
    SKILLS,
    asset_action,
    inspect_discussion,
    key,
    post,
    project_room,
)
from team_tasks import API, PROPOSALS, launch, resource

ACTIONS = ["mention", "host", "active", "read", "write"]


def pin(skill, policy="always"):
    return {"id": skill["id"], "version": skill["version"], "policy": policy}


def assignment(agent, version, actions, *skills):
    return {
        "agent_id": agent,
        "version": version,
        "actions": actions,
        "skills": list(skills),
    }


def check_memory(suite, agent, first, second):
    alice, bob = suite.alice, suite.bob
    bob_id = bob.call("GET", API + "/me")["id"]
    path = f"{API}/projects/{first}/members"
    restricted = alice.call(
        "POST", AGENTS, {"scope": "project", "project_id": first, "name": key()}
    )
    note = {"scope": "project", "target_id": second, "text": key()}
    alice.call("POST", MEMORIES, dict(note, agent_id=restricted["id"]), 404)
    alice.call("POST", path, {"user": bob_id, "role": "admin"})
    fact = bob.call("POST", MEMORIES, dict(note, agent_id=agent, target_id=first))
    alice.call("POST", path, {"user": bob_id, "role": "developer"})
    url = MEMORIES + "/" + fact["id"]
    assert not bob.call("GET", url)["can_review"]
    for action in ["edit", "forget"]:
        bob.call("PATCH", url, {"version": 1, "action": action, "text": key()}, 403)
    assert alice.call("GET", url)["text"] == fact["text"]
    return fact


def check_modes(suite, room, policy, agent, profile, skill):
    alice, model = suite.alice, suite.model
    info = alice.call("GET", room)
    request = post(alice, room, "architecture", topic=key())
    payload = {
        "conversation_id": info["id"],
        "trigger_id": request["id"],
        "mode": "active",
    }
    assert alice.call("POST", DISCUSSIONS, payload)["reason"] == "NO_MATCH"
    info = alice.call(
        "PATCH", room, {"version": info["version"], "mode": "host", "host_id": "codex"}
    )
    old = model.participants
    model.participants = [agent]
    try:
        for allowed in [False, True]:
            if allowed:
                alice.call("POST", policy, assignment(agent, 1, ACTIONS, pin(skill)))
            request = post(alice, room, key(), topic=key())
            start = len(model.calls)
            alice.call(
                "POST",
                DISCUSSIONS,
                dict(payload, mode="host", trigger_id=request["id"]),
            )
            result = inspect_discussion(
                alice, room, request["id"], "completed" if allowed else "failed"
            )
            host = model.calls[start]
            descriptions = json.loads(host["input"])["candidates"]
            assert (
                profile not in host["instructions"]
                and skill["content"] not in host["input"]
            )
            if allowed:
                assert len(descriptions) == 1 and descriptions[0]["id"] == agent
                assert profile in descriptions[0]["profile"]
                assert (
                    result["calls"] == 3
                    and skill["content"] in model.calls[start + 1]["input"]
                )
            else:
                assert not descriptions and result["reason"] == "INVALID_PROPOSAL"
                assert profile not in json.dumps(host)
    finally:
        model.participants = old


def check_task(suite, room, policy, agent, skill, other):
    alice = suite.alice
    message = post(alice, room, key())
    request, token, machine = resource(
        suite, room.split("/")[-1], [message["id"]], agent
    )
    alice.call("POST", PROPOSALS, dict(request, action="write"), 403)
    preview = alice.call("POST", PROPOSALS, request)
    assert preview["agent"]["assignment_version"] == 1
    assert [row["id"] for row in preview["agent"]["skills"]] == [skill["id"]]
    assert skill["content"] not in json.dumps(preview)
    path, decision, report = launch(suite, request, token, machine)
    alice.call("POST", path + "/approve", decision)
    start = report("begin", approval=decision["id"], digest=decision["digest"])
    assert skill["content"] in json.dumps(start["context"])
    assert other["content"] not in json.dumps(start["context"])
    report("completed", result="ok")
    # Revoking a local skill must invalidate pending work even if re-enabled
    # before the next worker heartbeat. A grant update has the same effect.
    for change in ["skill", "policy"]:
        if change == "policy":
            # Creating a new proposal collects previously expired previews.
            old = preview
            preview = alice.call("POST", PROPOSALS, request)
            alice.call(
                "POST",
                PROPOSALS + "/" + old["id"] + "/confirm",
                {"key": key(), "version": old["version"]},
                404,
            )
        path, decision, report = launch(suite, request, token, machine)
        alice.call("POST", path + "/approve", decision)
        if change == "skill":
            asset_action(alice, SKILLS, skill, "disable")
            asset_action(alice, SKILLS, skill, "enable")
        else:
            alice.call("POST", policy, assignment(agent, 1, []))
            alice.call(
                "POST", policy, assignment(agent, 2, ["mention", "read"], pin(skill))
            )
        assert report("begin", approval=decision["id"], digest=decision["digest"]) == {
            "stop": True
        }
        report("cancelled")
        assert alice.call("GET", path)["state"] == "cancelled"
        alice.call(
            "POST",
            PROPOSALS + "/" + preview["id"] + "/confirm",
            {"key": key(), "version": preview["version"]},
            410,
        )


def run(original):
    # A fresh member keeps per-person scheduling quotas independent from the
    # three-mode suite. No issuer override or live platform account is used.
    suite = copy(original)
    subject = key()
    invite = original.alice.call("POST", API + "/invitations", {"role": "member"})
    suite.alice = suite.login(subject, invite["invite"])
    alice, bob, model = suite.alice, suite.bob, suite.model
    bid = bob.call("GET", API + "/me")["id"]
    profile = "architecture " + key()
    agent = alice.call(
        "POST",
        AGENTS,
        {"name": "Architect", "scope": "space", "proactive": True, "persona": profile},
    )["id"]
    first = project_room(suite, bid, [agent])
    second = project_room(suite, bid, [agent, "codex"], mode="active")
    a, b = [alice.call("GET", r)["project_id"] for r in [first, second]]
    pa, pb = [f"{API}/projects/{p}/agents" for p in [a, b]]
    preview = f"/agents/{agent}/preview"
    assert alice.call("GET", pa)["can_manage"] and not bob.call("GET", pa)["can_manage"]
    default = next(
        row for row in alice.call("GET", pa)["agents"] if row["agent_id"] == agent
    )
    assert (
        default["version"] == 0
        and default["actions"] == ACTIONS
        and not default["skills"]
    )
    original.alice.call("GET", pa, status=404)
    original.alice.call("POST", pa, assignment(agent, 0, ACTIONS), 404)
    bob.call("POST", pa, assignment(agent, 0, ACTIONS), 403)
    suite.login(subject, problem="old").call(
        "POST", pa, assignment(agent, 0, ACTIONS), 403
    )
    note = check_memory(suite, agent, a, b)
    skills = []
    for project in [a, b]:
        draft = alice.call(
            "POST",
            SKILLS,
            {
                "name": key(),
                "scope": "project",
                "project_id": project,
                "content": key(),
            },
        )
        if project == a:
            alice.call("POST", pa, assignment(agent, 0, ACTIONS, pin(draft)), 404)
        skills.append(asset_action(alice, SKILLS, draft, "publish"))
    sa, sb = skills
    for body, status in [
        (assignment(agent, 0, ACTIONS, pin(sb)), 403),
        (assignment(agent, 0, ACTIONS, pin(sa), pin(sa)), 409),
        (assignment(agent, 0, ACTIONS, pin(sa, "install")), 400),
        (assignment(agent, 0, ["invalid"]), 400),
        (assignment(agent, 0, ["read", "read"]), 400),
        (assignment(agent, 0, [], pin(sa)), 400),
    ]:
        alice.call("POST", pa, body, status)
    private_agent = alice.call("POST", AGENTS, {"scope": "personal", "name": key()})
    alice.call("POST", pa, assignment(private_agent["id"], 0, ACTIONS), 404)
    local_agent = alice.call(
        "POST",
        AGENTS,
        {"scope": "project", "project_id": a, "name": key(), "skills": [pin(sa)]},
    )
    alice.call("POST", pa, assignment(local_agent["id"], 0, ACTIONS, pin(sa)), 409)
    alice.call("POST", pb, assignment(local_agent["id"], 0, ACTIONS), 404)
    for policy, skill in [(pa, sa), (pb, sb)]:
        body = assignment(agent, 0, ["mention", "read"], pin(skill))
        assert alice.call("POST", policy, body)["version"] == 1
        alice.call("POST", policy, body, 409)
        refs = alice.call("GET", SKILLS + "/" + skill["id"] + "/versions")["references"]
        assert any(
            row["id"] == agent and row["project_id"] == skill["project_id"]
            for row in refs
        )
    assert alice.call("GET", AGENTS + "/" + agent)["skills"] == []
    assert sa["id"] not in json.dumps(bob.call("GET", pb))
    for room, selected, excluded in [(first, sa, sb), (second, sb, sa)]:
        visible = bob.call("GET", room + preview)
        assert [item["id"] for item in visible["skills"]] == [selected["id"]]
        assert visible["skills"][0]["project_id"] == selected["project_id"]
        assert (note["id"] in visible["memory_ids"]) == (room == first)
        alice.call("POST", room + preview, {"skills": [excluded["id"]]}, 422)
        alice.call("POST", room + preview, {"action": "write"}, 403)
        trigger = post(alice, room, key(), mentions=[agent])
        inspect_discussion(alice, room, trigger["id"], "completed")
        sent = model.calls[-1]["input"]
        assert selected["content"] in sent and excluded["content"] not in sent
        assert (note["text"] in sent) == (room == first)
    customer = alice.call(
        "POST",
        ROOMS,
        {
            "kind": "group",
            "name": "Customer",
            "project_id": a,
            "members": [{"kind": "agent", "id": agent}],
            "external": "full",
            "allow_model": True,
        },
    )
    external = ROOMS + "/" + customer["id"]
    shown = alice.call("GET", external + preview)
    assert not shown["skills"] and not shown["memory_ids"]
    alice.call("POST", external + preview, {"skills": [sa["id"]]}, 422)
    trigger = post(alice, external, key(), mentions=[agent])
    inspect_discussion(alice, external, trigger["id"], "completed")
    assert all(
        value not in model.calls[-1]["input"]
        for value in [sa["id"], sa["content"], note["text"]]
    )
    check_modes(suite, second, pb, agent, profile, sb)
    check_task(suite, first, pa, agent, sa, sb)
    # A different project's policy must not stop this request. The local
    # revocation must discard its preview and late completion, even on regrant.
    model.entered.clear()
    model.release.clear()
    try:
        trigger = post(alice, first, "hold-" + key(), mentions=[agent])
        assert model.entered.wait(5)
        alice.call("POST", pb, assignment(agent, 2, ACTIONS, pin(sb, "manual")))
        inspect_discussion(alice, first, trigger["id"], "running")
        alice.call("POST", pa, assignment(agent, 3, []))
        alice.call("GET", first + preview, status=403)
        # Use a fresh topic so the existing conversation's stop-in-progress
        # lock cannot mask the independent Agent authorization check.
        alice.call(
            "POST",
            first + "/messages",
            {
                "text": key(),
                "client_msg_id": key(),
                "mentions": [agent],
                "topic": key(),
            },
            403,
        )
        alice.call("POST", pa, assignment(agent, 4, ["mention", "read"], pin(sa)))
    finally:
        model.release.set()
    result = inspect_discussion(alice, first, trigger["id"], "cancelled")
    assert result["reason"] == "CONFIGURATION_CHANGED" and not result["preview"]
    assert not alice.call("GET", second + preview)["skills"][0]["loaded"]
    manual = alice.call("POST", second + preview, {"skills": [sb["id"]]})
    assert manual["skills"][0]["loaded"]
    alice.call("POST", f"{API}/projects/{b}/members", {"user": bid, "role": "viewer"})
    bob.call("GET", pb, status=403)
    assert not alice.call("GET", second + preview)["skills"]
    alice.call("POST", second + preview, {"skills": [sb["id"]]}, 422)
    team_agent_memory.run(suite, original.alice, bid, agent)
    team_agent_skills.run(original, bid)
    print(
        "4A03–06 one Agent, two projects, audience filtering and in-flight revocation verified",
        flush=True,
    )
