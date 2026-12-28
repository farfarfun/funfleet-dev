"""Exercise a packaged native Hub on the platform that built it."""
import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

binary = Path(sys.argv[1]).resolve()
assert "runner start" in subprocess.check_output([binary, "--help"], text=True)
with tempfile.TemporaryDirectory() as root:
    env = dict(os.environ, FUNFLEET_TOKEN=secrets.token_hex(32),
               FUNFLEET_RUNNERS=json.dumps({"desktop": secrets.token_hex(32)}))
    hub = subprocess.Popen([binary, "hub"], cwd=root, env=env)
    try:
        for _ in range(50):
            assert hub.poll() is None
            try:
                with urllib.request.urlopen("http://127.0.0.1:7310/health", timeout=2) as result:
                    assert json.load(result)["status"] == "ok"
                    break
            except urllib.error.URLError:
                time.sleep(0.2)
        else:
            raise AssertionError("Hub did not become ready")
        data = subprocess.check_output([binary, "ping-peer", "--list"], env=env, timeout=10)
        assert json.loads(data) == []
    finally:
        hub.terminate()
        hub.wait(timeout=10)
