"""Offline Linux recovery of the FunFleet team database into a new directory.

Keys, snapshot directories and review inputs must be private. The snapshot
contains application data in clear text. Store it on encrypted media.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import stat
import sys
import time
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

DATABASE = "funfleet.team.sqlite"
ARCHIVE = "snapshot.sqlite"
MANIFEST = "manifest.json"
FORMAT = "funfleet-team-offline-v1"
TABLES = {
    "users",
    "oidc_subjects",
    "spaces",
    "space_members",
    "login_sessions",
    "logout_events",
    "projects",
    "project_members",
    "project_resources",
    "invitations",
    "invitation_uses",
    "audit_log",
    "legacy_claims",
    "im_rooms",
    "im_members",
    "im_invites",
    "im_messages",
    "im_events",
    "im_attachments",
    "im_model_floor",
    "im_private_replies",
    "team_assets",
    "team_asset_versions",
    "team_memories",
    "im_discussions",
    "im_turns",
    "channel_control",
    "channel_limits",
    "channel_proofs",
    "channel_pairings",
    "external_identities",
    "channel_connections",
    "channel_bots",
    "channel_previews",
    "channel_routes",
    "channel_consents",
    "channel_inbound",
    "channel_drafts",
    "channel_external_messages",
    "channel_deliveries",
    "team_proposals",
    "team_tasks",
    "task_approvals",
    "task_publications",
}
REVIEW = {"recovery_checkpoint", "recovery_items"}
# Earlier v1 snapshots predate the reverse source index and explicit follow-ups.
# The Hub rebuilds the former and creates an empty supplemental input table.
V1_EXTENSIONS = {"im_reply_inputs", "im_discussion_inputs"}


class Refused(Exception):
    """Safe diagnostic with no path, object identifiers or credentials."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise Refused(message)


def absolute(path: Path) -> Path:
    require(".." not in path.parts, "Parent path components are not allowed")
    path = path.absolute()
    require(path.resolve(strict=False) == path, "Symbolic links are not allowed")
    return path


def private(path: Path, *, directory: bool = False) -> Path:
    path = absolute(path)
    metadata = path.lstat()
    valid = (
        stat.S_ISDIR(metadata.st_mode) and stat.S_IMODE(metadata.st_mode) == 0o700
        if directory
        else stat.S_ISREG(metadata.st_mode)
        and metadata.st_nlink == 1
        and stat.S_IMODE(metadata.st_mode) == 0o600
    )
    require(
        valid and metadata.st_uid == os.geteuid(),
        "Require owned 0700 directories and unlinked 0600 regular files",
    )
    return path


def input_file(path: Path) -> Path:
    private(path.parent, directory=True)
    return private(path)


def create_file(path: Path, data: bytes = b"") -> None:
    private(path.parent, directory=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())


