"""Exercise account suspension without changing the other suites' identities."""

from __future__ import annotations

from types import SimpleNamespace

import team_channels as channels
import team_tasks as tasks
from team_channels import CHANNELS, ROOMS, delivery, send
from team_im import AGENTS, inspect_discussion, key

API = "/api/v2"
SUBJECT = "account-suspension"
CHAT = channels.PRIVATE_CHAT + 1


def telegram(suite, number, text, **options):
    data = channels.telegram(number, text, **options)
    item = data["message"]
    item["from"]["id"] = item["chat"]["id"] = CHAT
    return channels.webhook(suite, data)["state"]


def suspend_during_discussion(suite, member, status, room, agent):
    """Cancel the initiator's and contributor's turns, leaving a third topic intact."""
    model = suite.model
    alice = suite.alice
    path = f"{ROOMS}/{room}"

    def hold(client, mentions):
        model.entered.clear()
        trigger = send(client, room, "hold-" + key(), topic=key(), mentions=mentions)
        assert model.entered.wait(5)
        return inspect_discussion(alice, path, trigger["id"], "running")

    model.release.clear()
    try:
        own = hold(member, ["codex"])
        shared = hold(alice, ["codex", agent])
        assert shared["can_interject"]
        send(
            member,
            room,
            "Explicit contribution",
            topic=shared["topic"],
            discussion_id=shared["id"],
            discussion_generation=shared["generation"],
        )
        other = hold(alice, ["codex"])
        alice.call("POST", status, {"enabled": False})
        alice.call("POST", status, {"enabled": True})
        for old in (own, shared):
            current = inspect_discussion(
                alice, path, old["trigger_id"], "stopping", "cancelled"
            )
            assert current["generation"] > old["generation"]
            assert current["preview"] is None
            assert current["reason"] == "AUTHORIZATION_CHANGED"
    finally:
        model.release.set()
    for old in (own, shared):
        cancelled = inspect_discussion(alice, path, old["trigger_id"], "cancelled")
        assert cancelled["calls"] == 1
        assert cancelled["turns"][0]["status"] == "interrupted"
    inspect_discussion(alice, path, other["trigger_id"], "completed")


