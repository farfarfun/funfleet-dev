"""Check the Hub's task protocol independently of the offline Codex worker."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor

from team_im import AGENTS, ROOMS, SKILLS, asset_action, export_request, key, post

API = "/api/v2"
TASKS = API + "/tasks"
RUNNER = API + "/runner/team"
PROPOSALS = API + "/proposals"


def resource(s, room, messages, agent="codex", root="/srv/isolated", worker=None):
    alice = s.alice
    info = alice.call("GET", f"{ROOMS}/{room}")
    project = info["project_id"]
    target = alice.call(
        "POST",
        ROOMS,
        {
            "name": "研发内部",
            "kind": "group",
            "project_id": project,
            "members": [{"kind": "user", "id": s.bob.call("GET", API + "/me")["id"]}],
        },
    )
    machine = worker or key()
    registered = alice.call(
        "POST",
        f"{API}/projects/{project}/resources",
        {"machine": machine, "root": root, "actions": ["read", "write"]},
    )
    request = {
        "project": project,
        "room": room,
        "recipient": target["id"],
        "messages": messages,
        "resource": registered["id"],
        "agent": agent,
        "instruction": "Review the approved scope",
        "action": "read",
        "path": "src/main.rs",
        "budget": 180,
    }
    return request, registered["token"], {"machine": machine, "root": root}


def confirm(alice, plan):
    version = {"version": plan["version"], "key": key()}
    url = PROPOSALS + "/" + plan["id"] + "/confirm"
    return alice.call("POST", url, version)["task_id"]


def launch(s, request, token, worker, verify=False, *, denied_provider=None):
    alice, bob = s.alice, s.bob
    offered = alice.call("POST", PROPOSALS, request)
    assert [m["id"] for m in offered["sources"]] == request["messages"]
    assert not {"rules", "persona"}.intersection(offered["agent"])
    with ThreadPoolExecutor(2) as pool:
        tasks = list(pool.map(lambda _: confirm(alice, offered), range(2)))
    assert tasks[0] == tasks[1]
    path = TASKS + "/" + tasks[0]
    task = alice.call("GET", path)
    assert task["state"] == "queued" and task["user"] == offered["user"]
    assert task["resource"]["id"] == request["resource"]
    headers = {"Authorization": "Bearer " + token}

    def claim(data=worker, status=200):
        return s.anon.call("POST", RUNNER + "/claim", data, status, headers)

    if verify:
        claim(dict(worker, root="/unauthorized"), 401)
        s.anon.call(
            "POST",
            RUNNER + "/claim",
            worker,
            401,
            {"Authorization": "Bearer " + s.worker},
        )
        bob.call("POST", path + "/cancel", {"generation": task["generation"]}, 403)
    assignment = claim()
    assert assignment and assignment["id"] == task["id"]
    assert not {"context", "sources", "instruction"}.intersection(assignment)
    assert claim() is None

    def report(state, status=200, **data):
        body = {
            "generation": assignment["generation"],
            "lease": assignment["lease"],
            "state": state,
            **data,
        }
        return s.anon.call(
            "POST", RUNNER + "/" + task["id"] + "/report", body, status, headers
        )

    report("heartbeat", 401, lease=key())
    report("completed", 409, result="unapproved")
    operation = {
        "head": "1" * 40,
        "file_digest": "2" * 64,
        "dirty": False,
        "provider": s.url,
    }
    if denied_provider:
        report("prepare", 403, **dict(operation, provider=denied_provider))
        assert report("heartbeat")["approval"] is None
    report("prepare", **operation)
    report("prepare", 409, **operation)
    waiting = alice.call("GET", path)
    assert waiting["state"] == "waiting"
    approval = waiting["approval"]
    assert approval["operation"]["file_digest"] == operation["file_digest"]
    decision = {
        "id": approval["id"],
        "generation": task["generation"],
        "digest": approval["digest"],
        "allow": True,
    }
    if verify:
        alice.call("POST", path + "/approve", dict(decision, digest="changed"), 409)
        bob.call("POST", path + "/approve", decision, 403)
        s.anon.call("POST", path + "/approve", decision, 401, headers)
    return path, decision, report


def complete(s, request, token, worker, verify=False):
    path, decision, report = launch(s, request, token, worker, verify)
    s.alice.call("POST", path + "/approve", decision)
    s.alice.call("POST", path + "/approve", decision, 409)
    authorize = {"approval": decision["id"], "digest": decision["digest"]}
    report("begin", 409, **dict(authorize, digest=key()))
    granted = report("begin", **authorize)
    assert [m["id"] for m in granted["context"]["sources"]] == request["messages"]
    assert granted["context"]["agent"]["id"] == request["agent"]
    assert "persona" in granted["context"]["agent"]
    report("begin", 409, **authorize)
    report("completed", result="internal output /srv/private")
    report("completed", 409, result="must not replace")
    return path


def publish_case(suite, external_room_id, message_ids, agent_id, summary):
    request, token, worker = resource(suite, external_room_id, message_ids, agent_id)
    path = complete(suite, request, token, worker)
    preview = suite.alice.call(
        "POST", path + "/preview", {"room": external_room_id, "summary": summary}
    )
    body = {"id": preview["id"], "version": preview["version"]}
    first = suite.alice.call("POST", path + "/publish", body)
    assert suite.alice.call("POST", path + "/publish", body) == first
    assert first["text"] == summary and first["task_id"] is None
    return first


def check_skill_revocation(suite, request, token, worker):
    alice = suite.alice
    document = key()
    skill = alice.call(
        "POST", SKILLS, {"scope": "space", "name": "limited", "content": document}
    )
    asset_action(alice, SKILLS, skill, "publish")
    agent = alice.call(
        "POST",
        AGENTS,
        {
            "name": "reviewer",
            "scope": "space",
            "skills": [{"id": skill["id"], "version": 1, "policy": "manual"}],
        },
    )
    source = ROOMS + "/" + request["room"]
    alice.call(
        "POST",
        source + "/members",
        {
            "kind": "agent",
            "id": agent["id"],
            "version": alice.call("GET", source)["version"],
        },
    )
    plan = dict(request, agent=agent["id"], skills=[skill["id"]])
    preview = alice.call("POST", PROPOSALS, plan)
    assert preview["agent"]["skills"][0]["loaded"] and document not in json.dumps(
        preview
    )
    path, decision, report = launch(suite, plan, token, worker)
    alice.call("POST", path + "/approve", decision)
    for action in ("disable", "enable"):
        asset_action(alice, SKILLS, skill, action)
    assert report("begin", approval=decision["id"], digest=decision["digest"]) == {
        "stop": True
    }
    report("cancelled")
    assert alice.call("GET", path)["state"] == "cancelled"
    expired = alice.call(
        "POST",
        PROPOSALS + "/" + preview["id"] + "/confirm",
        {"key": key(), "version": preview["version"]},
        410,
    )
    assert expired["error"] == "EXPIRED"
    print(
        "4A04 / 5A02 binding revocation invalidated both the proposal and approval before dispatch",
        flush=True,
    )


def run(suite):
    alice, bob = suite.alice, suite.bob
    project = alice.call("POST", API + "/projects", {"name": "任务隔离"})["id"]
    bob_id = bob.call("GET", API + "/me")["id"]
    members = f"{API}/projects/{project}/members"
    alice.call("POST", members, {"user": bob_id, "role": "developer"})
    customer = alice.call(
        "POST",
        ROOMS,
        {
            "kind": "group",
            "name": "客户群",
            "allow_model": False,
            "project_id": project,
            "members": [
                {"kind": "user", "id": bob_id},
                {"kind": "agent", "id": "codex"},
            ],
        },
    )
    room = ROOMS + "/" + customer["id"]
    private_source = post(bob, room, key())
    alice.call("PATCH", room, {"version": customer["version"], "allow_model": True})
    m1 = post(alice, room, "考虑积分和现金")
    m2 = post(bob, room, "核对退款")
    request, token, worker = resource(suite, customer["id"], [m1["id"], m2["id"]])
    assert (
        alice.call("GET", room + "/messages/" + private_source["id"]) == private_source
    )
    for messages in ([private_source["id"]], [m1["id"], private_source["id"]]):
        alice.call("POST", PROPOSALS, dict(request, messages=messages), 403)
    guest = suite.login("guest")
    guest.call("POST", PROPOSALS, request, 403)
    alice.call("POST", PROPOSALS, dict(request, path="../secrets"), 400)
    alice.call("POST", PROPOSALS, dict(request, action="shell"), 400)
    plan = alice.call("POST", PROPOSALS, request)
    post(alice, room, "同意")
    assert not alice.call("GET", TASKS)["tasks"]
    bob.call("DELETE", room + "/messages/" + m2["id"] + "?version=1")
    alice.call(
        "POST",
        PROPOSALS + "/" + plan["id"] + "/confirm",
        {"key": key(), "version": 1},
        409,
    )
    assert not alice.call("GET", TASKS)["tasks"]
    request["messages"] = [m1["id"]]
    path = complete(suite, request, token, worker, True)
    task = alice.call("GET", path)
    assert (
        task["state"] == "completed"
        and task["result"] == "internal output /srv/private"
    )
    assert bob.call("GET", path)["result"] == task["result"]
    internal = ROOMS + "/" + request["recipient"]
    private = bob.call("GET", internal + "/messages")["messages"]
    assert len(private) == 1 and private[0]["task_state"] == "completed"
    card = internal + "/messages/" + private[0]["id"]
    alice.call("PATCH", card, {"version": private[0]["version"], "text": "forged"}, 403)
    alice.call("DELETE", card + f"?version={private[0]['version']}", status=403)
    assert "private" not in json.dumps(private)
    snapshot = alice.call("GET", internal)
    alice.call("POST", internal + "/export", export_request(snapshot, private[0]), 403)
    invitation = alice.call(
        "POST", internal + "/invites", {"version": snapshot["version"]}
    )
    guest.call("POST", ROOMS + "/invites/accept", {"token": invitation["token"]})
    guest.call("GET", path, status=404)
    assert not guest.call("GET", TASKS)["tasks"]
    draft = alice.call(
        "POST", path + "/preview", {"room": customer["id"], "summary": "可发布摘要"}
    )
    audience = alice.call("GET", room)
    alice.call("PATCH", room, {"name": "客户群变更", "version": audience["version"]})
    alice.call(
        "POST", path + "/publish", {"id": draft["id"], "version": draft["version"]}, 409
    )
    check_skill_revocation(suite, request, token, worker)
    assert "private" not in json.dumps(bob.call("GET", room + "/messages"))
    draft = alice.call(
        "POST", path + "/preview", {"room": customer["id"], "summary": "先前版本的摘要"}
    )
    alice.call(
        "PATCH", room + "/messages/" + m1["id"], {"version": 1, "text": "更改需求"}
    )
    stale = alice.call("GET", path)
    assert (
        stale["redacted"]
        and not {"result", "resource", "sources", "path"} & stale.keys()
    )
    bob.call("GET", path, status=404)
    alice.call(
        "POST", path + "/preview", {"room": customer["id"], "summary": "不可发布"}, 409
    )
    alice.call(
        "POST", path + "/publish", {"id": draft["id"], "version": draft["version"]}, 409
    )
    # An expired approval, an explicit cancellation and a lost lease are independent terminals.
    path, decision, report = launch(suite, request, token, worker)
    with suite.db() as db:
        db.execute("UPDATE task_approvals SET expires=0 WHERE id=?", [decision["id"]])
    alice.call("POST", path + "/approve", decision, 409)
    assert report("heartbeat")["stop"]
    report("cancelled")
    assert alice.call("GET", path)["state"] == "cancelled"
    path, decision, report = launch(suite, request, token, worker)
    alice.call("POST", path + "/cancel", {"generation": decision["generation"]})
    assert report("completed", result="late")["stop"]
    report("cancelled")
    assert alice.call("GET", path)["result"] is None
    path, decision, report = launch(suite, request, token, worker)
    alice.call("POST", path + "/cancel", {"generation": decision["generation"]})
    assert report("unknown")["stop"]
    assert alice.call("GET", path)["state"] == "unknown"
    alice.call(
        "POST",
        path + "/resolve",
        {"generation": decision["generation"], "outcome": "cancelled"},
    )
    path, decision, report = launch(suite, request, token, worker)
    with suite.db() as db:
        db.execute("UPDATE team_tasks SET seen=0 WHERE id=?", [path.split("/")[-1]])
    # A stale lease cannot authorize a call even before background reconciliation.
    alice.call("POST", path + "/approve", decision, 409)
    assert not alice.call("GET", path).get("approval")
    # Reconciliation may run before the Runner's next heartbeat.
    import time

    stop = time.monotonic() + 5
    while alice.call("GET", path)["state"] != "unknown":
        assert time.monotonic() < stop
        time.sleep(0.1)
    report("completed", 409, result="late")
    outcome = {"generation": decision["generation"], "outcome": "failed"}
    assert not bob.call("GET", path)["can_resolve"]
    bob.call("POST", path + "/resolve", outcome, 403)
    # A new project owner can release the resource after manual inspection,
    # even when they cannot read either conversation.
    owner = suite.login("same-1")
    owner_id = owner.call("GET", API + "/me")["id"]
    project_api = f"{API}/projects/{project}"
    rev = alice.call("POST", members, {"user": owner_id, "role": "developer"})
    owner.call("GET", path, status=404)
    rev = alice.call(
        "POST", project_api + "/transfer", {"user": owner_id, "version": rev["version"]}
    )
    limited = owner.call("GET", path)
    assert limited["reconcile_only"] and limited["can_resolve"]
    assert limited["resource_id"] == request["resource"]
    assert (
        not {
            "result",
            "sources",
            "instruction",
            "path",
            "room",
            "recipient",
            "agent",
            "user",
        }
        & limited.keys()
    )
    assert owner.call("GET", TASKS)["tasks"] == [limited]
    owner.call("POST", path + "/resolve", outcome)
    owner.call("GET", path, status=404)
    owner.call(
        "POST",
        project_api + "/transfer",
        {"user": alice.call("GET", API + "/me")["id"], "version": rev["version"]},
    )
    assert alice.call("GET", path)["state"] == "failed"
    # Widening the delivery policy also advances the upload floor. Original task
    # details stay visible to authorized humans, including the old source.
    previous = alice.call("GET", path)["sources"]
    version = alice.call("GET", room)["version"]
    alice.call("PATCH", room, {"version": version, "external": "notice"})
    assert alice.call("GET", path)["sources"] == previous
    alice.call("POST", PROPOSALS, request, 403)
    request["messages"] = [post(bob, room, key())["id"]]
    path, decision, report = launch(suite, request, token, worker)
    alice.call(
        "POST", f"{API}/projects/{project}/resources/{request['resource']}/revoke", {}
    )
    assert report("heartbeat")["stop"]
    report("cancelled")
    assert alice.call("GET", path)["state"] == "cancelled"
    assert not guest.call("GET", internal + "/messages")["messages"]
    version = alice.call("GET", internal)["version"]
    assert alice.call("DELETE", f"{internal}?version={version}")["closed"]
    bob.call("GET", internal + "/messages", status=404)
    with suite.db() as db:
        assert (
            db.execute(
                "SELECT state FROM team_tasks WHERE id=? AND recipient=?",
                [path.split("/")[-1], request["recipient"]],
            ).fetchone()[0]
            == "cancelled"
        )
    print(
        "5A01–05 confirmation, model upload floor, live lease, task scope, approvals, unknown outcome, late report, card, audience and closed-room task retention checks passed",
        flush=True,
    )
