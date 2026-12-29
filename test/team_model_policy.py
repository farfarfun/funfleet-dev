"""Check model grants at discussion, Runner approval and dispatch boundaries."""

from team_im import AGENTS, ROOMS, inspect_discussion, key, post, project_room
from team_tasks import API, PROPOSALS, complete, launch, resource


def reject(client, room, agent="codex"):
    client.call(
        "POST",
        room + "/messages",
        {"client_msg_id": key(), "text": key(), "topic": key(), "mentions": [agent]},
        403,
    )


def discuss(client, room):
    trigger = post(client, room, key(), mentions=["codex"])
    inspect_discussion(client, room, trigger["id"], "completed")


def run(suite):
    alice, bob, model = suite.alice, suite.bob, suite.model
    bid = bob.call("GET", API + "/me")["id"]
    alt = alice.call(
        "POST", AGENTS, {"name": key(), "scope": "space", "model": "codex-test"}
    )["id"]
    room = project_room(suite, bid, ["codex", alt])
    other = project_room(suite, bid, ["codex"])
    group = alice.call("GET", room)
    project = API + "/projects/" + group["project_id"]
    path = project + "/model-policy"
    assert alice.call("GET", project)["model_policy"]
    current = alice.call("GET", path)
    gateway = suite.env["FUNFLEET_TEAM_MODEL_URL"].removesuffix("/v1/responses")
    assert current == {
        "version": 0,
        "models": ["gpt-5.4", "codex-test"],
        "available_models": ["gpt-5.4", "codex-test"],
        "gateway": gateway,
        "discussion_origin": None,
        "runner_origins": [],
        "allow_guests": True,
        "can_manage": True,
    }
    grant = {
        "version": 0,
        "models": ["gpt-5.4"],
        "discussion_origin": gateway,
        "runner_origins": [suite.url],
        "allow_guests": False,
    }
    disabled = {
        "models": [],
        "discussion_origin": None,
        "runner_origins": [],
        "allow_guests": False,
    }
    guest = suite.login(key(), suite.invite("guest"))
    guest.call("GET", path, status=404)
    guest.call("POST", path, grant, 404)
    suite.login("alice", problem="old").call("POST", path, grant, 403)
    for role in ("admin", "viewer", "developer"):
        alice.call("POST", project + "/members", {"user": bid, "role": role})
        bob.call("POST", path, grant, 403)
        assert bob.call("GET", project)["model_policy"] == (role != "viewer")
        if role == "viewer":
            bob.call("GET", path, status=403)
        else:
            assert not bob.call("GET", path)["can_manage"]
    for invalid in [
        {"models": ["forbidden"]},
        {"models": []},
        {"models": ["gpt-5.4"] * 2},
        {"discussion_origin": suite.url},
        {"discussion_origin": gateway + "/v1/responses"},
        {"discussion_origin": None, "allow_guests": True},
        {"runner_origins": [suite.url] * 2},
        {"runner_origins": [f"http://127.0.0.1:{p}" for p in range(9000, 9017)]},
        *(
            {"runner_origins": [url]}
            for url in (
                suite.url + "/",
                suite.url + "/private",
                suite.url + "#a",
                suite.url + "?secret",
                "http://name@127.0.0.1:83",
                "http://127.0.0.1:0",
                "http://example.invalid",
            )
        ),
    ]:
        alice.call("POST", path, {**grant, **invalid}, 400)
    assert current == alice.call("GET", path)
    info = alice.call("GET", room)

    def invite():
        version = alice.call("GET", room)["version"]
        return alice.call("POST", room + "/invites", {"version": version})["token"]

    stale = invite()
    hidden = post(alice, room, key())
    plan, token, worker = resource(suite, group["id"], [hidden["id"]])
    offer = alice.call("POST", PROPOSALS, plan)
    assert alice.call("POST", path, grant)["version"] == 1
    alice.call("POST", path, grant, 409)
    assert alice.call("GET", room)["version"] == info["version"] + 1
    guest.call("POST", ROOMS + "/invites/accept", {"token": stale}, 404)
    alice.call(
        "POST",
        PROPOSALS + "/" + offer["id"] + "/confirm",
        {"key": key(), "version": 1},
        410,
    )
    alice.call("POST", PROPOSALS, plan, 403)
    reject(alice, room, alt)
    discuss(alice, room)
    assert hidden["text"] not in model.calls[-1]["input"]
    guest.call("POST", ROOMS + "/invites/accept", {"token": invite()})
    assert not guest.call("GET", room)["can_discuss"]
    assert alice.call("GET", room)["can_discuss"]
    reject(guest, room)
    post(guest, room, key())
    alice.call("POST", path, dict(grant, version=1, allow_guests=True))
    rights = guest.call("GET", room)
    assert rights["can_discuss"] and not rights["can_execute"]
    discuss(guest, room)
    guest.call("GET", path, status=404)
    model.entered.clear()
    model.release.clear()
    try:
        trigger = post(alice, room, "hold-" + key(), topic=key(), mentions=["codex"])
        assert model.entered.wait(5)
        alice.call("POST", path, dict(disabled, version=2))
        stopped = inspect_discussion(alice, room, trigger["id"], "cancelled")
        assert not stopped["preview"]
    finally:
        model.release.set()
    rights = alice.call("GET", room)
    assert (
        rights["allow_model"]
        and not rights["can_discuss"]
        and not rights["can_execute"]
    )
    calls = len(model.calls)
    post(alice, room, key())
    reject(alice, room)
    reject(guest, room)
    plan["messages"] = [post(alice, room, key())["id"]]
    alice.call("POST", PROPOSALS, plan, 403)
    assert len(model.calls) == calls
    discuss(alice, other)
    alice.call("POST", path, dict(grant, version=3, discussion_origin=None))
    reject(alice, room)
    plan["messages"] = [post(alice, room, key())["id"]]
    rights = alice.call("GET", room)
    assert not rights["can_discuss"] and rights["can_execute"]
    task, decision, report = launch(suite, plan, token, worker, denied_provider=gateway)
    alice.call("POST", task + "/approve", decision)
    alice.call("POST", path, dict(grant, version=4, runner_origins=[]))
    plan["messages"] = [post(alice, room, key())["id"]]
    alice.call("POST", PROPOSALS, plan, 403)
    admitted = alice.call("POST", path, dict(grant, version=5))
    denied = report("begin", approval=decision["id"], digest=decision["digest"])
    assert denied == {"stop": True}
    assert report("cancelled")["stop"]
    plan["messages"] = [post(alice, room, key())["id"]]
    complete(suite, plan, token, worker)
    endpoint = suite.env["FUNFLEET_TEAM_MODEL_URL"]
    try:
        suite.env["FUNFLEET_TEAM_MODEL_URL"] = suite.url + "/v1/responses"
        suite.restart()
        alice = suite.login("alice")
        assert alice.call("GET", path) == dict(admitted, gateway=suite.url)
        reject(alice, room)
        alice.call("POST", path, dict(grant, version=6), 400)
        del suite.env["FUNFLEET_TEAM_MODEL_URL"]
        suite.restart()
        alice = suite.login("alice")
        assert not alice.call("GET", API + "/capabilities")["discussion"]
        calls = len(model.calls)
        for target in (room, other):
            rights = alice.call("GET", target)
            assert not rights["can_discuss"] and rights["can_execute"]
            post(alice, target, key())
            reject(alice, target)
        assert len(model.calls) == calls
    finally:
        suite.env["FUNFLEET_TEAM_MODEL_URL"] = endpoint
        suite.restart()
        suite.alice, suite.bob = suite.login("alice"), suite.login("bob")
    assert suite.alice.call("GET", path) == admitted
    discuss(suite.alice, room)
    print(
        "4A03–07 5A01–04 project model selection, guests, changed gateway, history, stale approval and Runner origin verified",
        flush=True,
    )
