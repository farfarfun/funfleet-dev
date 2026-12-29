"""Cross-engine identity and authorization checks on a single loopback gateway."""

import json

import team_skill_engines
from team_im import (
    AGENTS,
    MEMORIES,
    asset_action,
    inspect_discussion,
    key,
    post,
    project_room,
)
from team_tasks import API, PROPOSALS, resource


def chat(handler, model, data):
    assert set(data) == {
        "model",
        "messages",
        "tool_choice",
        "stream",
        "store",
        "max_completion_tokens",
    }
    assert data["tool_choice"] == "none" and data["stream"] is data["store"] is False
    assert data["max_completion_tokens"] == 512
    system, message = data["messages"]
    assert system["role"] == "system" and message["role"] == "user"
    prompt = json.loads(message["content"])["request"]
    if prompt.startswith("hold-"):
        model.entered.set()
        model.release.wait(10)
    answer = {"role": "assistant", "content": "One isolated chat answer"}
    if prompt.startswith("unsafe-"):
        answer["tool_calls"] = [{"type": "function"}]
    choice = {"index": 0, "finish_reason": "stop", "message": answer}
    response = {"choices": [choice], "usage": {"total_tokens": 99}}
    if prompt.startswith("missing-"):
        del response["usage"]
    if prompt.startswith("truncated-"):
        choice["finish_reason"] = "length"
    if prompt.startswith("duplicate-"):
        response["choices"].append(choice)
    body = json.dumps(response).encode()
    try:
        handler.send_response(200)
        handler.send_header("Content-Type", "application/json")
        handler.send_header("Content-Length", str(len(body)))
        handler.end_headers()
        handler.wfile.write(body)
    except (BrokenPipeError, ConnectionResetError):
        pass


def run(suite):
    alice, model = suite.alice, suite.model
    bid = suite.bob.call("GET", API + "/me")["id"]
    team_skill_engines.run(suite, bid)
    assert alice.call("GET", API + "/capabilities")["engines"] == ["codex", "chat"]
    profile = {"name": key(), "persona": key(), "scope": "space"}
    agent = alice.call("POST", AGENTS, profile)
    aid = agent["id"]
    assert agent["engine"] == "codex"
    room = project_room(suite, bid, [aid])
    other = project_room(suite, bid, [aid])
    group = alice.call("GET", room)
    path = API + "/projects/" + group["project_id"] + "/agents"
    fact = alice.call(
        "POST",
        MEMORIES,
        {"scope": "group", "target_id": group["id"], "agent_id": aid, "text": key()},
    )
    private = post(alice, other, key())

    def send(target=room, prefix="", status="completed"):
        trigger = post(alice, target, prefix + key(), topic=key(), mentions=[aid])
        return inspect_discussion(alice, target, trigger["id"], status)

    first = send()
    assert first["turns"][0]["engine"] == "codex"
    assert fact["text"] in model.calls[-1]["input"]
    agent = alice.call("PATCH", AGENTS + "/" + aid, {"version": 1, "engine": "chat"})
    assert agent["id"] == aid and agent["version"] == 2
    item = next(g for g in alice.call("GET", path)["agents"] if g["agent_id"] == aid)
    assert item["engine"] == "chat" and set(item["actions"]) == {
        "mention",
        "active",
        "host",
    }
    alice.call(
        "POST",
        path,
        {"agent_id": aid, "version": 0, "actions": ["write"], "skills": []},
        403,
    )
    plan, _, _ = resource(
        suite, group["id"], [post(alice, room, key())["id"]], agent=aid
    )
    alice.call("POST", PROPOSALS, plan, 403)
    turn = send()["turns"][0]
    assert turn["engine"] == "chat" and turn["version"] == 2 and turn["used"] == 99
    request = model.calls[-1]
    assert profile["persona"] in request["messages"][0]["content"]
    body = request["messages"][1]["content"]
    assert private["text"] not in body and fact["text"] in body
    assert json.loads(body)["speaker"]["id"] == aid
    send(other)
    assert fact["text"] not in model.calls[-1]["messages"][1]["content"]
    for prefix, reason in [
        ("missing-", "METERING_UNAVAILABLE"),
        ("unsafe-", "UNSAFE_OUTPUT"),
        ("duplicate-", "INCOMPLETE"),
        ("truncated-", "INCOMPLETE"),
    ]:
        rejected = send(prefix=prefix, status="failed")
        assert rejected["reason"] == reason and not rejected["preview"]
    model.entered.clear()
    model.release.clear()
    try:
        msg = post(alice, room, "hold-" + key(), topic=key(), mentions=[aid])
        assert model.entered.wait(5)
        restored = asset_action(alice, AGENTS, agent, "rollback", target_version=1)
        assert (
            restored["id"] == aid
            and restored["version"] == 3
            and restored["engine"] == "codex"
        )
        stopped = inspect_discussion(alice, room, msg["id"], "cancelled")
        assert not stopped["preview"] and stopped["reason"] == "CONFIGURATION_CHANGED"
    finally:
        model.release.set()
    assert send()["turns"][0]["engine"] == "codex"
    assert fact["text"] in model.calls[-1]["input"]
    alice.call("PATCH", AGENTS + "/" + aid, {"version": 3, "engine": "chat"})
    calls = len(model.calls)
    for invalid in (
        suite.url + "/v1/chat/completions",
        suite.env["FUNFLEET_TEAM_MODEL_URL"],
        None,
    ):
        if invalid:
            suite.env["FUNFLEET_TEAM_CHAT_URL"] = invalid
        else:
            suite.env.pop("FUNFLEET_TEAM_CHAT_URL")
        suite.restart()
        alice = suite.login("alice")
        assert alice.call("GET", API + "/capabilities")["engines"] == ["codex"]
        alice.call("POST", AGENTS, dict(profile, engine="chat"), 403)
        alice.call(
            "POST",
            room + "/messages",
            {"text": key(), "client_msg_id": key(), "mentions": [aid]},
            403,
        )
        assert (
            alice.call("GET", AGENTS + "/" + aid)["engine"] == "chat"
            and len(model.calls) == calls
        )
    alice.call("PATCH", AGENTS + "/" + aid, {"version": 4, "engine": "codex"})
    assert send()["turns"][0]["engine"] == "codex"
    print(
        "4A03–07 engine switch, stable identity, project memory, tools denied, metering, rollback, stale turn and wrong gateway verified",
        flush=True,
    )
