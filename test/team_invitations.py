"""Real-user consent, audience boundaries and invite changes on the disposable Hub."""

import json
from concurrent.futures import ThreadPoolExecutor

from team_im import ROOMS, post

API = "/api/v2"
RESPOND = ROOMS + "/invites/respond"
CONTACTS = ROOMS + "/contacts"


def me(client):
    return client.call("GET", API + "/me")["id"]


def pending(client, room):
    return [
        entry
        for entry in client.call("GET", ROOMS)["invitations"]
        if entry["id"] == room["id"]
    ]


def decide(client, offer, accept=True, status=200):
    return client.call(
        "POST",
        RESPOND,
        {"invitation_id": offer["invitation_id"], "accept": accept},
        status,
    )


def issue(client, path, user=None, status=200):
    body = {"version": client.call("GET", path)["version"]}
    if user:
        body["user"] = me(user)
    return client.call("POST", path + "/invites", body, status)


def revoke(client, path, offer, status=200):
    version = client.call("GET", path)["version"]
    client.call(
        "DELETE",
        f"{path}/invites/{offer['invitation_id']}?version={version}",
        status=status,
    )


def check_independent(suite, host, first, second, other):
    assert host.call("GET", CONTACTS)["users"] == []
    one, two = me(first), me(second)
    assert (
        first.call("GET", API + "/me")["name"]
        == second.call("GET", API + "/me")["name"]
    )
    assert one != two
    body = {"name": "Independent", "kind": "group"}
    # Ordinary users cannot force membership with the compatibility endpoint.
    host.call("POST", ROOMS, dict(body, members=[{"kind": "user", "id": one}]), 403)
    host.call("POST", ROOMS, dict(body, invitees=[one, one]), 409)
    assert not host.call("GET", ROOMS)["conversations"]
    room = host.call("POST", ROOMS, dict(body, invitees=[one, two, me(other)]))
    path = ROOMS + "/" + room["id"]
    host.call(
        "POST",
        path + "/members",
        {"version": room["version"], "kind": "user", "id": one},
        403,
    )
    assert len(room["members"]) == 1
    before = post(host, path, "Before anyone joined")
    first.call("GET", path, status=404)
    first.call("GET", path + "/invites", status=404)
    a, b, withdrawn = [pending(client, room)[0] for client in (first, second, other)]
    assert a["inviter"]["id"] == me(host) and a["visible_from"] > before["seq"]
    assert "Before anyone" not in json.dumps(a)
    decide(second, a, status=404)
    issue(host, path, first, 409)
    revoke(host, path, withdrawn)
    decide(other, withdrawn, status=404)
    assert not pending(other, room)
    # A concurrent retry creates exactly one membership. The second user's
    # independent offer survives the first acceptance.
    with ThreadPoolExecutor(2) as pool:
        applied = list(pool.map(lambda _: decide(first, a), range(2)))
    assert applied[0]["generation"] == applied[1]["generation"] == 1
    assert len(applied[0]["members"]) == 2
    assert not first.call("GET", path + "/messages")["messages"]
    assert {m["id"] for m in host.call("GET", CONTACTS)["users"]} == {one}
    assert pending(second, room)[0]["invitation_id"] == b["invitation_id"]
    posted = post(first, path, "Visible only to the first two members")
    joined = decide(second, b)
    assert joined["visible_from"] > posted["seq"]
    assert not second.call("GET", path + "/messages")["messages"]
    second.call("GET", path + "/invites", status=403)
    assert {m["id"] for m in host.call("GET", CONTACTS)["users"]} == {one, two}
    declined = issue(host, path, other)
    assert "token" not in declined and decide(other, declined, False)["declined"]
    decide(other, declined, status=404)
    assert host.call("GET", path + "/invites")["invitations"] == []
    # Stale consent never follows an owner or disclosure-policy change.
    stale = issue(host, path, other)
    settings = host.call(
        "PATCH", path, {"version": joined["version"], "external": "notice"}
    )
    decide(other, stale, status=404)
    offer = issue(host, path, other)
    transfer = path + "/transfer"
    host.call("POST", transfer, {"version": 1, "user": one}, 409)
    second.call("POST", transfer, {"version": settings["version"], "user": one}, 403)
    assert any(m["id"] == one and m["eligible_owner"] for m in settings["members"])
    updated = host.call("POST", transfer, {"version": settings["version"], "user": one})
    assert updated["owner_id"] == one
    decide(other, offer, status=404)
    issue(host, path, other, 403)
    host.call("DELETE", f"{path}/members/user/{me(host)}?version={updated['version']}")
    host.call("GET", path, status=404)
    assert not host.call("GET", CONTACTS)["users"]
    assert len(first.call("GET", path)["members"]) == 2
    # Only space administrators can enroll new guests. A room owner without
    # that role can still invite an existing space user.
    code = issue(first, path)
    decide(other, code, status=404)
    outsider = type(host)(suite)
    outsider.finish(outsider.start("unapproved-new-user", code["token"]), False)
    outsider.call("GET", API + "/me", status=401)
    other.call("POST", ROOMS + "/invites/preview", {"token": code["token"]})
    revoke(first, path, code)


