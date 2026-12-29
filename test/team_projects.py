"""Project grants, independent guest access and controlled archival on the Actions Hub."""

from __future__ import annotations

from types import SimpleNamespace

import team_channels as channels
import team_tasks as tasks
from team_im import AGENTS, ROOMS, key, post

API = "/api/v2"
PROJECTS = API + "/projects"
INVITES = API + "/invitations"


def identity(client):
    return client.call("GET", API + "/me")["id"]


def member(actor, path, target, role, status=200, **options):
    return actor.call(
        "POST",
        path + "/members",
        {"user": identity(target), "role": role, **options},
        status,
    )


def revision(actor, path):
    return {"version": actor.call("GET", path)["version"]}


def issue(actor, project, role="developer", status=200):
    data = actor.call("POST", INVITES, {"project": project, "role": role}, status)
    return {"invite": data.get("invite")}


def close(actor, room):
    version = revision(actor, room)["version"]
    assert actor.call("DELETE", f"{room}?version={version}")["closed"]


def check_members(suite, owner, admin, peer, project):
    path = PROJECTS + "/" + project
    guest = suite.login("project-guest", suite.invite("guest"))
    space = suite.alice.call("POST", API + "/spaces", {"name": "Other team"})["id"]
    invite = suite.alice.call(
        "POST", INVITES, {"role": "member"}, headers={"X-FunFleet-Space": space}
    )
    outsider = suite.login("project-outsider", invite["invite"])
    member(owner, path, outsider, "developer", 404)
    member(owner, path, guest, "developer", 403)
    member(owner, path, admin, "admin")
    member(owner, path, suite.alice, "admin")
    member(admin, path, owner, "remove", 403)
    member(admin, path, suite.alice, "developer", 403)
    member(admin, path, admin, "admin", 403)
    member(admin, path, peer, "admin", 403)
    issue(admin, project, "admin", 403)
    owner.call("POST", path + "/leave", revision(owner, path), 403)
    admin.call("POST", path + "/archive", revision(admin, path), 403)
    admin.call(
        "POST",
        path + "/transfer",
        {"user": identity(admin), **revision(admin, path)},
        403,
    )

    # Neither a failed upgrade nor a cross-space denial consumes the invite.
    invitation = issue(admin, project)
    guest.call("POST", INVITES + "/accept", invitation, 403)
    outsider.call("POST", INVITES + "/accept", invitation, 403)
    assert outsider.call("GET", API + "/me")["space"] == space
    assert guest.call("GET", API + "/me")["role"] == "guest"
    old = revision(owner, path)
    peer.call("POST", INVITES + "/accept", invitation)
    peer.call("POST", INVITES + "/accept", invitation, 403)
    member(owner, path, peer, "viewer", 409, **old)
    assert peer.call("GET", path)["role"] == "developer"

    # Removing or demoting another room's owner must never dissolve that room.
    managed = admin.call(
        "POST", ROOMS, {"kind": "group", "name": "Private", "project_id": project}
    )
    room = ROOMS + "/" + managed["id"]
    owner.call("GET", room, status=404)
    assert owner.call("GET", path)["archive_blockers"] == ["rooms"]
    for role in ("remove", "developer", "viewer"):
        member(owner, path, admin, role, 409)
    admin.call("POST", path + "/leave", revision(admin, path), 409)
    close(admin, room)
    stale = issue(admin, project)
    member(owner, path, admin, "developer")
    member(owner, path, admin, "admin")
    suite.bob.call("POST", INVITES + "/accept", stale, 403)

    # An invitation to one room is independent from a later project grant.
    public = owner.call(
        "POST", ROOMS, {"kind": "group", "name": "Guest room", "project_id": project}
    )
    room = ROOMS + "/" + public["id"]
    ticket = owner.call("POST", room + "/invites", revision(owner, room))
    joined = guest.call("POST", ROOMS + "/invites/accept", {"token": ticket["token"]})
    guest.call("POST", INVITES + "/accept", issue(suite.alice, project))
    assert guest.call("GET", path)["role"] == "developer"
    assert not guest.call("GET", room)["internal"]
    guest.call("POST", path + "/leave", revision(guest, path))
    guest.call("GET", path, status=404)
    assert guest.call("GET", room)["generation"] == joined["generation"]
    owner.call("POST", path + "/archive", revision(owner, path), 409)
    post(guest, room, "Independent membership remains active")
    # An offer made to a project member must not revive on a later rejoin.
    key = owner.call(
        "POST", room + "/invites", {"user": identity(admin), **revision(owner, room)}
    )["invitation_id"]
    assert admin.call("GET", ROOMS)["invitations"][0]["invitation_id"] == key
    admin.call("POST", path + "/leave", revision(admin, path))
    assert not owner.call("GET", room + "/invites")["invitations"]
    member(owner, path, admin, "admin")
    assert not admin.call("GET", ROOMS)["invitations"]
    admin.call(
        "POST", ROOMS + "/invites/respond", {"invitation_id": key, "accept": True}, 404
    )
    close(owner, room)
    token = issue(suite.alice, project, "viewer")
    newcomer = suite.login("project-newcomer", token["invite"])
    assert newcomer.call("GET", path)["role"] == "viewer"
    assert newcomer.call("GET", API + "/me")["role"] == "member"


