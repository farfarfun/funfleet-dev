"""Disposable Linux recovery and authorization rollback exercise for Actions."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from typing import TYPE_CHECKING

from cryptography.hazmat.primitives.asymmetric import rsa

if TYPE_CHECKING:
    from team import Client, Suite

TOOL = Path(__file__).resolve().parents[1] / "scripts/team_recovery.py"
DB = "funfleet.team.sqlite"
API = "/api/v2"
ROOMS = API + "/conversations"


def uid() -> str:
    return secrets.token_hex(24)


def tool(*args: Path | str, failed: bool = False) -> dict:
    command = [sys.executable, str(TOOL), *(str(arg) for arg in args)]
    result = subprocess.run(
        command, capture_output=True, text=True, check=False, timeout=15
    )
    if failed:
        assert result.returncode == 2 and not result.stdout, (
            args[0],
            result.returncode,
        )
        return {}
    assert result.returncode == 0, (args[0], result.stderr)
    return json.loads(result.stdout)


def private_json(path: Path, value: dict) -> Path:
    with os.fdopen(
        os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w"
    ) as stream:
        json.dump(value, stream)
    return path


def digest(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def capacity(client: Client, path: str) -> None:
    """Bounded concurrent sample. Do not extrapolate a sustainable production rate."""

    def write(n: int) -> tuple[int, float]:
        started = time.perf_counter()
        m = client.call("POST", path, {"client_msg_id": uid(), "text": f"capacity {n}"})
        return m["seq"], time.perf_counter() - started

    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=4) as pool:
        records = list(pool.map(write, range(32)))
    elapsed = time.perf_counter() - started
    seq = sorted(row[0] for row in records)
    assert seq == list(range(seq[0], seq[0] + 32))
    latency = sorted(round(row[1] * 1000, 2) for row in records)
    print(
        f"6A08 load sample 4 writers, 32 ordered messages, {32 / elapsed:.2f} messages/s, "
        f"p50 {latency[15]} ms, p95 {latency[30]} ms, peak {latency[-1]} ms",
        flush=True,
    )


def write_failure(suite: Suite, room: str) -> None:
    """Real SQLite writer contention must not allocate a sequence or phantom delivery."""
    client = suite.alice
    path = room + "/messages"
    before = client.call("GET", room)["seq"]
    message = {"client_msg_id": uid(), "text": "retry-after-lock"}
    with closing(suite.db()) as blocked:
        blocked.execute("BEGIN IMMEDIATE")
        try:
            client.call("POST", path, message, status=503)
        finally:
            blocked.rollback()
    assert client.call("GET", room)["seq"] == before
    retried = client.call("POST", path, message)
    assert (
        retried["seq"] == before + 1 and client.call("POST", path, message) == retried
    )
    print(
        "6A08 SQLite busy returned 503, rollback and one same-key retry verified",
        flush=True,
    )


def unknown_states(db: sqlite3.Connection) -> None:
    """Inject crash states only while the disposable Hub is offline."""
    expiry = int(time.time()) + 3600
    for state in ["running", "waiting", "stopping", "queued"]:
        task_id = "dr-" + state
        db.execute(
            "INSERT INTO team_proposals(id,space,user,request,fingerprint,expires) VALUES(?,'default','dr','{}',?,?)",
            (task_id, uid(), expiry),
        )
        db.execute(
            """INSERT INTO team_tasks(id,proposal,space,project,room,user,agent,recipient,resource,
            session,confirm_key,state,expires,lease,seen)
            VALUES(?,?,'default','dr','dr','dr','codex','dr',?,?,?, ?,?,?,unixepoch())""",
            (task_id, task_id, uid(), uid(), uid(), state, expiry, uid()),
        )
        db.execute(
            """INSERT INTO task_approvals(id,task,digest,operation,expires,status)
            VALUES(?,?,?,'{}',?,'approved')""",
            (task_id, task_id, uid(), expiry),
        )
        db.execute(
            """INSERT INTO task_publications(id,task,user,session,room,version,audience,summary,expires)
            VALUES(?,?,'dr',?,'dr',1,'[]','do not send',?)""",
            (task_id, task_id, uid(), expiry),
        )
    for state in ["sending", "pending", "retry", "recalling"]:
        db.execute(
            """INSERT INTO channel_deliveries(id,connection,route,room,message,version,seq,state,due)
            VALUES(?,'dr',?,'dr',?,1,1,?,?)""",
            ("dr-" + state, uid(), uid(), state, expiry),
        )
    db.execute(
        "INSERT INTO channel_inbound(scope,event,external,state,stamp) VALUES('dr','dr','dr','choose','dr')"
    )
    db.commit()


def check_quarantine(root: Path) -> None:
    with closing(sqlite3.connect((root / DB).as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert db.execute("PRAGMA foreign_key_check").fetchone() is None
        assert db.execute("SELECT count(*) FROM space_members").fetchone() == (1,)
        for table, where in {
            "im_members": "active",
            "im_rooms": "allow_model OR NOT closed OR external!='off'",
            "login_sessions": "revoked IS NULL",
            "project_members": "1",
            "project_resources": "enabled",
            "invitations": "remaining OR NOT revoked",
            "im_invites": "1",
            "legacy_claims": "1",
            "channel_connections": "active",
            "channel_control": """NOT paused OR NOT EXISTS(
                SELECT 1 FROM channel_revocations r WHERE r.scope=channel_control.scope
                AND r.subject_hash='' AND r.revoked_at>=(SELECT max(created) FROM recovery_checkpoint))""",
            "channel_routes": "1",
            "channel_consents": "1",
            "channel_previews": "1",
            "channel_pairings": "1",
            "channel_drafts": "1",
            "channel_inbound": "state IN ('pending','draft','queued','choose')",
            "channel_deliveries": "state IN ('sending','pending','retry','recalling','recall')",
            "task_approvals": "status IN ('approved','pending')",
            "task_publications": "expires>0",
            "team_proposals": "expires>0",
            "im_discussions": "status IN('running','queued','stopping')",
            "team_assets": "enabled AND NOT builtin",
            "team_project_agents": "actions!='[]' OR skills!='[]'",
            "team_model_policies": """policy->>'version' < 2 OR policy->>'models' IS NOT '[]'
                OR policy->>'discussion_origin' IS NOT NULL OR policy->>'allow_guests' IS NOT 0
                OR policy->>'runner_origins' IS NOT '[]'""",
            "team_memories": "status='active'",
        }.items():
            assert db.execute(
                f"SELECT count(*) FROM {table} WHERE {where}"
            ).fetchone() == (0,), table
        check_unreplayed(db)


def check_unreplayed(db: sqlite3.Connection) -> None:
    tasks = dict(
        db.execute(
            "SELECT id,state FROM team_tasks WHERE id LIKE 'dr-%' AND lease IS NULL"
        )
    )
    assert tasks == {
        "dr-running": "unknown",
        "dr-waiting": "unknown",
        "dr-stopping": "unknown",
        "dr-queued": "cancelled",
    }
    deliveries = dict(
        db.execute("SELECT id,state FROM channel_deliveries WHERE id LIKE 'dr-%'")
    )
    assert deliveries == {
        "dr-sending": "unknown",
        "dr-recalling": "unknown",
        "dr-pending": "cancelled",
        "dr-retry": "cancelled",
    }
    assert not db.execute(
        "SELECT 1 FROM task_approvals WHERE task LIKE 'dr-%' AND status != 'expired'"
    ).fetchone()


def rotated(suite: Suite) -> None:
    suite.env["FUNFLEET_TOKEN"] = uid()
    suite.env["FUNFLEET_RUNNERS"] = json.dumps({"fresh": uid()})
    for variable in list(suite.env):
        if variable in {
            "FUNFLEET_TEAM_BOOTSTRAP",
            "FUNFLEET_TEAM_LEGACY_GRANTS",
            "FUNFLEET_TEAM_CHAT_URL",
            "FUNFLEET_NAMESPACES",
            "FUNFLEET_CHANNELS",
        } or variable.startswith(("FUNFLEET_TEAM_MODEL", "FUNFLEET_CHANNEL_")):
            del suite.env[variable]
    suite.issuer.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    suite.issuer.kid = "fixture-rotated"


def check_inputs(root: Path, source: Path, saved: Path, key: Path, owner: Path) -> None:
    second = root / "second.key"
    tool("init-key", "--key-file", second)
    tool("verify", saved, "--key-file", second, failed=True)
    tool("init-key", "--key-file", key, failed=True)
    tool("backup", source, saved, "--key-file", key, failed=True)
    tool(
        "restore", saved, source, "--key-file", key, "--owner-file", owner, failed=True
    )
    fake = private_json(
        root / "fake.json", {**json.loads(owner.read_text()), "subject": "someone-else"}
    )
    tool(
        "restore",
        saved,
        root / "denied",
        "--key-file",
        key,
        "--owner-file",
        fake,
        failed=True,
    )
    assert not (root / "denied" / DB).exists()
    link = root / "link"
    link.symlink_to(saved)
    tool("verify", link, "--key-file", key, failed=True)
    # A second approved-looking value must not shadow an earlier property.
    ambiguous = private_json(root / "ambiguous.json", {})
    ambiguous.write_text('{"subject":"unapproved",' + owner.read_text()[1:])
    tool(
        "restore",
        saved,
        root / "ambiguous",
        "--key-file",
        key,
        "--owner-file",
        ambiguous,
        failed=True,
    )
    assert not (root / "ambiguous" / DB).exists()
    unsafe = root / "unsafe"
    shutil.copytree(saved, unsafe)
    archive = unsafe / "snapshot.sqlite"
    stored_key = unsafe / "included.key"
    shutil.copy2(key, stored_key)
    tool("verify", unsafe, "--key-file", stored_key, failed=True)
    stored_key.unlink()
    hardlink = root / "second-snapshot"
    os.link(archive, hardlink)
    tool("verify", unsafe, "--key-file", key, failed=True)
    hardlink.unlink()
    for suffix in ["-journal", "-shm", "-wal"]:
        sidecar = unsafe / (archive.name + suffix)
        sidecar.touch(mode=0o600)
        tool("verify", unsafe, "--key-file", key, failed=True)
        sidecar.unlink()
    archive.chmod(0o644)
    tool("verify", unsafe, "--key-file", key, failed=True)
    archive.chmod(0o600)
    with archive.open("r+b") as file:
        file.seek(128)
        marker = file.read(1)[0]
        file.seek(128)
        file.write(bytes([marker ^ 1]))
    tool("verify", unsafe, "--key-file", key, failed=True)


def exercise(suite: Suite, root: Path) -> None:
    start = time.monotonic()
    source = suite.root
    alice = suite.login("alice")
    suite.alice = alice
    owner_id = alice.call("GET", API + "/me")["id"]
    bob = suite.login("bob")
    bob_id = bob.call("GET", API + "/me")["id"]
    load = suite.login("recovery-" + uid(), suite.invite())
    load_id = load.call("GET", API + "/me")["id"]
    project = alice.call("POST", API + "/projects", {"name": "recovery"})["id"]
    policies = API + "/projects/" + project + "/model-policy"
    setting = alice.call("GET", policies)
    alice.call(
        "POST",
        policies,
        {
            "version": 0,
            "models": ["gpt-5.4"],
            "discussion_origin": setting["gateway"],
            "allow_guests": True,
            "runner_origins": [suite.url],
        },
    )
    members = API + "/projects/" + project + "/members"
    for user in [bob_id, load_id]:
        alice.call("POST", members, {"user": user, "role": "developer"})
    resource = alice.call(
        "POST",
        API + "/projects/" + project + "/resources",
        {"machine": "dr-machine", "root": "/srv/recovery", "actions": ["read"]},
    )
    machine = {"machine": "dr-machine", "root": "/srv/recovery"}
    credential = {"Authorization": "Bearer " + resource["token"]}
    assert (
        suite.anon.call("POST", API + "/runner/team/claim", machine, headers=credential)
        is None
    )
    health = API + "/audit/health"
    bob.call("GET", health, status=403)
    suite.login("alice", problem="old").call("GET", health, status=403)
    report = alice.call("GET", health)
    assert report["active_runners"] >= 1 and report["available_bytes"] > 0
    assert report["database_bytes"] > 0 and report["writes"] > 0
    assert all(type(value) is int and value >= 0 for value in report.values())
    group = alice.call(
        "POST",
        ROOMS,
        {
            "name": "recovery",
            "kind": "group",
            "project_id": project,
            "allow_model": True,
            "members": [{"kind": "user", "id": user} for user in [bob_id, load_id]],
        },
    )
    room = ROOMS + "/" + group["id"]
    capacity(load, room + "/messages")
    write_failure(suite, room)
    latest = alice.call("GET", health)
    assert (
        latest["write_errors"] > report["write_errors"]
        and latest["writes"] > report["writes"]
    )
    assert latest["max_write_ms"] >= latest["last_write_ms"]
    print(
        "6A08 owner-only operational statistics, live runner and write failure verified",
        flush=True,
    )
    invite = suite.invite()
    im_invite = alice.call("POST", room + "/invites", {"version": group["version"]})[
        "token"
    ]
    attachment = base64.b64encode(secrets.token_bytes(64).hex().encode()).decode()
    blob = alice.call(
        "POST",
        room + "/attachments",
        {"name": "receipt.txt", "mime": "text/plain", "data": attachment},
    )
    marker = alice.call(
        "POST",
        room + "/messages",
        {"client_msg_id": uid(), "text": "snapshot", "attachments": [blob["id"]]},
    )
    key = root / "backup.key"
    tool("init-key", "--key-file", key)
    tool("backup", source, root / "online", "--key-file", key, failed=True)
    suite.stop()
    with closing(suite.db()) as db:
        unknown_states(db)
    saved = root / "backup"
    quarantine = root / "quarantined"
    active = root / "active"
    owner = private_json(
        root / "owner.json",
        {"issuer": suite.issuer.issuer, "subject": "alice", "user_id": owner_id},
    )
    before = digest(source / DB)
    snapshot = tool("backup", source, saved, "--key-file", key)
    assert digest(source / DB) == before
    manifest = snapshot["result"]
    assert tool("verify", saved, "--key-file", key)["result"] == manifest
    assert manifest["counts"]["attachment_bytes"] >= len(base64.b64decode(attachment))
    check_inputs(root, source, saved, key, owner)
    assert digest(source / DB) == before
    # Lose one acknowledged write and a later revocation. The latter must
    # never be reconstructed as an active permission from the older snapshot.
    suite.restart()
    alice.call("GET", health, status=401)
    alice.call("PATCH", room, {"version": group["version"], "external": "full"}, 401)
    first = suite.login("alice")
    extra = first.call(
        "POST", room + "/messages", {"client_msg_id": uid(), "text": "after snapshot"}
    )
    first.call("POST", members, {"user": bob_id, "role": "remove"})
    suite.stop()
    failure_ns = time.time_ns()
    with closing(suite.db()) as db:
        count = db.execute("SELECT count(*) FROM im_messages").fetchone()[0]
    lost = count - manifest["counts"]["messages"]
    assert lost == 1 and extra["seq"] > marker["seq"]
    intact = digest(source / DB)
    recovery_start = time.monotonic()
    recovered = tool(
        "restore", saved, quarantine, "--key-file", key, "--owner-file", owner
    )
    check_quarantine(quarantine)
    with closing(sqlite3.connect(quarantine / DB)) as db:
        assert db.execute(
            "SELECT policy->>'version' FROM team_model_policies WHERE project=?",
            [project],
        ).fetchone() == (2,)
    inventory_path = root / "inventory.json"
    status = tool("inspect", quarantine, "--inventory-file", inventory_path)["result"]
    assert inventory_path.stat().st_mode & 0o777 == 0o600
    inventory = json.loads(inventory_path.read_bytes())
    assert inventory["checkpoint"] == status["checkpoint"]
    assert project in inventory["projects"]
    assert {
        "id": group["id"],
        "project": project,
        "first": group["visible_from"],
        "next": marker["seq"] + 1,
    } in inventory["rooms"]
    assert {"dr-running", "dr-sending", "dr-recalling"} <= {
        item["id"] for item in inventory["uncertain"]
    }
    tool("inspect", quarantine, "--inventory-file", inventory_path, failed=True)
    assert status["review"]["task"] >= 3 and status["review"]["delivery"] >= 2
    assert not status["authorized"]
    assert recovered["result"]["counts"]["messages"] == manifest["counts"]["messages"]
    assert (
        digest(source / DB) == intact
        and digest(saved / "snapshot.sqlite") == manifest["sha256"]
    )
    review = {
        "checkpoint": status["checkpoint"],
        "projects": [project],
        "rooms": {group["id"]: group["visible_from"]},
        "reconciled": [
            {"kind": "delivery", "id": "dr-sending", "outcome": "confirmed"},
            {"kind": "task", "id": "dr-running", "outcome": "unresolved"},
        ],
    }
    plan = private_json(root / "review.json", review)
    tool(
        "reauthorize",
        quarantine,
        root / "no-login",
        "--owner-file",
        owner,
        "--review-file",
        plan,
        failed=True,
    )
    assert not (root / "no-login" / DB).exists()
    rotated(suite)
    suite.root = quarantine
    suite.restart()
    for client in [alice, bob, load, first]:
        client.call("GET", API + "/me", status=401)
    suite.anon.call(
        "GET",
        "/api/v1/fleet",
        status=401,
        headers={"Authorization": "Bearer " + suite.owner},
    )
    suite.anon.call(
        "GET",
        "/api/v1/fleet",
        headers={"Authorization": "Bearer " + suite.env["FUNFLEET_TOKEN"]},
    )
    suite.anon.call(
        "POST", API + "/runner/team/claim", machine, status=401, headers=credential
    )
    for subject, token in [("bob", None), ("not-approved", invite)]:
        denied = type(suite.anon)(suite)
        denied.finish(denied.start(subject, token), False)
    fresh = suite.login("alice")
    assert fresh.call("GET", API + "/me")["id"] == owner_id
    assert fresh.call("GET", ROOMS)["conversations"] == []
    assert fresh.call("GET", API + "/projects")["projects"] == []
    assert fresh.call("GET", API + "/tasks")["tasks"] == []
    assert fresh.call("GET", API + "/legacy")["threads"] == []
    fresh.call("GET", room, status=404)
    fresh.call("POST", ROOMS + "/invites/preview", {"token": im_invite}, 404)
    fresh.call("GET", room + "/attachments/" + blob["id"], status=404)
    suite.stop()
    wrong = private_json(root / "wrong.json", {**review, "projects": [uid()]})
    baseline = digest(quarantine / DB)
    tool(
        "reauthorize",
        quarantine,
        root / "denied-project",
        "--owner-file",
        owner,
        "--review-file",
        wrong,
        failed=True,
    )
    assert not (root / "denied-project" / DB).exists()
    for tag, change in [
        ("checkpoint", {"checkpoint": status["checkpoint"] + 1}),
        ("range", {"rooms": {group["id"]: marker["seq"] + 2}}),
        ("duplicate", {"reconciled": review["reconciled"] * 2}),
    ]:
        invalid = private_json(root / (tag + ".json"), {**review, **change})
        tool(
            "reauthorize",
            quarantine,
            root / tag,
            "--owner-file",
            owner,
            "--review-file",
            invalid,
            failed=True,
        )
        assert not (root / tag / DB).exists()
    tool(
        "reauthorize", quarantine, active, "--owner-file", owner, "--review-file", plan
    )
    assert digest(quarantine / DB) == baseline and digest(source / DB) == intact
    remaining = root / "remaining.json"
    reviewed = tool("inspect", active, "--inventory-file", remaining)["result"]
    assert reviewed["authorized"]
    assert reviewed["review"]["task"] == status["review"]["task"]
    assert reviewed["review"]["delivery"] == status["review"]["delivery"] - 1
    decisions = {
        item["id"]: item["decision"]
        for item in json.loads(remaining.read_bytes())["uncertain"]
    }
    assert "dr-sending" not in decisions and decisions["dr-running"] == "unresolved"
    suite.root = active
    suite.restart()
    fresh.call("GET", API + "/me", status=401)
    final = suite.login("alice")
    visible = final.call("GET", room)
    assert (
        not visible["allow_model"]
        and visible["external"] == "off"
        and visible["generation"] > group["generation"]
    )
    assert [member["id"] for member in visible["members"]] == [owner_id]
    assert final.call("GET", room + "/attachments/" + blob["id"])["data"] == attachment
    assert final.call("GET", room + "/messages")["messages"][-1]["id"] == marker["id"]
    final.call("GET", room + "/messages/" + extra["id"], status=404)
    suite.alice = final
    member = suite.login("bob", suite.invite())
    member.call("GET", room, status=404)
    member.call("GET", API + "/projects/" + project, status=404)
    assert (
        final.call("GET", API + "/projects/" + project)["resources"][0]["enabled"]
        is False
    )
    with closing(suite.db()) as db:
        check_unreplayed(db)
    elapsed = time.monotonic() - recovery_start
    print(
        f"6A08 private snapshot {manifest['bytes']} bytes in {snapshot['seconds']:.3f}s, "
        f"restore {recovered['seconds']:.3f}s, owner-authorized recovery {elapsed:.3f}s, "
        f"snapshot age {(failure_ns - manifest['created_ns']) / 1e9:.3f}s, RPO sample {lost} acknowledged message lost. "
        "Legacy and device keys revoked, rotated OIDC signer verified, no stale grants or replays.",
        flush=True,
    )
    assert time.monotonic() - start < 150


def run(suite: Suite) -> None:
    previous_root = suite.root
    with tempfile.TemporaryDirectory() as safe:
        try:
            exercise(suite, Path(safe))
        finally:
            suite.stop()
            suite.root = previous_root
