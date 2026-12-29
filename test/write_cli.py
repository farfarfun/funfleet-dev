"""使用已安装的 CLI 和隔离 Runner 验证单文件授权，只在 Actions 调用。"""

import json
import subprocess
import time
import uuid
from pathlib import Path

from release_https import Endpoint


def verify_write_cli(binary: Path, owner: str, sid: str, tls: Endpoint | None = None) -> list[dict]:
    env = {"FUNFLEET_TOKEN": owner}
    prompt = "correct the answer from stdin"
    request = ("request", sid, "test.py", "--model", "gpt-5.4")

    def run(*args: str, body: str = "", code: int = 0, peer: bool = False) -> dict:
        credentials = {**env, "FUNFLEET_PEER_TOKEN": "peer-fixture"} if peer else env
        result = subprocess.run(
            [binary, "codex", "write", *args],
            env=credentials,
            input=body,
            capture_output=True,
            check=False,
            text=True,
            timeout=15,
        )
        assert result.returncode == code, (args[0], result.returncode, code)
        assert owner not in result.stdout + result.stderr and prompt not in result.stderr
        if code:
            assert not result.stdout
            return {}
        return json.loads(result.stdout)

    if tls:
        env["FUNFLEET_URL"] = tls.url
        run("list", sid, code=4)
        env["FUNFLEET_CA_CERT"] = str(tls.ca)

    run(*request, "--confirm", body=prompt, code=2)
    run(*request, body=" ", code=2)
    run(*request, body=prompt, peer=True, code=2)
    run("list", sid, peer=True, code=2)
    key = str(uuid.uuid4())
    pending = run(*request, "--id", key, body=prompt)
    assert pending["id"] == key and pending["state"] == "requested" and pending["dirty"] is True
    assert pending["scope"]["thread"] == sid and pending["scope"]["prompt"] == prompt
    assert run(*request, "--id", key, body=prompt) == pending
    run(*request, "--id", key, body="changed instruction", code=3)
    reviewed = json.dumps(pending)
    approve = ("approve", key, "--confirm")
    run("approve", key, body=reviewed, code=2)
    run(*approve, "--confirm", body=reviewed, code=2)
    run(*approve, body=reviewed, peer=True, code=2)
    run(*approve, body='{"id":"duplicate",' + reviewed[1:], code=2)
    run(*approve, body=" " * 131072 + reviewed, code=2)
    invalid: list[tuple[dict, int]] = [
        ({"id": str(uuid.uuid4())}, 2),
        ({"unknown": prompt}, 2),
        ({"scope": {**pending["scope"], "extra": prompt}}, 2),
        ({"generation": pending["generation"] + 1}, 3),
        ({"scope": {**pending["scope"], "prompt": "different"}}, 3),
    ]
    for patch, code in invalid:
        run(*approve, body=json.dumps({**pending, **patch}), code=code)
    assert run("get", key)["state"] == "requested"
    run("stop", key, str(pending["generation"] + 1), code=3)
    stopped = run("stop", key, str(pending["generation"]))
    assert stopped["state"] == "cancelled"
    run(*approve, body=reviewed, code=3)
    tasks = [stopped]
    for action, expected in (("discard", "discarded"), ("keep", "kept")):
        pending = run(*request, body=prompt)
        key, generation = pending["id"], str(pending["generation"])
        for _ in range(2):
            approved = run("approve", key, "--confirm", body=json.dumps(pending))
            assert approved["id"] == key and approved["generation"] == pending["generation"]
        deadline = time.monotonic() + 80
        while time.monotonic() < deadline:
            status = run("get", key)["state"]
            if status == "review":
                break
            assert status in ("approved", "claimed", "running"), status
            time.sleep(0.3)
        else:
            raise TimeoutError("CLI did not reach review")
        result = run("diff", key)
        assert result["copyId"] == key and result["path"] == "test.py" and not result["drift"]
        assert "-answer = 41" in result["diff"] and "+answer = 42" in result["diff"]
        run(action, key, generation, "--extra", code=2)
        run(action, key, str(pending["generation"] + 1), code=3)
        resolved = run(action, key, generation)
        assert resolved["state"] == expected and run(action, key, generation) == resolved
        tasks.append(resolved)
    history = run("list", sid)["tasks"]
    assert history[:3] == list(reversed(tasks))
    print("CLI write scope, confirmation, retries, stop, diff and copy decisions passed", flush=True)
    return tasks
