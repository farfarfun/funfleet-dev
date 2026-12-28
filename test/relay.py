"""只在回环接口验证隧道进程管理，不向公网发送请求。"""

import json
import os
import secrets
import subprocess
import tempfile
import time
from pathlib import Path

binary = Path("target/debug/funfleet").resolve()
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    env = {
        "PATH": tmp,
        "FUNFLEET_TOKEN": secrets.token_hex(32),
        "FUNFLEET_RUNNERS": json.dumps({"node": secrets.token_hex(32)}),
        "FUNFLEET_TUNNEL": "fixture",
    }
    (root/"validator").symlink_to(Path(os.environ["RUNNER_TEMP"])/"cloudflared")
    mock = root / "cloudflared"
    mock.write_text("""#!/usr/bin/python3
import os, sys, pathlib, urllib.request
assert all(not key.startswith("FUNFLEET_") for key in os.environ)
args=sys.argv[1:]
if args[1]=="--config":
    assert args[2]==str(pathlib.Path("local tunnel.yml").resolve())
    if args[3:]==["ingress","validate"]:
        os.execv("./validator",["cloudflared",*args])
    args=args[:1]+args[3:]
assert args==["tunnel", "--protocol", "http2", "run", "fixture"]
with urllib.request.urlopen("http://127.0.0.1:7310/health", timeout=5) as response:
    assert response.status == 200
pathlib.Path("ready").write_text(str(os.getpid()))
import time
time.sleep(15)
""")
    mock.chmod(0o700)
    bad = subprocess.run(
        [binary, "hub", "--relay"],
        env=dict(env, FUNFLEET_TUNNEL="--invalid"),
        cwd=tmp,
        timeout=10,
    )
    assert bad.returncode != 0 and not (root / "ready").exists()
    hub = subprocess.Popen([binary, "hub", "--no-relay", "--relay"], cwd=tmp, env=env)
    try:
        for _ in range(100):
            assert hub.poll() is None
            if (root / "ready").is_file():
                break
            time.sleep(0.1)
        child = int((root / "ready").read_text())
    finally:
        hub.terminate()
        hub.wait(timeout=5)
    assert hub.returncode == 0
    assert not Path(f"/proc/{child}").exists()

    config=root/"local tunnel.yml"
    config.write_text("ingress:\n  - hostname: hub.example\n    service: http://127.0.0.1:7310\n")
    (root/"ready").unlink()
    for path in (config.name,str(config),str(root/"missing")):
        failed=subprocess.run([binary,"hub","--relay"],cwd=tmp,
            env=dict(env,FUNFLEET_TUNNEL_CONFIG=path),timeout=15)
        assert failed.returncode and not (root/"ready").exists()
    config.write_text(config.read_text()+"  - service: http_status:404\n")
    hub=subprocess.Popen([binary,"hub","--relay"],cwd=tmp,
        env=dict(env,FUNFLEET_TUNNEL_CONFIG=str(config)))
    try:
        for _ in range(120):
            assert hub.poll() is None
            if (root/"ready").is_file():
                break
            time.sleep(0.1)
        assert (root/"ready").is_file()
    finally:
        hub.terminate()
        hub.wait(timeout=5)
