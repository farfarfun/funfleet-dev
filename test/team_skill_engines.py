"""Check reviewed Skill compatibility independently of the transport fixture."""

import json

from team_agent_skills import pin, publish
from team_im import AGENTS, ROLES, SKILLS, inspect_discussion, key, post, project_room
from team_tasks import API


def scoped(alice, engine, **options):
    text = f"---\nengine: {engine}\nallowed-tools: []\n---\n" + key()
    skill = publish(alice, content=text, **options)
    assert skill["required_engine"] == engine
    return skill


def run(suite, bid):
    alice = suite.alice
    assert suite.env["FUNFLEET_TEAM_CHAT_URL"].endswith("/chat/completions")
    for invalid in [
        {"content": "---\nengine: codex\nengine: chat\n---\nDuplicate"},
        {"content": "---\nengine: chat\nENGINE: chat\n---\nDuplicate"},
        {"content": "---\nengine: other\n---\nUnknown"},
        {"content": "---\nengine: chat\nallowed-tools: [shell]\n---\nForbidden"},
        {"content": key(), "required_engine": "chat"},
    ]:
        alice.call("POST", SKILLS, {"name": key(), **invalid}, 400)
    shared = publish(alice, content=key())
    assert shared["required_engine"] is None
    variants = {engine: scoped(alice, engine) for engine in ("codex", "chat")}
    for engine, other in [("codex", "chat"), ("chat", "codex")]:
        profile = {"name": key(), "scope": "space", "engine": engine}
        wrong = pin(variants[other], "manual")
        alice.call("POST", AGENTS, dict(profile, skills=[wrong]), 422)
        role = alice.call(
            "POST", ROLES, {"scope": "space", "name": key(), "skills": [wrong]}
        )
        alice.call("POST", AGENTS, dict(profile, role_id=role["id"]), 422)
        pins = [pin(variants[engine], "always"), pin(shared, "always")]
        agent = alice.call("POST", AGENTS, dict(profile, skills=pins))
        aid = agent["id"]
        alice.call("PATCH", AGENTS + "/" + aid, {"version": 1, "engine": other}, 422)
        room = project_room(suite, bid, [aid])
        preview = room + "/agents/" + aid + "/preview"
        assert len(alice.call("GET", preview)["skills"]) == 2
        if engine == "chat":
            for action in ("read", "write"):
                alice.call("POST", preview, {"action": action}, 403)
        project = alice.call("GET", room)["project_id"]
        path = API + "/projects/" + project + "/agents"
        local = {"scope": "project", "project_id": project}
        good = pin(scoped(alice, engine, **local), "always")
        bad = pin(scoped(alice, other, **local), "always")
        grant = {"agent_id": aid, "version": 0, "actions": ["mention"]}
        alice.call("POST", path, dict(grant, skills=[bad]), 422)
        alice.call("POST", path, dict(grant, skills=[good]))
        trigger = post(alice, room, key(), mentions=[aid])
        answer = inspect_discussion(alice, room, trigger["id"], "completed")
        skills = answer["turns"][0]["skills"]
        assert [s["id"] for s in skills if s["loaded"]] == [
            p["id"] for p in [*pins, good]
        ]
        # Simulate a historical project assignment from before the Agent
        # switched engines. Runtime must recheck the reviewed header too.
        with suite.db() as db:
            db.execute(
                "UPDATE team_project_agents SET skills=? WHERE project=? AND agent=?",
                [json.dumps([bad]), project, aid],
            )
        alice.call("GET", preview, status=422)
        trigger = post(alice, room, key(), mentions=[aid])
        denied = inspect_discussion(alice, room, trigger["id"], "failed")
        assert denied["reason"] == "SKILL_UNAVAILABLE" and denied["calls"] == 0
        alice.call("POST", path, dict(grant, version=1, skills=[good]))
        assert len(alice.call("GET", preview)["skills"]) == 3
    print(
        "4A02–04 reviewed engine headers, role and project bindings, stale pins and "
        "Codex-only execution verified",
        flush=True,
    )
