"""Only export owned versioned Markdown, never authentication, execution or memory state."""

import hashlib
import json

from team_im import AGENTS, MEMORIES, ROLES, SKILLS, asset_action, key


def run(suite):
    alice, bob = suite.alice, suite.bob
    old = suite.login("alice", problem="old")
    note = key()
    for kind in [ROLES, AGENTS]:
        draft = {
            "name": "老王",
            "persona": "架构评审",
            "rules": "列出验证依据",
            "scope": "space",
        }
        if kind == AGENTS:
            draft.update(model="codex-test", avatar="A")
        obj = alice.call("POST", kind, draft)
        path = kind + "/" + obj["id"]
        if kind == AGENTS:
            alice.call(
                "POST", MEMORIES, {"scope": "user", "agent_id": obj["id"], "text": note}
            )
        version = {"version": obj["version"]}
        old.call("POST", path + "/export", version, 403)
        bob.call("POST", path + "/export", version, 403)
        alice.call("POST", path + "/export", {"version": 1000}, 404)
        export = alice.call("POST", path + "/export", version)
        assert set(export) == {"id", "version", "files"}
        assert {f["path"]: f["content"] for f in export["files"]} == {
            "IDENTITY.md": draft["name"],
            "SOUL.md": draft["persona"],
            "AGENTS.md": draft["rules"],
        }
        assert note not in json.dumps(export) and "codex-test" not in json.dumps(export)
        update = alice.call("PATCH", path, dict(version, rules="Updated"))
        assert alice.call("POST", path + "/export", version) == export
        assert (
            alice.call("POST", path + "/export", {"version": update["version"]})
            != export
        )
    private = alice.call(
        "POST", AGENTS, {"name": "Private template", "rules": "password: " + key()}
    )
    blocked = AGENTS + "/" + private["id"]
    bob.call("POST", blocked + "/export", {"version": 1}, 404)
    alice.call("POST", blocked + "/export", {"version": 1}, 403)
    alice.call("PATCH", blocked, {"version": 1, "scope": "space", "rules": "Public"})
    alice.call("POST", blocked + "/export", {"version": 1}, 404)
    skill = alice.call(
        "POST",
        SKILLS,
        {
            "name": "Docs",
            "content": "[Guide](refs/guide.md)",
            "source": "local",
            "files": [{"path": "refs/guide.md", "content": "分项目审阅"}],
            "scope": "space",
        },
    )
    asset_action(alice, SKILLS, skill, "publish")
    item = SKILLS + "/" + skill["id"]
    listing = alice.call("GET", item + "/versions")["versions"][0]
    assert "files" not in listing
    result = alice.call("POST", item + "/export", {"version": skill["version"]})
    assert [x["path"] for x in result["files"]] == ["SKILL.md", "refs/guide.md"]
    assert [
        {
            "path": f["path"],
            "bytes": len(f["content"].encode()),
            "sha256": hashlib.sha256(f["content"].encode()).hexdigest(),
        }
        for f in result["files"]
    ] == listing["file_manifest"]
    log = alice.call("GET", "/api/v2/audit")["events"]
    assert any(
        e["action"] == "asset.export" and e["target"] == skill["id"] + "/1" for e in log
    )
    assert note not in json.dumps(log) and "分项目审阅" not in json.dumps(
        log, ensure_ascii=False
    )
    print(
        "4A01–03 owned Markdown, per-file hashes, scope, private memory and audit verified",
        flush=True,
    )
