"""Exercise Skill matching, immutable resources and audience checks in an isolated Hub."""

import json
from urllib.parse import quote

from team_im import (
    AGENTS,
    DISCUSSIONS,
    SKILLS,
    asset_action,
    inspect_discussion,
    key,
    post,
    project_room,
)
from team_tasks import API, PROPOSALS, resource


def publish(alice, **fields):
    draft = alice.call("POST", SKILLS, {"name": key(), "scope": "space", **fields})
    return asset_action(alice, SKILLS, draft, "publish")


def pin(skill, policy):
    return {"id": skill["id"], "version": skill["version"], "policy": policy}


def discussion(alice, room, text, *, mode="active", state="completed", **options):
    message = post(alice, room, text, topic=key())
    alice.call(
        "POST",
        DISCUSSIONS,
        {
            "conversation_id": room.split("/")[-1],
            "trigger_id": message["id"],
            "mode": mode,
            **options,
        },
    )
    return inspect_discussion(alice, room, message["id"], state)


def check_matching(suite, bid):
    alice, model = suite.alice, suite.model
    for bad in ("bad", ["  "], [123], ["a\nb"], ["词" * 33], ["x"] * 33):
        alice.call(
            "POST", SKILLS, {"name": key(), "content": key(), "triggers": bad}, 400
        )
    missing = alice.call(
        "POST", SKILLS, {"name": key(), "content": "[Absent](missing.md)"}
    )
    alice.call(
        "POST",
        SKILLS + "/" + missing["id"] + "/action",
        {"version": 1, "action": "publish"},
        400,
    )
    guide, skipped, draft_text = key(), key(), key()
    attachment = {"path": "refs/check.md", "content": guide + " [Nested](extra.txt)"}
    demand = publish(
        alice,
        name="Traceability",
        description="shipping",
        tags=["数据库"],
        triggers=["重点核查", "Tax form"],
        content="[Guide](refs/check.md) [Repeat](refs/check.md#example)",
        files=[attachment, {"path": "extra.txt", "content": skipped}],
    )
    manual = publish(alice, name="manualonly", content=key())
    other = publish(alice, name="unrelated", content=key())
    query = alice.call("GET", SKILLS + "?q=" + quote("重点核查"))
    assert [item["id"] for item in query["skills"]] == [demand["id"]]
    assert not alice.call("GET", SKILLS + "?q=null")["skills"]
    profile = {
        "name": key(),
        "scope": "space",
        "skills": [pin(demand, "demand"), pin(manual, "manual"), pin(other, "demand")],
        "proactive": True,
    }
    agent = alice.call("POST", AGENTS, profile)["id"]
    persona = "重点核查 " + key()
    blocked = alice.call(
        "POST", AGENTS, dict(profile, name=key(), persona=persona, model="codex-test")
    )["id"]
    room = project_room(suite, bid, [agent, blocked, "codex"], mode="active")
    group = alice.call("GET", room)
    project = API + "/projects/" + group["project_id"]
    alice.call(
        "POST",
        project + "/model-policy",
        {
            "version": 0,
            "models": ["gpt-5.4"],
            "discussion_origin": suite.env["FUNFLEET_TEAM_MODEL_URL"].removesuffix(
                "/v1/responses"
            ),
            "runner_origins": [],
            "allow_guests": False,
        },
    )
    preview = room + "/agents/" + agent + "/preview"
    for text, expected in [
        ("TRACEABILITY", "name"),
        ("shipping", "description"),
        ("请讨论数据库索引", "tag"),
        ("Review the TAX FORM", "trigger"),
        ("重点核查", "trigger"),
        ("重点", None),
        ("null", None),
    ]:
        result = alice.call("POST", preview, {"text": text})
        skills = result["skills"]
        assert [s["load_reason"] for s in skills] == [expected, None, None]
        assert skills[0]["reference_count"] == int(bool(expected))
        assert all(
            v not in json.dumps(result) for v in (guide, skipped, attachment["path"])
        )
    draft = alice.call(
        "PATCH",
        SKILLS + "/" + demand["id"],
        {"version": 1, "files": [dict(attachment, content=draft_text)]},
    )
    assert draft["status"] == "draft" and draft["published_version"] == 1
    calls = len(model.calls)
    for text in ("null", manual["name"]):
        assert discussion(alice, room, text)["reason"] == "NO_MATCH"
    assert len(model.calls) == calls
    result = discussion(alice, room, key(), skills=[manual["id"]])
    assert result["calls"] == 1
    assert result["turns"][0]["skills"][1]["load_reason"] == "manual"
    assert manual["content"] in model.calls[-1]["input"]
    assert guide not in model.calls[-1]["input"]
    for text, reason in (
        ("重点核查", "trigger"),
        ("shipping", "description"),
        ("数据库", "tag"),
    ):
        result = discussion(alice, room, text)
        assert result["calls"] == 1 and result["turns"][0]["agent_id"] == agent
        actual = result["turns"][0]["skills"][0]
        assert actual["load_reason"] == reason and actual["reference_count"] == 1
        raw = model.calls[-1]["input"]
        assert json.loads(raw)["skills"][0]["references"] == [attachment]
        assert all(
            v not in raw for v in (skipped, draft_text, manual["content"], blocked)
        )
        assert all(
            v not in json.dumps(result) for v in (guide, skipped, attachment["path"])
        )
    # A denied agent must not be listed in the host prompt even if the
    # simulated model knows the ID and tries to invite it anyway.
    info = alice.call("GET", room)
    alice.call(
        "PATCH", room, {"version": info["version"], "mode": "host", "host_id": "codex"}
    )
    saved = model.participants
    model.participants = [blocked]
    try:
        result = discussion(alice, room, "重点核查", mode="host", state="failed")
        assert result["reason"] == "INVALID_PROPOSAL" and result["calls"] == 1
        raw = model.calls[-1]["input"]
        assert [item["id"] for item in json.loads(raw)["candidates"]] == [agent]
        assert all(v not in raw for v in (blocked, persona, guide, attachment["path"]))
    finally:
        model.participants = saved
    alice.call("POST", project + "/members", {"user": bid, "role": "viewer"})
    hidden = alice.call("POST", preview, {"text": "重点核查"})
    assert demand["id"] not in json.dumps(hidden)
    alice.call("POST", preview, {"skills": [demand["id"]]}, 422)
    trigger = post(alice, room, "重点核查", mentions=[agent])
    inspect_discussion(alice, room, trigger["id"], "completed")
    assert not json.loads(model.calls[-1]["input"])["skills"]
    with suite.db() as db:
        records = list(db.execute("SELECT skills FROM im_turns"))
        logs = list(db.execute("SELECT * FROM audit_log"))
        for marker in (guide, skipped, draft_text, attachment["path"]):
            assert marker not in repr(records) and marker not in repr(logs)