def run(suite):
    alice, bob = suite.alice, suite.bob
    member = suite.login(SUBJECT, suite.invite())
    user = member.call("GET", API + "/me")["id"]
    status = f"{API}/members/{user}/status"
    project = member.call("POST", API + "/projects", {"name": "Account suspension"})[
        "id"
    ]
    who = alice.call("GET", API + "/me")["id"]
    member.call(
        "POST", f"{API}/projects/{project}/members", {"user": who, "role": "developer"}
    )
    grant = member.call(
        "POST", API + "/invitations", {"project": project, "role": "developer"}
    )
    agent = alice.call("POST", AGENTS, {"name": "Reviewer", "scope": "space"})["id"]
    group = member.call(
        "POST",
        ROOMS,
        {
            "kind": "group",
            "name": "Suspend and resume",
            "allow_model": True,
            "external": "full",
            "project_id": project,
            "members": [
                {"kind": "user", "id": who},
                {"kind": "agent", "id": "codex"},
                {"kind": "agent", "id": agent},
            ],
        },
    )
    room = group["id"]
    path = f"{ROOMS}/{room}"
    invitation = member.call("POST", path + "/invites", {"version": group["version"]})
    token = {"token": invitation["token"]}
    assert bob.call("POST", ROOMS + "/invites/preview", token)["id"] == room
    other = alice.call("POST", ROOMS, {"kind": "group", "name": "Before suspension"})
    outgoing = f"{ROOMS}/{other['id']}/invites"
    pending_id = alice.call(
        "POST", outgoing, {"version": other["version"], "user": user}
    )["invitation_id"]
    assert member.call("GET", ROOMS)["invitations"][0]["invitation_id"] == pending_id
    pending_file = member.call(
        "POST",
        path + "/attachments",
        {"name": "new.txt", "mime": "text/plain", "data": "YQ=="},
    )
    # The fixture calls its task owner "alice". Use the new member as owner
    # without overwriting the installation owner's browser in the shared suite.
    team = SimpleNamespace(alice=member, bob=alice, anon=suite.anon, url=suite.url)
    source = send(member, room, "Keep this message and all completed work")
    request, secret, worker = tasks.resource(team, room, [source["id"]])
    done = tasks.complete(team, request, secret, worker)
    summary = member.call(
        "POST", done + "/preview", {"room": room, "summary": "Pending"}
    )
    running, decision, report = tasks.launch(team, request, secret, worker)
    member.call("POST", running + "/approve", decision)
    queued = tasks.confirm(member, member.call("POST", tasks.PROPOSALS, request))
    proposal = member.call("POST", tasks.PROPOSALS, request)

    fake = suite.channels
    assert telegram(suite, 8001, "/start") == "open"
    device = channels.pair(suite, member, "tg", fake.grant(CHAT))
    channels.subscribe(member, device, room, "full")
    receipt = delivery(
        suite, device, send(alice, room, "Previously delivered"), "sent"
    )[1]
    assert receipt and telegram(suite, 8002, "Pending draft") == "choose"
    assert device.call("GET", CHANNELS + "/pending")["pending"]
    challenge = suite.anon.call(
        "POST", CHANNELS + "/pair/start", {"app": "tg", "code": fake.grant(CHAT + 1)}
    )
    pending = member.call(
        "POST", CHANNELS + "/pair/preview", {"code": challenge["code"]}
    )
    member.call("POST", CHANNELS + "/pair/approve", {"id": pending["id"]})
    alice.call("POST", CHANNELS + "/admin", {"app": "tg", "paused": True})
    try:
        message = send(alice, room, "Never replay this")
        delivery(suite, device, message, "pending")
        suspend_during_discussion(suite, member, status, room, agent)
        delivery(suite, device, message, "cancelled")
    finally:
        alice.call("POST", CHANNELS + "/admin", {"app": "tg", "paused": False})

    member.call("GET", API + "/me", status=401)
    device.call("GET", API + "/me", status=401)
    suite.anon.call(
        "POST",
        CHANNELS + "/pair/finish",
        {"proof": challenge["proof"], "confirm": True},
        410,
    )
    bob.call("POST", ROOMS + "/invites/accept", token, 404)
    bob.call("POST", API + "/invitations/accept", {"invite": grant["invite"]}, 403)
    fresh = suite.login(SUBJECT)
    assert not fresh.call("GET", ROOMS)["invitations"]
    assert not alice.call("GET", outgoing)["invitations"]
    fresh.call(
        "POST",
        ROOMS + "/invites/respond",
        {"invitation_id": pending_id, "accept": True},
        404,
    )
    assert fresh.call("GET", path)["owner_id"] == user
    assert fresh.call("GET", done)["state"] == "completed"
    assert fresh.call("GET", tasks.TASKS + "/" + queued)["state"] == "cancelled"
    assert fresh.call("GET", running)["state"] == "stopping"
    assert report("begin", approval=decision["id"], digest=decision["digest"]) == {
        "stop": True
    }
    report("cancelled")
    assert fresh.call("GET", running)["state"] == "cancelled"
    fresh.call(
        "POST",
        done + "/publish",
        {"id": summary["id"], "version": summary["version"]},
        404,
    )
    fresh.call(
        "POST",
        tasks.PROPOSALS + "/" + proposal["id"] + "/confirm",
        {"version": proposal["version"], "key": key()},
        410,
    )
    fresh.call(
        "POST",
        path + "/messages",
        {
            "client_msg_id": key(),
            "text": "Stale upload",
            "attachments": [pending_file["id"]],
        },
        404,
    )
    # Pairing cannot transfer ownership or silently resume old subscriptions.
    channels.check_telegram_revocation(suite, 5300, CHAT)
    occupied = suite.anon.call(
        "POST", CHANNELS + "/pair/start", {"app": "tg", "code": fake.grant(CHAT)}
    )
    bob.call("POST", CHANNELS + "/pair/preview", {"code": occupied["code"]}, 409)
    renewed = channels.pair(suite, fresh, "tg", fake.grant(CHAT))
    assert renewed.connection == device.connection
    assert not renewed.call("GET", CHANNELS)["connections"][0]["subscriptions"]
    assert not renewed.call("GET", CHANNELS + "/pending")["pending"]
    assert telegram(suite, 8003, "/start") == "open"
    channels.subscribe(fresh, renewed, room, "full")
    assert telegram(suite, 8004, "Old reference", reply=int(receipt)) == "choose"
    delivery(suite, renewed, send(alice, room, "Fresh notification"), "sent")
    assert all(message["text"] not in entry["text"] for entry in fake.telegram)
    print(
        "2A04 account suspension revoked pending invitations, uploads, tasks, discussions "
        "and channel grants without reassigning identities or replaying deliveries",
        flush=True,
    )