def check_delegation(suite, owner, peer, project, other):
    path = PROJECTS + "/" + project
    group = owner.call(
        "POST",
        ROOMS,
        {
            "kind": "group",
            "name": "Review",
            "project_id": project,
            "external": "full",
            "allow_model": True,
            "members": [
                {"kind": "user", "id": identity(peer)},
                {"kind": "agent", "id": "codex"},
            ],
        },
    )
    room = ROOMS + "/" + group["id"]
    file = peer.call(
        "POST",
        room + "/attachments",
        {"name": "project.txt", "mime": "text/plain", "data": "YQ=="},
    )
    source = post(peer, room, "Internal source", attachments=[file["id"]])
    lead = SimpleNamespace(alice=owner, bob=peer, anon=suite.anon, url=suite.url)
    author = SimpleNamespace(alice=peer, bob=owner, anon=suite.anon, url=suite.url)
    plan, token, worker = tasks.resource(lead, group["id"], [source["id"]])
    done = tasks.complete(author, plan, token, worker)
    preview = peer.call(
        "POST", done + "/preview", {"room": group["id"], "summary": "Checked"}
    )
    running, approval, report = tasks.launch(author, plan, token, worker)
    peer.call("POST", running + "/approve", approval)
    proposal = peer.call("POST", tasks.PROPOSALS, plan)
    member(owner, path, peer, "viewer")
    assert not peer.call("GET", path)["resources"]
    peer.call("GET", running, status=404)
    member(owner, path, peer, "developer")
    assert report("begin", approval=approval["id"], digest=approval["digest"]) == {
        "stop": True
    }
    assert report("completed", result="untrusted late result") == {"stop": True}
    report("cancelled")
    assert peer.call("GET", running)["result"] is None
    peer.call(
        "POST",
        done + "/publish",
        {"id": preview["id"], "version": preview["version"]},
        410,
    )
    peer.call(
        "POST",
        f"{tasks.PROPOSALS}/{proposal['id']}/confirm",
        {"version": proposal["version"], "key": key()},
        410,
    )

    # Leaving removes delegated subscriptions and project-dependent rooms only.
    chat = channels.PRIVATE_CHAT + 50
    start = channels.telegram(9050, "/start")
    start["message"]["chat"]["id"] = start["message"]["from"]["id"] = chat
    assert channels.webhook(suite, start)["state"] == "open"
    device = channels.pair(suite, peer, "tg", suite.channels.grant(chat))
    channels.subscribe(peer, device, group["id"], "notice")
    queued = tasks.confirm(peer, peer.call("POST", tasks.PROPOSALS, plan))
    before = revision(peer, path)
    peer.call("POST", path + "/leave", {"version": before["version"] - 1}, 409)
    assert peer.call("GET", tasks.TASKS + "/" + queued)["state"] == "queued"
    assert peer.call("POST", path + "/leave", before)["left"]
    assert owner.call("GET", tasks.TASKS + "/" + queued)["state"] == "cancelled"
    peer.call("GET", path, status=404)
    assert peer.call("GET", other)["role"] == "viewer"
    assert not device.call("GET", channels.CHANNELS)["connections"][0]["subscriptions"]
    device.call("GET", room, status=404)
    member(owner, path, peer, "developer")
    peer.call("GET", room, status=404)
    owner.call(
        "POST",
        room + "/members",
        {"kind": "user", "id": identity(peer), **revision(owner, room)},
    )
    assert peer.call("GET", room)["generation"] > group["generation"]
    for suffix in ("/messages/" + source["id"], "/attachments/" + file["id"]):
        peer.call("GET", room + suffix, status=404)
    peer.call("GET", done, status=404)
    assert not device.call("GET", channels.CHANNELS)["connections"][0]["subscriptions"]

    # Revoking a machine must not free its name while a previous lease is uncertain.
    pending, decision, report = tasks.launch(lead, plan, token, worker)
    owner.call("POST", path + "/resources/" + plan["resource"] + "/revoke", {})
    replacement = dict(worker, actions=["read"])
    owner.call("POST", other + "/resources", replacement, 409)
    assert report("unknown")["stop"]
    owner.call("POST", other + "/resources", replacement, 409)
    assert owner.call("GET", path)["archive_blockers"] == ["rooms", "tasks"]
    close(owner, room)
    close(owner, ROOMS + "/" + plan["recipient"])
    assert owner.call("GET", path)["archive_blockers"] == ["tasks"]
    owner.call("POST", path + "/archive", revision(owner, path), 409)
    owner.call(
        "POST",
        pending + "/resolve",
        {"generation": decision["generation"], "outcome": "cancelled"},
    )
    owner.call("POST", other + "/resources", replacement)


