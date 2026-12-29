"""Transfer a synthetic recovery case between two GitHub-hosted Linux VMs."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import shutil
import tempfile
import time
from contextlib import closing
from pathlib import Path

import team
import team_im
import team_recovery as dr

MACHINE = {"machine": "recovery-vm", "root": "/srv/dr-fixture"}
PAYLOAD = base64.b64encode(b"synthetic offline recovery attachment").decode()
FILES = {"snapshot.sqlite", "manifest.json", "case.json"}


def marker(label: str) -> str:
    # Public, deterministic test vectors. Neither VM passes credentials to
    # the other. The independent Actions job output pins the transfer.
    context = f"dr-test:{os.environ['GITHUB_RUN_ID']}:{os.environ['GITHUB_SHA']}"
    return hashlib.sha256(f"{context}:{label}".encode()).hexdigest()


def backup_key(root: Path) -> Path:
    path = root / "fixture.key"
    path.write_bytes(bytes.fromhex(marker("test-only-hmac")))
    path.chmod(0o600)
    return path


def proof(label: str) -> str:
    return team.b64(hashlib.sha256(marker(label).encode()).digest())


def check_old_credentials(suite: team.Suite, status: int) -> None:
    suite.anon.call(
        "GET",
        team.API + "/me",
        status=status,
        headers={"Cookie": "ff_team=" + marker("cookie")},
    )
    suite.anon.call(
        "POST",
        team.API + "/runner/team/claim",
        MACHINE,
        status=status,
        headers={"Authorization": "Bearer " + marker("machine")},
    )
    suite.anon.call(
        "GET",
        "/api/v1/fleet",
        status=status,
        headers={"Authorization": "Bearer " + marker("legacy")},
    )


def boot_id() -> str:
    return dr.digest(Path("/proc/sys/kernel/random/boot_id"))


def prepare(suite: team.Suite, root: Path, transfer: Path) -> None:
    # Never export the general acceptance database or an existing worktree.
    suite.root.mkdir(mode=0o700)
    suite.env["FUNFLEET_TOKEN"] = marker("legacy")
    suite.restart()
    suite.alice = owner = suite.login("dr-owner", bootstrap=team.BOOTSTRAP)
    owner_id = owner.call("GET", team.API + "/me")["id"]
    member_id = suite.login("dr-member", suite.invite()).call("GET", team.API + "/me")[
        "id"
    ]
    project = owner.call("POST", team.API + "/projects", {"name": "test"})["id"]
    path = team.API + "/projects/" + project
    owner.call("POST", path + "/members", {"user": member_id, "role": "developer"})
    owner.call("POST", path + "/resources", {**MACHINE, "actions": ["read"]})
    group = owner.call(
        "POST",
        dr.ROOMS,
        {
            "kind": "group",
            "name": "test",
            "project_id": project,
            "members": [{"kind": "user", "id": member_id}],
        },
    )
    room = dr.ROOMS + "/" + group["id"]
    blob = owner.call(
        "POST",
        room + "/attachments",
        {"name": "dr.txt", "mime": "text/plain", "data": PAYLOAD},
    )
    message = owner.call(
        "POST",
        room + "/messages",
        {"client_msg_id": dr.uid(), "text": "saved", "attachments": [blob["id"]]},
    )
    suite.stop()
    # Use reproducible throwaway credentials for the cross-VM rejection test.
    # Prove that these exact values work before taking the snapshot.
    with closing(suite.db()) as db:
        assert (
            db.execute(
                "UPDATE login_sessions SET session=? WHERE user=?",
                (proof("cookie"), owner_id),
            ).rowcount
            == 1
        )
        assert (
            db.execute(
                "UPDATE project_resources SET token=?", (proof("machine"),)
            ).rowcount
            == 1
        )
        db.commit()
    suite.restart()
    check_old_credentials(suite, 200)
    suite.stop()
    with closing(suite.db()) as db:
        dr.unknown_states(db)
    key = backup_key(root)
    transfer.parent.mkdir(mode=0o700)
    dr.tool("backup", suite.root, transfer, "--key-file", key)
    manifest = dr.tool("verify", transfer, "--key-file", key)["result"]
    assert manifest["counts"]["messages"] == 1
    suite.restart()
    owner = suite.login("dr-owner")
    extra = owner.call(
        "POST",
        room + "/messages",
        {"client_msg_id": dr.uid(), "text": "after the snapshot"},
    )
    owner.call("POST", path + "/members", {"user": member_id, "role": "remove"})
    suite.stop()
    failure_ns = time.time_ns()
    with closing(suite.db()) as db:
        count = db.execute("SELECT count(*) FROM im_messages").fetchone()[0]
    assert count == manifest["counts"]["messages"] + 1
    record = dr.private_json(
        transfer / "case.json",
        {
            "boot": boot_id(),
            "run": marker("run"),
            "hub": dr.digest(team.BIN),
            "manifest": dr.digest(transfer / "manifest.json"),
            "failure_ns": failure_ns,
            "owner": owner_id,
            "issuer": suite.issuer.issuer,
            "project": project,
            "room": group["id"],
            "first": group["visible_from"],
            "generation": group["generation"],
            "marker": message["id"],
            "blob": blob["id"],
            "lost": extra["id"],
        },
    )
    assert {entry.name for entry in transfer.iterdir()} == FILES
    with Path(os.environ["GITHUB_OUTPUT"]).open("a") as output:
        print("receipt=" + dr.digest(record), file=output)
    print(
        "6A08 synthetic snapshot verified. One later write acknowledged and one membership revoked."
    )


def deploy(suite: team.Suite, root: Path, case: dict) -> None:
    release = root / "release"
    release.mkdir(mode=0o700)
    team.BIN = Path(shutil.copyfile(team.BIN, release / "funfleet"))
    assert dr.digest(team.BIN) == case["hub"]
    team.BIN.chmod(0o700)
    shutil.copytree("web", release / "web")
    dr.rotated(suite)
    config = dr.private_json(release / "service.json", suite.env)
    suite.env = json.loads(config.read_bytes())


def start(suite: team.Suite, root: Path, data: Path) -> None:
    suite.root = data
    web = root / "release/web"
    (data / "web").symlink_to(web, target_is_directory=True)
    suite.restart()
    for name in ["index.html", "main.dart.js", "channels/chat.js"]:
        _, content = suite.anon.request("GET", "/" + name)
        assert content and content == (web / name).read_bytes()
    for name in [dr.DB, "service.json", "snapshot.sqlite", "case.json"]:
        suite.anon.request("GET", "/" + name, status=404)
    check_old_credentials(suite, 401)


def recover(suite: team.Suite, root: Path, transfer: Path) -> None:
    started = time.monotonic()
    assert {item.name for item in transfer.iterdir()} == FILES
    transfer.chmod(0o700)
    for item in transfer.iterdir():
        assert item.is_file() and not item.is_symlink()
        item.chmod(0o600)
    receipt = transfer / "case.json"
    assert dr.digest(receipt) == os.environ["DR_RECEIPT"]
    case = json.loads(receipt.read_bytes())
    assert case["run"] == marker("run") and case["boot"] != boot_id()
    assert case["manifest"] == dr.digest(transfer / "manifest.json")
    assert case["issuer"] == suite.issuer.issuer
    key = backup_key(root)
    manifest = dr.tool("verify", transfer, "--key-file", key)["result"]
    deploy(suite, root, case)
    quarantine, active = root / "hold", root / "active"
    approval = dr.private_json(
        root / "owner.json",
        {
            "issuer": suite.issuer.issuer,
            "subject": "dr-owner",
            "user_id": case["owner"],
        },
    )
    dr.tool(
        "restore", transfer, quarantine, "--key-file", key, "--owner-file", approval
    )
    dr.check_quarantine(quarantine)
    inventory = root / "inventory.json"
    dr.tool("inspect", quarantine, "--inventory-file", inventory)
    review = json.loads(inventory.read_bytes())
    assert review["projects"] == [case["project"]]
    assert [room["id"] for room in review["rooms"]] == [case["room"]]
    decisions = {"dr-sending": "confirmed", "dr-recalling": "unresolved"}
    assert {
        row["id"] for row in review["uncertain"] if row["kind"] == "delivery"
    } == set(decisions)
    plan = dr.private_json(
        root / "review.json",
        {
            "checkpoint": review["checkpoint"],
            "projects": [case["project"]],
            "rooms": {case["room"]: case["first"]},
            "reconciled": [
                {
                    "kind": row["kind"],
                    "id": row["id"],
                    "outcome": decisions.get(row["id"], "unresolved"),
                }
                for row in review["uncertain"]
            ],
        },
    )
    start(suite, root, quarantine)
    denied = team.Client(suite)
    denied.finish(denied.start("dr-member"), False)
    login = suite.login("dr-owner")
    room = dr.ROOMS + "/" + case["room"]
    login.call("GET", room, status=404)
    login.call("GET", room + "/attachments/" + case["blob"], status=404)
    suite.stop()
    dr.tool(
        "reauthorize",
        quarantine,
        active,
        "--owner-file",
        approval,
        "--review-file",
        plan,
    )
    status = dr.tool("inspect", active)["result"]
    assert status["authorized"] and status["review"]["delivery"] == 1
    start(suite, root, active)
    login.call("GET", team.API + "/me", status=401)
    suite.alice = owner = suite.login("dr-owner")
    info = owner.call("GET", room)
    assert info["generation"] > case["generation"]
    assert [m["id"] for m in info["members"]] == [case["owner"]]
    assert info["external"] == "off" and not info["allow_model"]
    rows = owner.call("GET", room + "/messages")["messages"]
    assert [m["id"] for m in rows] == [case["marker"]]
    assert owner.call("GET", room + "/attachments/" + case["blob"])["data"] == PAYLOAD
    owner.call("GET", room + "/messages/" + case["lost"], status=404)
    member = suite.login("dr-member", suite.invite())
    member.call("GET", room, status=404)
    member.call("GET", team.API + "/projects/" + case["project"], status=404)
    write = {"client_msg_id": dr.uid(), "text": "back online"}
    repeated = owner.call("POST", room + "/messages", write)
    assert owner.call("POST", room + "/messages", write) == repeated
    assert len(owner.call("GET", room + "/messages")["messages"]) == 2
    with closing(suite.db()) as db:
        dr.check_unreplayed(db)
    print(
        f"6A08 different VM, same Hub, Web and isolated configuration verified. "
        f"Snapshot age at source failure {(case['failure_ns'] - manifest['created_ns']) / 1e9:.3f}s, "
        f"one acknowledged write lost, restore to read/write {time.monotonic() - started:.3f}s. "
        "Old credentials refused, login and attachment verified, no stale grants or replays."
    )


def main() -> None:
    if os.environ.get("GITHUB_ACTIONS") != "true" or not __debug__:
        raise SystemExit("This recovery fixture is for GitHub Actions only")
    action = {"team": prepare, "recovery": recover}[os.environ["GITHUB_JOB"]]
    temp = Path(os.environ["RUNNER_TEMP"])

    # Keep the issuer URL stable across VMs while generating a new signer and
    # client secret. The common test provider normally chooses a random port.
    with (
        tempfile.TemporaryDirectory(dir=temp) as directory,
        team.provider(port=18624) as issuer,
    ):
        root = Path(directory)
        suite = team.Suite(root / "source", issuer, team_im.Model())
        suite.env.pop("FUNFLEET_NAMESPACES")
        suite.env.pop("FUNFLEET_TEAM_LEGACY_GRANTS")
        try:
            action(suite, root, temp / "dr/snapshot")
        finally:
            suite.stop()


if __name__ == "__main__":
    main()