def check_project(suite, host, first, second):
    alice = suite.alice
    project = alice.call("POST", API + "/projects", {"name": "Internal project title"})[
        "id"
    ]
    projects = API + "/projects/" + project
    for client, role in ((host, "admin"), (first, "developer")):
        alice.call("POST", projects + "/members", {"user": me(client), "role": role})
    visible = host.call("GET", CONTACTS)["users"]
    assert next(m for m in visible if m["id"] == me(first))["projects"] == [project]
    group = alice.call(
        "POST",
        ROOMS,
        {
            "kind": "group",
            "name": "Customer feedback",
            "project_id": project,
            "invitees": [me(first), me(host), me(second)],
            "allow_model": True,
        },
    )
    path = ROOMS + "/" + group["id"]
    before = post(alice, path, "Internal marker")
    admin = decide(host, pending(host, group)[0])
    assert (
        admin["project_id"] == project
        and admin["project_name"] == "Internal project title"
    )
    dev = decide(first, pending(first, group)[0])
    assert dev["internal"]
    guest_offer = pending(second, group)[0]
    assert guest_offer["project_bound"] and guest_offer["project_id"] is None
    assert project not in json.dumps(guest_offer)
    # The sender has not received the new audience event yet. Only an
    # already committed send may be acknowledged under the earlier version.
    draft = {
        "client_msg_id": "lost-response",
        "text": "For the internal group",
        "generation": dev["generation"],
        "room_version": dev["version"],
    }
    inbox = path + "/messages"
    original = first.call("POST", inbox, draft)
    guest = decide(second, guest_offer)
    assert guest["project_bound"] and not guest["internal"]
    assert first.call("POST", inbox, draft)["id"] == original["id"]
    first.call("POST", inbox, dict(draft, client_msg_id="unsent"), 409)
    first.call("POST", inbox, dict(draft, text="different"), 409)
    assert first.call("GET", path)["seq"] == guest["seq"]
    assert not second.call("GET", inbox)["messages"]
    visible = post(
        first, path, "Reviewed for this audience", room_version=guest["version"]
    )
    assert visible["seq"] == guest["seq"] + 1
    assert [m["id"] for m in second.call("GET", inbox)["messages"]] == [visible["id"]]
    assert project not in json.dumps(
        guest
    ) and "Internal project title" not in json.dumps(guest)
    second.call("GET", projects, status=404)
    # A public code from the owner admits only a guest to the space.
    code = issue(alice, path)
    assert code["token"] not in json.dumps(alice.call("GET", path + "/invites"))
    outsider = suite.login("new-room-guest", code["token"])
    assert outsider.call("GET", API + "/me")["role"] == "guest"
    outsider.call("GET", CONTACTS, status=403)
    outsider.call("GET", path, status=404)
    assert outsider.call("GET", API + "/projects")["projects"] == []
    first.call("POST", ROOMS + "/invites/preview", {"token": code["token"]}, 404)
    enrollment = pending(outsider, group)[0]
    assert enrollment["allow_model"] and enrollment["external"] == "off"
    started = decide(outsider, enrollment)
    assert started["visible_from"] > before["seq"] and not started["internal"]
    assert outsider.call("GET", path + "/messages")["messages"] == []
    assert project not in json.dumps(started)
    outsider.call("GET", projects, status=404)
    version = started["version"]
    for who in (first, second, outsider):
        alice.call(
            "POST", path + "/transfer", {"version": version, "user": me(who)}, 403
        )
    result = alice.call(
        "POST", path + "/transfer", {"version": version, "user": me(host)}
    )
    assert result["owner_id"] == me(host)
    alice.call("POST", projects + "/members", {"user": me(host), "role": "remove"}, 409)
    assert outsider.call("GET", path)["generation"] == 1
    outsider.call(
        "DELETE", f"{path}/members/user/{me(outsider)}?version={result['version']}"
    )
    decide(outsider, enrollment, status=404)
    other_post = post(host, path, "After exit")
    again = decide(outsider, issue(host, path, outsider))
    assert again["generation"] == 2 and again["visible_from"] > other_post["seq"]
    decide(outsider, enrollment, status=404)
    assert outsider.call("GET", path + "/messages")["messages"] == []
    assert code["token"] not in json.dumps(alice.call("GET", API + "/audit"))


def run(suite):
    host, first, second, other = [
        suite.login(subject, suite.invite())
        for subject in ("invite-host", "same-first", "same-second", "unrelated")
    ]
    check_independent(suite, host, first, second, other)
    check_project(suite, host, first, second)
    print(
        "3A01–04 contacts, scoped consent, onboarding, stale sends, lost acknowledgements, revocation, ownership and re-entry verified",
        flush=True,
    )