def check_budget(suite, bid):
    alice, model = suite.alice, suite.model
    large = publish(
        alice,
        content="[Required guide](guide.txt)",
        files=[{"path": "guide.txt", "content": "X" * 32768}],
    )
    profile = {"name": key(), "scope": "space", "skills": [pin(large, "always")]}
    agent = alice.call("POST", AGENTS, profile)["id"]
    room = project_room(suite, bid, [agent])
    calls = len(model.calls)
    trigger = post(alice, room, key(), mentions=[agent])
    result = inspect_discussion(alice, room, trigger["id"], "failed")
    assert result["reason"] == "BUDGET_EXHAUSTED" and result["calls"] == 0
    request, _, _ = resource(suite, room.split("/")[-1], [trigger["id"]], agent)
    alice.call("POST", PROPOSALS, request, 413)
    info = alice.call("GET", room)
    alice.call("PATCH", room, {"version": info["version"], "external": "full"})
    alice.call("GET", room + "/agents/" + agent + "/preview", status=422)
    trigger = post(alice, room, key(), mentions=[agent])
    result = inspect_discussion(alice, room, trigger["id"], "failed")
    assert result["reason"] == "SKILL_UNAVAILABLE" and result["calls"] == 0
    assert len(model.calls) == calls


def run(suite, bid):
    check_matching(suite, bid)
    check_budget(suite, bid)
    print(
        "4A04–07 trigger reasons, reviewed direct files, active and host filtering, "
        "restricted groups and oversized contexts verified",
        flush=True,
    )