def run(suite):
    owner = suite.login("project-owner", suite.invite())
    admin = suite.login("project-admin", suite.invite())
    peer = suite.login("project-peer", suite.invite())
    project = owner.call("POST", PROJECTS, {"name": "Archive"})["id"]
    path = PROJECTS + "/" + project
    other = PROJECTS + "/" + owner.call("POST", PROJECTS, {"name": "Separate"})["id"]
    member(owner, other, peer, "viewer")
    check_members(suite, owner, admin, peer, project)
    check_delegation(suite, owner, peer, project, other)

    old = revision(owner, path)
    invite = issue(owner, project)
    agent = owner.call(
        "POST",
        AGENTS,
        {"scope": "project", "name": "Private role", "project_id": project},
    )
    worker = {"machine": key(), "root": "/srv/archive"}
    resource = owner.call("POST", path + "/resources", dict(worker, actions=["read"]))
    assert owner.call("GET", path)["can_archive"]
    current = revision(owner, path)
    stale = suite.login("project-owner", problem="old")
    stale.call("POST", path + "/archive", current, 403)
    owner.call("POST", path + "/archive", old, 409)
    assert owner.call("POST", path + "/archive", current)["archived"]
    for client in (owner, admin, peer, suite.alice):
        client.call("GET", path, status=404)
        client.call("GET", AGENTS + "/" + agent["id"], status=404)
    suite.bob.call("POST", INVITES + "/accept", invite, 403)
    suite.anon.call(
        "POST",
        tasks.RUNNER + "/claim",
        worker,
        401,
        {"Authorization": "Bearer " + resource["token"]},
    )
    assert [p["name"] for p in peer.call("GET", PROJECTS)["projects"]] == ["Separate"]
    owner.call(
        "POST", other + "/transfer", {"user": identity(peer), **revision(owner, other)}
    )
    owner.call("POST", other + "/leave", revision(owner, other))
    assert peer.call("GET", other)["role"] == "owner"
    assert any(
        event["action"] == "project.archive" and event["target"] == project
        for event in suite.alice.call("GET", API + "/audit")["events"]
    )
    print(
        "2A05–08 independent guest access, role changes, project exit and archive, "
        "approval invalidation and machine quarantine verified",
        flush=True,
    )