def sync_directory(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def new_directory(path: Path) -> Path:
    private(path.parent, directory=True)
    path = absolute(path)
    path.mkdir(mode=0o700)
    sync_directory(path.parent)
    return private(path, directory=True)


def init_key(key_file: Path) -> None:
    create_file(key_file, secrets.token_bytes(32))
    sync_directory(key_file.parent)


def key_bytes(path: Path) -> bytes:
    path = input_file(path)
    require(path.stat().st_size == 32, "Expected a 32-byte private backup key")
    return path.read_bytes()


def encode(data: object) -> bytes:
    return json.dumps(
        data, separators=(",", ":"), sort_keys=True, allow_nan=False
    ).encode()


def read_object(path: Path) -> dict:
    def unique_keys(pairs: list[tuple[str, object]]) -> dict:
        obj = dict(pairs)
        require(len(obj) == len(pairs), "Duplicate JSON property")
        return obj

    path = input_file(path)
    require(path.stat().st_size <= 1024 * 1024, "Review document too large")
    value = json.loads(path.read_bytes(), object_pairs_hook=unique_keys)
    require(isinstance(value, dict), "Expected a JSON object")
    return value


def checksum(path: Path) -> str:
    digest = hashlib.sha256()
    with input_file(path).open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def no_sidecars(path: Path) -> None:
    for suffix in ["-journal", "-shm", "-wal"]:
        require(
            not os.path.lexists(str(path) + suffix),
            "Journal or WAL present. Complete normal SQLite recovery on an isolated copy first",
        )


def check_database(db: sqlite3.Connection) -> None:
    version = db.execute("PRAGMA user_version").fetchone()[0]
    require(version in (1, 2, 3, 4), "Unsupported team database version")
    if version >= 2:
        require(
            db.execute(
                "SELECT 1 FROM team_assets WHERE scope_since IS NULL OR scope_since NOT BETWEEN 1 AND head LIMIT 1"
            ).fetchone()
            is None,
            "Invalid Agent history boundary",
        )
    tables = {
        row[0]
        for row in db.execute(
            "SELECT name FROM sqlite_schema WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )
    }
    expected = TABLES | ({"team_project_agents"} if version >= 3 else set())
    if version >= 4:
        expected.add("team_model_policies")
        # Early v4 snapshots predate the short-lived channel cutoffs.
        if "channel_revocations" in tables:
            expected.add("channel_revocations")
    require(
        tables - V1_EXTENSIONS in (expected, expected | REVIEW),
        "Unexpected team schema. Review the recovery rules for this build",
    )
    triggers = {
        row[0]
        for row in db.execute("SELECT name FROM sqlite_schema WHERE type='trigger'")
    }
    require(triggers == {"team_task_fixed"}, "Unexpected database triggers")
    require(
        db.execute("PRAGMA integrity_check").fetchall() == [("ok",)],
        "Database integrity check failed",
    )
    require(
        db.execute("PRAGMA foreign_key_check").fetchone() is None,
        "Database foreign key violation",
    )


@contextmanager
def offline(path: Path) -> Iterator[sqlite3.Connection]:
    source = input_file(path)
    no_sidecars(source)
    before = source.stat()
    with source.open("rb") as lock:
        # Even an idle current Hub keeps an exclusive flock on the database.
        fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
        # SQLite rollback writers must take an exclusive reserved-byte lock.
        fcntl.lockf(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
        no_sidecars(source)
        with closing(
            sqlite3.connect(
                source.as_uri() + "?mode=ro&immutable=1", uri=True, timeout=1
            )
        ) as db:
            db.execute("PRAGMA query_only=ON")
            check_database(db)
            yield db
            no_sidecars(source)
            after = private(source).stat()
            require(
                (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
                == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns),
                "Source changed during offline copy",
            )


def counts(db: sqlite3.Connection) -> dict[str, int]:
    return {
        name: db.execute(statement).fetchone()[0]
        for name, statement in {
            "messages": "SELECT count(*) FROM im_messages",
            "events": "SELECT count(*) FROM im_events",
            "attachments": "SELECT count(*) FROM im_attachments",
            "attachment_bytes": "SELECT coalesce(sum(length(data)),0) FROM im_attachments",
            "audit_seq": "SELECT coalesce(max(seq),0) FROM audit_log",
            "tasks": "SELECT count(*) FROM team_tasks",
        }.items()
    }


@contextmanager
def clone(source: Path, target: Path) -> Iterator[sqlite3.Connection]:
    create_file(target)
    with offline(source) as original, closing(sqlite3.connect(target, timeout=2)) as db:
        original.backup(db)
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA secure_delete=ON")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA journal_mode=DELETE")
        check_database(db)
        db.execute("BEGIN IMMEDIATE")
        try:
            yield db
            check_database(db)
            db.commit()
        except BaseException:
            db.rollback()
            raise
    no_sidecars(target)
    with private(target).open("rb") as file:
        os.fsync(file.fileno())


def backup(source: Path, target: Path, key_file: Path) -> dict:
    key = key_bytes(key_file)
    root = private(source, directory=True)
    require(
        not key_file.resolve().is_relative_to(root),
        "Keep the backup key outside the data directory",
    )
    destination = new_directory(target)
    archive = destination / ARCHIVE
    with clone(root / DATABASE, archive) as db:
        report = counts(db)
    manifest = {
        "format": FORMAT,
        "created_ns": time.time_ns(),
        "counts": report,
        "bytes": archive.stat().st_size,
        "sha256": checksum(archive),
    }
    tag = hmac.digest(key, encode(manifest), "sha256").hex()
    create_file(destination / MANIFEST, encode({"manifest": manifest, "mac": tag}))
    sync_directory(destination)
    return manifest


def verify(source: Path, key_file: Path) -> dict:
    key = key_bytes(key_file)
    root = private(source, directory=True)
    require(
        not key_file.resolve().is_relative_to(root),
        "Keep the backup key outside the archive",
    )
    record = read_object(root / MANIFEST)
    manifest = record.get("manifest")
    require(
        isinstance(manifest, dict)
        and isinstance(record.get("mac"), str)
        and hmac.compare_digest(
            hmac.digest(key, encode(manifest), "sha256").hex(), record["mac"]
        ),
        "Backup authentication failed",
    )
    archive = private(root / ARCHIVE)
    require(
        manifest.get("format") == FORMAT
        and manifest.get("bytes") == archive.stat().st_size
        and manifest.get("sha256") == checksum(archive),
        "Backup digest or size mismatch",
    )
    with offline(archive) as db:
        require(manifest.get("counts") == counts(db), "Backup checkpoint mismatch")
    return manifest


def owner_id(db: sqlite3.Connection, approval: dict) -> str:
    require(
        set(approval) == {"issuer", "subject", "user_id"}
        and all(isinstance(value, str) and value for value in approval.values()),
        "An exact issuer, subject and user_id must be approved",
    )
    owners = db.execute("""SELECT s.user,o.issuer,o.subject,u.enabled FROM space_members s
        JOIN users u ON u.id=s.user LEFT JOIN oidc_subjects o ON o.user=s.user
        WHERE s.space='default' AND s.role='owner'""").fetchall()
    require(
        owners == [(approval["user_id"], approval["issuer"], approval["subject"], 1)],
        "Approval does not identify the unique enabled original owner",
    )
    return approval["user_id"]


def checkpoint(db: sqlite3.Connection, owner: str, manifest: dict) -> int:
    db.execute("""CREATE TABLE IF NOT EXISTS recovery_checkpoint(
        seq INTEGER PRIMARY KEY, owner TEXT NOT NULL, snapshot TEXT NOT NULL, created INTEGER NOT NULL,
        authorized INTEGER)""")
    db.execute("""CREATE TABLE IF NOT EXISTS recovery_items(
        checkpoint INTEGER NOT NULL REFERENCES recovery_checkpoint(seq), kind TEXT NOT NULL,
        object_id TEXT NOT NULL, subject TEXT NOT NULL, previous TEXT NOT NULL, visible_from INTEGER,
        decision TEXT, PRIMARY KEY(checkpoint,kind,object_id,subject))""")
    seq = db.execute(
        """INSERT INTO audit_log(space,user,action,target)
        VALUES('default',?,'recovery.quarantine',?)""",
        (owner, manifest["sha256"]),
    ).lastrowid
    require(seq is not None, "Recovery checkpoint unavailable")
    db.execute(
        "INSERT INTO recovery_checkpoint(seq,owner,snapshot,created) VALUES(?,?,?,unixepoch())",
        (seq, owner, manifest["sha256"]),
    )
    # Preserve evidence of former grants without consulting it for authorization.
    for query in [
        "SELECT ?, 'space',space,user,role,NULL,NULL FROM space_members",
        "SELECT ?, 'project',project,user,role,NULL,NULL FROM project_members",
        """SELECT ?, 'room',m.room,m.member,CASE WHEN m.kind='agent' THEN 'agent'
            WHEN c.owner=m.member THEN 'owner' ELSE 'member' END,m.visible_from,NULL
            FROM im_members m JOIN im_rooms c ON c.id=m.room WHERE m.active AND NOT c.closed""",
        "SELECT ?, 'asset',id,owner,space,NULL,NULL FROM team_assets WHERE NOT builtin",
        "SELECT ?, 'memory',id,author,space,NULL,NULL FROM team_memories WHERE status!='forgotten'",
        "SELECT ?, 'task',id,user,state,NULL,NULL FROM team_tasks WHERE state IN ('running','waiting','stopping','unknown')",
        "SELECT ?, 'delivery',id,connection,state,NULL,NULL FROM channel_deliveries WHERE state IN ('sending','recalling','recall','unknown','copied')",
    ]:
        db.execute("INSERT INTO recovery_items " + query, (seq,))
    return seq


def quarantine(db: sqlite3.Connection, owner: str, manifest: dict) -> int:
    seq = checkpoint(db, owner, manifest)
    # Old sessions, channel routes and runners are separate credentials.
    db.execute(
        "UPDATE login_sessions SET revoked=coalesce(revoked,unixepoch()),expires=0"
    )
    db.execute("UPDATE invitations SET revoked=1,remaining=0,expires=0")
    db.execute("DELETE FROM space_members WHERE space!='default' OR user!=?", (owner,))
    db.execute("DELETE FROM project_members")
    db.execute("UPDATE projects SET version=version+1")
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version >= 4:
        db.execute("""UPDATE team_model_policies SET policy=json_object(
           'version',json_extract(policy,'$.version')+1,'models',json('[]'),
           'discussion_origin',NULL,'allow_guests',json('false'),'runner_origins',json('[]'))""")
    if version >= 3:
        # Deleting a policy would silently restore defaults for that Agent.
        db.execute(
            "UPDATE team_project_agents SET version=version+1,actions='[]',skills='[]'"
        )
    db.execute(
        "UPDATE project_resources SET enabled=0,token=lower(hex(randomblob(32)))"
    )
    db.execute(
        "UPDATE im_rooms SET closed=1,version=version+1,allow_model=0,external='off',mode='mention',host=NULL"
    )
    db.execute("UPDATE im_members SET active=0,generation=generation+1,pinned=0")
    db.execute("DELETE FROM im_attachments WHERE message IS NULL")
    db.execute("""UPDATE im_discussions SET status='interrupted',reason='RECOVERY',generation=generation+1,
        preview=NULL,session=NULL WHERE status IN ('queued','running','stopping')""")
    db.execute("UPDATE im_turns SET status='interrupted' WHERE status='running'")
    # Hiding old assets also prevents their draft contents from appearing in a
    # newly invited reviewer's catalog. Keep the original space in the ledger.
    held = "quarantine-" + secrets.token_hex(16)
    db.execute("UPDATE team_assets SET space=?,enabled=0 WHERE NOT builtin", (held,))
    db.execute(
        "UPDATE team_memories SET space=?,status='quarantined' WHERE status!='forgotten'",
        (held,),
    )
    db.execute("UPDATE team_proposals SET expires=0")
    db.execute("""UPDATE team_tasks SET state=CASE WHEN state='queued' THEN 'cancelled' ELSE 'unknown' END,
        progress='RECOVERY_REVIEW',lease=NULL,expires=0 WHERE state IN ('queued','running','waiting','stopping','unknown')""")
    db.execute(
        "UPDATE task_approvals SET status='expired',expires=0 WHERE status IN ('pending','approved')"
    )
    db.execute("UPDATE task_publications SET expires=0")
    db.execute(
        "INSERT OR IGNORE INTO channel_control(app,scope,paused) SELECT DISTINCT app,scope,1 FROM channel_connections"
    )
    db.execute("UPDATE channel_control SET paused=1")
    if db.execute(
        "SELECT 1 FROM sqlite_schema WHERE type='table' AND name='channel_revocations'"
    ).fetchone():
        # A late login grant or callback must not attach to the first device
        # paired after an operator reopens an application.
        db.execute("""INSERT INTO channel_revocations(scope,subject_hash,revoked_at)
            SELECT scope,'',unixepoch() FROM (
                SELECT scope FROM channel_control UNION SELECT scope FROM channel_pairings
                UNION SELECT scope FROM channel_bots
            ) WHERE 1 ON CONFLICT(scope,subject_hash) DO UPDATE
            SET revoked_at=max(revoked_at,excluded.revoked_at)""")
    db.execute("UPDATE channel_connections SET active=0")
    db.execute("""UPDATE channel_deliveries SET state=CASE WHEN state IN ('sending','recalling','recall','unknown')
        THEN 'unknown' ELSE 'cancelled' END, reason='recovery',redact=1
        WHERE state NOT IN ('sent','copied','cancelled')""")
    db.execute(
        "UPDATE channel_inbound SET state='cancelled' WHERE state IN ('pending','draft','queued','choose')"
    )
    for table in [
        "legacy_claims",
        "im_invites",
        "channel_pairings",
        "channel_proofs",
        "channel_bots",
        "external_identities",
        "channel_previews",
        "channel_consents",
        "channel_routes",
        "channel_external_messages",
        "channel_drafts",
    ]:
        db.execute("DELETE FROM " + table)
    return seq


def review_counts(db: sqlite3.Connection, seq: int) -> dict[str, int]:
    return dict(
        db.execute(
            """SELECT kind,count(*) FROM recovery_items WHERE checkpoint=? AND (decision IS NULL OR decision='unresolved')
        GROUP BY kind""",
            (seq,),
        )
    )


def publish_db(stage: Path) -> None:
    # Link creation is exclusive. A raw unreviewed copy is never published at
    # the filename opened by the Hub, including on interrupted restores.
    os.link(stage, stage.parent / DATABASE, follow_symlinks=False)
    stage.unlink()
    sync_directory(stage.parent)


def restore(source: Path, target: Path, key_file: Path, owner_file: Path) -> dict:
    owner = read_object(owner_file)
    manifest = verify(source, key_file)
    root = new_directory(target)
    stage = root / ".restore.sqlite"
    with clone(source / ARCHIVE, stage) as db:
        approved = owner_id(db, owner)
        seq = quarantine(db, approved, manifest)
        report = {
            "checkpoint": seq,
            "review": review_counts(db, seq),
            "snapshot_ns": manifest["created_ns"],
            "counts": counts(db),
        }
    require(
        checksum(source / ARCHIVE) == manifest["sha256"],
        "Archive changed during recovery",
    )
    publish_db(stage)
    return report


def inspect(source: Path, inventory_file: Path | None = None) -> dict:
    with offline(private(source, directory=True) / DATABASE) as db:
        record = db.execute(
            "SELECT seq,authorized FROM recovery_checkpoint ORDER BY seq DESC LIMIT 1"
        ).fetchone()
        require(record is not None, "No recovery checkpoint")
        seq, authorized = record
        if inventory_file is not None:
            # Only display the few grants recoverable by this tool, plus
            # identifiers for cross-checking uncertain external operations.
            # Keep them off stdout and out of shell and CI logs.
            inventory = {
                "checkpoint": seq,
                "projects": [
                    row[0]
                    for row in db.execute(
                        """SELECT p.id FROM recovery_items r JOIN projects p ON p.id=r.object_id
                        JOIN recovery_checkpoint c ON c.seq=r.checkpoint
                        WHERE r.checkpoint=? AND r.kind='project' AND r.previous='owner'
                        AND r.subject=c.owner AND p.space='default' ORDER BY p.id""",
                        (seq,),
                    )
                ],
                "rooms": [
                    {"id": room, "project": project, "first": first, "next": end}
                    for room, project, first, end in db.execute(
                        """SELECT g.id,g.project,r.visible_from,g.seq+1 FROM recovery_items r
                        JOIN im_rooms g ON g.id=r.object_id
                        JOIN recovery_checkpoint c ON c.seq=r.checkpoint
                        WHERE r.checkpoint=? AND r.kind='room' AND r.previous='owner'
                        AND r.subject=c.owner AND g.owner=c.owner AND g.space='default'
                        AND g.kind='group' ORDER BY g.id""",
                        (seq,),
                    )
                ],
                "uncertain": [
                    {"kind": kind, "id": obj, "state": state, "decision": decision}
                    for kind, obj, state, decision in db.execute(
                        """SELECT kind,object_id,previous,decision FROM recovery_items
                        WHERE checkpoint=? AND kind IN ('task','delivery')
                        AND (decision IS NULL OR decision='unresolved') ORDER BY kind,object_id""",
                        (seq,),
                    )
                ],
            }
            create_file(inventory_file, encode(inventory))
            sync_directory(inventory_file.parent)
        return {
            "checkpoint": seq,
            "review": review_counts(db, seq),
            "authorized": authorized is not None,
            "counts": counts(db),
        }


def confirm_relogin(db: sqlite3.Connection, owner: str) -> int:
    latest = db.execute(
        """SELECT seq,owner,authorized FROM recovery_checkpoint ORDER BY seq DESC LIMIT 1"""
    ).fetchone()
    require(
        latest is not None and latest[1] == owner and latest[2] is None,
        "No pending recovery",
    )
    seq = latest[0]
    logged_in = db.execute(
        """SELECT EXISTS(SELECT 1 FROM audit_log WHERE seq>? AND action='auth.login' AND user=?)
        AND EXISTS(SELECT 1 FROM login_sessions WHERE user=? AND revoked IS NULL AND expires>unixepoch()
        AND space IS NULL AND auth_time>=unixepoch()-300 AND created>=(
        SELECT created FROM recovery_checkpoint WHERE seq=?))""",
        (seq, owner, owner, seq),
    ).fetchone()[0]
    require(
        bool(logged_in),
        "A fresh verified owner sign-in on the quarantined Hub is required",
    )
    untouched = db.execute("""SELECT
        (SELECT count(*) FROM space_members)=1
        AND NOT EXISTS(SELECT 1 FROM project_members)
        AND NOT EXISTS(SELECT 1 FROM im_members WHERE active)
        AND NOT EXISTS(SELECT 1 FROM project_resources WHERE enabled)
        AND NOT EXISTS(SELECT 1 FROM channel_connections WHERE active)
        AND NOT EXISTS(SELECT 1 FROM invitations WHERE NOT revoked)
        AND NOT EXISTS(SELECT 1 FROM team_tasks WHERE state IN ('running','queued','stopping','waiting'))""").fetchone()[
        0
    ]
    require(bool(untouched), "Unexpected grants or work during quarantine")
    return seq


def reauthorize(
    source: Path, target: Path, owner_file: Path, review_file: Path
) -> dict:
    """Publish only explicitly approved original-owner grants into a fresh copy."""
    owner = read_object(owner_file)
    review = read_object(review_file)
    require(
        set(review) == {"checkpoint", "projects", "rooms", "reconciled"}
        and type(review["checkpoint"]) is int
        and isinstance(review["projects"], list)
        and isinstance(review["rooms"], dict)
        and isinstance(review["reconciled"], list),
        "Expected checkpoint, projects, rooms and reconciled",
    )
    stage = new_directory(target) / ".review.sqlite"
    with clone(private(source, directory=True) / DATABASE, stage) as db:
        uid = owner_id(db, owner)
        seq = confirm_relogin(db, uid)
        require(review["checkpoint"] == seq, "Wrong review checkpoint")
        for item in review["reconciled"]:
            require(
                isinstance(item, dict)
                and set(item) == {"kind", "id", "outcome"}
                and isinstance(item["id"], str)
                and bool(item["id"])
                and item["kind"] in ("task", "delivery")
                and item["outcome"] in ("confirmed", "not_applied", "unresolved"),
                "Invalid manual reconciliation",
            )
            changed = db.execute(
                """UPDATE recovery_items SET decision=? WHERE checkpoint=? AND kind=?
                AND object_id=? AND decision IS NULL""",
                (item["outcome"], seq, item["kind"], item["id"]),
            ).rowcount
            require(changed == 1, "Unknown or duplicate reconciliation")
        for project in review["projects"]:
            require(isinstance(project, str), "Invalid project")
            changed = db.execute(
                """INSERT INTO project_members(project,user,role)
                SELECT p.id,?,'owner' FROM recovery_items r JOIN projects p ON p.id=r.object_id
                WHERE r.checkpoint=? AND r.kind='project' AND r.previous='owner'
                AND r.subject=? AND p.space='default' AND p.id=?""",
                (uid, seq, uid, project),
            ).rowcount
            require(
                changed == 1, "Project is not a previously owned default-space project"
            )
            db.execute(
                """UPDATE recovery_items SET decision='owner' WHERE checkpoint=?
                AND kind='project' AND object_id=? AND subject=?""",
                (seq, project, uid),
            )
        for room, visible in review["rooms"].items():
            require(
                type(visible) is int and 1 <= visible < 2**63,
                "Expected an explicit history starting position",
            )
            changed = db.execute(
                """UPDATE im_rooms SET closed=0,version=version+1 WHERE id=? AND space='default'
                AND owner=? AND kind='group' AND closed AND seq+1>=?
                AND (project IS NULL OR EXISTS(SELECT 1 FROM project_members p WHERE p.project=im_rooms.project AND p.user=?))
                AND EXISTS(SELECT 1 FROM recovery_items r WHERE r.checkpoint=? AND r.kind='room' AND r.object_id=im_rooms.id
                AND r.subject=? AND r.previous='owner' AND r.visible_from<=?)""",
                (room, uid, visible, uid, seq, uid, visible),
            ).rowcount
            require(changed == 1, "Room or history grant exceeds former owner rights")
            db.execute(
                """UPDATE im_members SET active=1,last_read=?-1,visible_from=?
                WHERE room=? AND kind='user' AND member=?""",
                (visible, visible, room, uid),
            )
            db.execute(
                """UPDATE recovery_items SET decision='owner' WHERE checkpoint=?
                AND kind='room' AND object_id=? AND subject=?""",
                (seq, room, uid),
            )
        db.execute(
            "UPDATE recovery_checkpoint SET authorized=unixepoch() WHERE seq=?", (seq,)
        )
        db.execute(
            "UPDATE login_sessions SET revoked=coalesce(revoked,unixepoch()),expires=0"
        )
        db.execute(
            "INSERT INTO audit_log(space,user,action,target) VALUES('default',?,'recovery.reauthorize',?)",
            (uid, str(seq)),
        )
        report = {
            "checkpoint": seq,
            "projects": len(review["projects"]),
            "rooms": len(review["rooms"]),
            "review": review_counts(db, seq),
        }
    publish_db(stage)
    return report


def cli() -> int:
    parser = argparse.ArgumentParser(
        description="Offline private FunFleet team backup and staged recovery"
    )
    actions = parser.add_subparsers(dest="action", required=True)
    for action in ["init-key", "backup", "verify", "restore", "inspect", "reauthorize"]:
        command = actions.add_parser(action)
        if action != "init-key":
            command.add_argument("source", type=Path)
        if action in {"backup", "restore", "reauthorize"}:
            command.add_argument("target", type=Path)
        if action in {"init-key", "backup", "verify", "restore"}:
            command.add_argument("--key-file", type=Path, required=True)
        if action in {"restore", "reauthorize"}:
            command.add_argument("--owner-file", type=Path, required=True)
        if action == "reauthorize":
            command.add_argument("--review-file", type=Path, required=True)
        if action == "inspect":
            command.add_argument("--inventory-file", type=Path)
    args = vars(parser.parse_args())
    actions_by_name = {
        "init-key": init_key,
        "backup": backup,
        "verify": verify,
        "restore": restore,
        "inspect": inspect,
        "reauthorize": reauthorize,
    }
    command = actions_by_name[args.pop("action")]
    started = time.monotonic()
    try:
        result = command(**args)
    except Refused as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (
        OSError,
        sqlite3.Error,
        TypeError,
        ValueError,
        OverflowError,
        RecursionError,
    ) as exc:
        print(
            f"Recovery aborted ({type(exc).__name__}). Check isolation, inputs and disk space.",
            file=sys.stderr,
        )
        return 2
    print(
        json.dumps(
            {"seconds": round(time.monotonic() - started, 3), "result": result},
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(cli())
