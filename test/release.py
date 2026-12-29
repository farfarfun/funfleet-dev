"""仅在 Actions 以同一份已下载的构件演练安装、恢复与回退。"""

import base64
import hashlib
import http.client
import json
import os
import secrets
import shutil
import sqlite3
import ssl
import subprocess
import sys
import threading
import time
import uuid
from contextlib import closing, contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

from codex_tools import peer_call
from release_https import Endpoint, temporary_https

FLEET = "/api/v1/fleet"
POLL = "/api/v1/poll"
CHECK_IN = {"agents": ["codex"], "busy": False}
SAMPLE = b"release-only-attachment"


class Loopback(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_POST(self):
        payload = self.rfile.read(int(self.headers["Content-Length"]))
        if self.path != "/v1/responses" or b"release-only" not in payload:
            self.send_error(400)
            return
        if b"release-only follow up" in payload:
            assert b"release-only first" in payload and b"loopback-ok" in payload
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()

        def emit(event: str, **data):
            packet = json.dumps({"type": event, **data})
            self.wfile.write(f"event: {event}\ndata: {packet}\n\n".encode())

        item = {
            "type": "message",
            "role": "assistant",
            "id": "msg_1",
            "content": [{"type": "output_text", "text": "loopback-ok", "annotations": []}],
        }
        if b"release-only peer check" in payload:
            request = json.loads(payload)
            results = [i for i in request["input"] if i.get("type") == "function_call_output"
                       and i.get("call_id") == "call_peer"]
            if not results:
                item = peer_call(request, "list_peers", {"includeInactive": True})
            elif "sessions" not in str(results) or "caller" not in str(results):
                raise AssertionError("MCP did not reach the HTTPS Hub")
        response = {"id": "resp_1", "object": "response", "status": "in_progress"}
        emit("response.created", response=response)
        emit("response.output_item.done", output_index=0, item=item)
        emit(
            "response.completed",
            response={
                **response,
                "status": "completed",
                "output": [item],
                "usage": {"input_tokens": 10, "output_tokens": 1, "total_tokens": 11},
            },
        )


class Site:
    def __init__(self, tls: Endpoint):
        self.tls = tls
        self.context = ssl.create_default_context(cafile=str(tls.ca))

    def request(
        self,
        path,
        token=None,
        data=None,
        *,
        status=200,
        source="127.0.0.1",
        headers=None,
        raw=False,
    ):
        fields = {"Content-Type": "application/json", **(headers or {})}
        if token:
            fields["Authorization"] = "Bearer " + token
        with closing(
            http.client.HTTPSConnection(
                "funfleet.test",
                8443,
                source_address=(source, 0),
                timeout=10,
                context=self.context,
            )
        ) as connection:
            body = json.dumps(data) if data is not None else None
            connection.request("POST" if body else "GET", path, body, fields)
            response = connection.getresponse()
            assert response.status == status, (
                path.partition("?")[0],
                response.status,
                status,
            )
            payload = response.read()
            return payload if raw or status != 200 or not payload else json.loads(payload)

    def sse(self, owner: str, node: str) -> None:
        def read_event(response):
            identity = response.readline().strip()
            assert identity.startswith(b"id: ")
            assert response.readline().strip() == b"data: refresh"
            assert response.readline() in (b"\r\n", b"\n")
            return identity[4:].decode()

        headers = {"Authorization": "Bearer " + owner}
        event = ""
        for replay in [False, True]:
            with closing(
                http.client.HTTPSConnection("funfleet.test", 8443, context=self.context, timeout=5)
            ) as connection:
                connection.request("GET", "/api/v1/events", headers=headers)
                stream = connection.getresponse()
                assert stream.status == 200 and "text/event-stream" in stream.getheader("Content-Type", "")
                if replay:
                    assert read_event(stream) == event
                    break
                headers["Last-Event-ID"] = read_event(stream)
                start = time.monotonic()
                self.request(POLL, node, CHECK_IN)
                event = read_event(stream)
                assert event != headers["Last-Event-ID"]
                print(
                    f"SSE refresh through TLS in {time.monotonic() - start:.3f}s",
                    flush=True,
                )

    def web(self, home: Path) -> None:
        for name in ("index.html", "main.dart.js"):
            assert self.request("/" + name, raw=True) == (home / "web" / name).read_bytes()


@contextmanager
def service(home: Path, args: list, env: dict, log: Path):
    with (
        log.open("ab") as stream,
        subprocess.Popen(
            [home / "current/funfleet", *args],
            cwd=home,
            stdout=stream,
            stderr=stream,
            env={"FUNFLEET_CODEX_ONLY": "1", **env},
        ) as process,
    ):
        try:
            yield process
        finally:
            process.terminate()
            process.wait(timeout=8)


@contextmanager
def hub(home: Path, site: Site, owner: str, node: str, *, writes: bool = False):
    env = {"FUNFLEET_TOKEN": owner, "FUNFLEET_RUNNERS": json.dumps({"alpha": node})}
    if writes:
        env["FUNFLEET_WRITES"] = "1"
    with service(home, ["hub"], env, home / "hub.log") as process:
        for _ in range(100):
            assert process.poll() is None, "Hub exited"
            try:
                with closing(http.client.HTTPConnection("127.0.0.1", 7310, timeout=3)) as connection:
                    connection.request("GET", "/health")
                    if connection.getresponse().status == 200:
                        break
            except ConnectionRefusedError:
                time.sleep(0.1)
        health = site.request("/health")
        assert health["status"] == "ok" and health["protocolVersion"] == 1
        assert health["capabilities"] == {}
        site.web(home)
        yield uuid.UUID(health["hubId"])


@contextmanager
def runner(
    home: Path,
    site: Site,
    machine: Path,
    model: int,
    owner: str,
    node: str,
    *,
    writes=False,
):
    machine.mkdir()
    project = machine / "repo"
    subprocess.run(["git", "init", "-q", project], check=True)
    (project / "sample.py").write_text("answer = 41\n")
    subprocess.run(["git", "add", "."], check=True, cwd=project)
    subprocess.run(
        [
            "git",
            "-c",
            "user.name=CI",
            "-c",
            "user.email=ci@example.org",
            "commit",
            "-qm",
            "initial",
        ],
        check=True,
        cwd=project,
    )
    url = f"http://127.0.0.1:{model}/v1"
    codex = machine / ".codex"
    codex.mkdir()
    (codex / "config.toml").write_text(f'''model_provider = "fixture"
model = "gpt-5.4"
[model_providers.fixture]
name = "fixture"
base_url = "{url}"
wire_api = "responses"
request_max_retries = 0
stream_max_retries = 0
''')
    env = {
        "FUNFLEET_RUNNER_TOKEN": node,
        "FUNFLEET_URL": site.tls.url,
        "FUNFLEET_PROJECT": "1",
        "FUNFLEET_PEERS": "1",
        "HOME": str(machine),
        "PATH": os.environ["PATH"],
        "CODEX_HOME": str(codex),
    }

    def doctor():
        return json.loads(
            subprocess.check_output([home / "current/funfleet", "doctor"], cwd=machine, env=env, timeout=30)
        )

    assert not doctor()["hubHealthy"], "untrusted issuer accepted"
    env["FUNFLEET_CA_CERT"] = str(site.tls.ca)
    diagnosis = doctor()
    assert diagnosis["hubHealthy"] and diagnosis["runnerAuthenticated"]
    assert diagnosis["os"] == "linux" and diagnosis["arch"] == "x86_64"
    if writes:
        copies = machine / "copies"
        copies.mkdir(mode=0o700)
        env.update(
            FUNFLEET_WRITES="1",
            FUNFLEET_WRITE_ROOT=str(copies),
            FUNFLEET_WRITE_IMAGE=os.environ["FUNFLEET_TEST_IMAGE"],
            FUNFLEET_WRITE_MODEL_URL=url + "/responses",
            FUNFLEET_WRITE_MODEL_KEY=secrets.token_hex(32),
        )
    with service(home, ["runner", "start-sync", project], env, machine / "runner.log") as process:
        for _ in range(300):
            assert process.poll() is None, "Runner exited"
            machines = site.request(FLEET, owner)["machines"]
            if machines and machines[0]["project"]:
                assert machines[0]["agents"] == ["codex"]
                assert machines[0]["writeIsolation"] == int(writes)
                break
            time.sleep(0.2)
        else:
            raise TimeoutError("No Runner registered via HTTPS")
        yield codex


def turn(site: Site, owner: str, thread: str | None = None, *, prompt="release-only") -> dict:
    task: dict = {
        "id": str(uuid.uuid4()),
        "agent": "codex",
        "machine": "alpha",
        "prompt": prompt,
    }
    if thread:
        task["thread"] = thread
    else:
        task["files"] = [
            {
                "name": "sample.txt",
                "mime": "text/plain",
                "data": base64.b64encode(SAMPLE).decode(),
            }
        ]
    site.request("/api/v1/sessions", owner, task)
    for _ in range(300):
        row = site.request(FLEET + "?thread=" + (thread or task["id"]), owner)["messages"][0]
        if row["id"] == task["id"] and row["state"] not in ("queued", "running"):
            return row
        time.sleep(0.2)
    raise TimeoutError("Loopback Codex did not finish")


def cli_turns(home: Path, site: Site, owner: str, node: str) -> None:
    env = dict(FUNFLEET_URL=site.tls.url, FUNFLEET_CA_CERT=str(site.tls.ca),
               FUNFLEET_TOKEN=owner, FUNFLEET_RUNNER_TOKEN=node)
    thread = None
    for args, prompt in [(["--dir", "default"], "release-only first"),
                         (["resume", "--last"], "release-only follow up")]:
        result = subprocess.check_output(
            [home / "current/funfleet", "codex", *args, "--prompt", prompt, "--json"],
            env=env, stdin=subprocess.DEVNULL, timeout=15,
        )
        receipt = json.loads(result)
        thread = thread or receipt["thread"]
        assert receipt["thread"] == thread
        for _ in range(300):
            row = site.request(FLEET + "?thread=" + thread, owner)["messages"][0]
            if row["id"] == receipt["id"] and row["state"] not in ("queued", "running"):
                assert row["state"] == "done" and row["output"] == "loopback-ok"
                break
            time.sleep(0.2)
        else:
            raise TimeoutError("Installed CLI did not finish its HTTPS turn")
    print("Installed CLI started and resumed the same TLS session with its context", flush=True)


def install(bundle: Path, home: Path, sha: str, *, reject=False):
    result = subprocess.run(
        [sys.executable, "-B", "scripts/release_install.py", bundle, sha],
        env={**os.environ, "FUNFLEET_HOME": str(home)},
        stderr=subprocess.PIPE if reject else None,
        check=not reject,
    )
    if reject:
        assert result.returncode != 0 and b"ValueError" in result.stderr


def backup(source: Path, target: Path) -> str:
    with (
        closing(sqlite3.connect(f"{source.as_uri()}?mode=ro", uri=True)) as db,
        closing(sqlite3.connect(target)) as saved,
    ):
        db.backup(saved)
        assert saved.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert not saved.execute("PRAGMA foreign_key_check").fetchall()
        assert not target.stat().st_mode & 0o077
        return hashlib.sha256(target.read_bytes()).hexdigest()


def switch(home: Path, version: Path) -> None:
    assert str(version).isdecimal() and (home / version / "funfleet").is_file()
    link = home / ".switch"
    link.symlink_to(version)
    link.replace(home / "current")


def verify_hub_port(home: Path, owner: str, node: str) -> None:
    env = {"FUNFLEET_TOKEN": owner, "FUNFLEET_RUNNERS": json.dumps({"local": node})}
    for value in ("", "0", "65536", "-1", "+8820", "0.0.0.0:8820"):
        result = subprocess.run(
            [home / "current/funfleet", "hub"], cwd=home, timeout=5,
            env={**env, "FUNFLEET_PORT": value}, capture_output=True,
        )
        assert result.returncode != 0 and b"FUNFLEET_PORT" in result.stderr
        assert not (home / "funfleet.sqlite").exists()
    with service(home, ["hub"], {**env, "FUNFLEET_PORT": "8820"}, home / "hub.log") as process:
        for _ in range(100):
            assert process.poll() is None, "Hub exited on port 8820"
            try:
                with closing(http.client.HTTPConnection("127.0.0.1", 8820, timeout=3)) as connection:
                    connection.request("GET", "/health")
                    assert json.load(connection.getresponse())["status"] == "ok"
                    connection.request("GET", "/")
                    assert connection.getresponse().read() == (home / "web/index.html").read_bytes()
                    connection.request("GET", FLEET)
                    assert connection.getresponse().status == 401
                    break
            except ConnectionRefusedError:
                time.sleep(0.1)
        else:
            raise AssertionError("Hub not ready on port 8820")
        sockets = [row.split()[1] for row in Path("/proc/net/tcp").read_text().splitlines()[1:]
                   if row.split()[3] == "0A" and row.split()[1].endswith(f":{8820:04X}")]
        assert sockets == [f"0100007F:{8820:04X}"], sockets
    print("Hub 127.0.0.1:8820, Web, authentication and invalid ports passed", flush=True)


def verify(temp: Path, port: int) -> None:
    downloads = Path(os.environ["RUNNER_TEMP"])
    candidate = downloads / "candidate"
    sha = os.environ["GITHUB_SHA"]
    meta = json.loads((candidate / "artifacts.json").read_text())
    assert meta["workspace"] == sha and meta["run"] == int(os.environ["GITHUB_RUN_ID"])
    assert meta["flutter"] == "3.50.4" and len(meta["components"]) == 5
    image = os.environ["FUNFLEET_TEST_IMAGE"]
    inspected, = json.loads(subprocess.check_output(["docker", "image", "inspect", image]))
    assert inspected["Id"] == image and inspected["RootFS"]["Layers"] == meta["layers"]
    assert meta["layers"] and inspected["Config"]["User"] == "65534:65534"
    assert (
        subprocess.check_output(["codex", "--version"], text=True).split()[-1] == meta["codex"] == "0.154.0"
    )
    fresh = Path(os.environ["FUNFLEET_HOME"])
    assert (fresh / "current").readlink() == Path(meta["version"])
    assert "runner start" in subprocess.check_output([fresh / "current/funfleet", "--help"], text=True)
    owner, node, new_owner, new_node, query_marker = (secrets.token_hex(32) for _ in range(5))
    verify_hub_port(fresh, owner, node)
    with temporary_https(temp / "entry", fresh / "web") as tls:
        site = Site(tls)
        with hub(fresh, site, owner, node):
            site.request(
                "/health",
                source="127.0.0.2",
                headers={"X-Forwarded-For": "127.0.0.1"},
                status=403,
            )
            site.request("/", headers={"Host": "different.test"}, status=421)
            site.request("/health?marker=" + query_marker)
            site.request(FLEET, status=401)
            site.request("/api/auth", data={"accessToken": node}, status=401)
            jwt = site.request("/api/auth", data={"accessToken": owner})["token"]
            assert site.request(FLEET, jwt)["owner"]
            site.sse(jwt, node)
            with runner(fresh, site, temp / "clean", port, owner, node):
                assert site.request("/api/v1/runner", node)["status"]["online"]
                peer = turn(site, owner, prompt="release-only peer check")
                assert (peer["state"], peer["output"]) == ("done", "loopback-ok")
                assert any("list_peers" in tool["title"] for tool in peer["tools"])
                print("Codex MCP list_peers verified through the private CA", flush=True)
                cli_turns(fresh, site, owner, node)
        print(
            "001/002/007/008/117 clean installation, TLS, ACL, login, SSE replay and registration passed",
            flush=True,
        )

    home = temp / "upgraded"
    install(downloads / "baseline", home, os.environ["BASELINE"])
    previous = (home / "current").readlink()
    db = home / "funfleet.sqlite"
    with temporary_https(temp / "recovery", home / "web") as renewed:
        try:
            site.request("/health")
            raise AssertionError("Old CA accepted replacement server")
        except ssl.SSLCertVerificationError:
            pass
        site = Site(renewed)
        with hub(home, site, owner, node) as identity:
            site.request(POLL, node, CHECK_IN)
            legacy = site.request(
                "/api/machines/alpha/spawn",
                owner,
                {"agent": "codex", "directory": "default"},
            )["sessionId"]
            notes = f"/api/sessions/{legacy}/scratchlist"
            draft = {
                "filename": "draft.txt",
                "mimeType": "text/plain",
                "content": base64.b64encode(SAMPLE).decode(),
            }
            file = site.request(notes + "/upload", owner, draft)["attachment"]
            site.request(
                notes,
                owner,
                {"entryId": "draft", "createdAt": 12345, "attachments": [file]},
                status=201,
            )
            attachment = notes + "/attachments/" + file["id"]
            assert site.request(attachment, owner, raw=True) == SAMPLE
        backup(db, temp / "before-upgrade.sqlite")
        install(candidate, home, "0" * 40, reject=True)
        damaged = temp / "damaged"
        shutil.copytree(candidate, damaged)
        with (damaged / "funfleet-web.zip").open("ab") as archive:
            archive.write(b"changed")
        install(damaged, home, sha, reject=True)
        assert (home / "current").readlink() == previous
        install(candidate, home, sha)
        version = (home / "current").readlink()
        assert version == Path(meta["version"]) and version != previous
        assert (home / previous / "funfleet").read_bytes() != (home / "current/funfleet").read_bytes()
        with hub(home, site, owner, node, writes=True) as upgraded:
            assert upgraded == identity
            assert site.request(attachment, owner, raw=True) == SAMPLE
            old_jwt = site.request("/api/auth", data={"accessToken": owner})["token"]
            with runner(home, site, temp / "machine", port, owner, node, writes=True) as codex:
                first = turn(site, owner)
                assert (first["state"], first["output"]) == ("done", "loopback-ok")
                thread = first["id"]
                spec = {
                    "thread": thread,
                    "path": "sample.py",
                    "prompt": "test release",
                    "model": "gpt-5.4",
                }
                scope = site.request("/api/v2/writes/prepare", owner, spec)["scope"]
                item = site.request("/api/v2/writes", owner, {"id": str(uuid.uuid4()), "scope": scope})
                task_url = "/api/v2/writes/" + item["id"]
                cancelled = site.request(task_url + "/stop", owner, {"generation": item["generation"]})
                assert cancelled["state"] == "cancelled"
            assert any((codex / "sessions").rglob("*.jsonl"))
        print(
            "Upgrade from 1A10 preserved the Hub and attachment, rejected wrong SHA and damaged Web",
            flush=True,
        )

        saved = temp / "snapshot.sqlite"
        start = time.monotonic()
        checksum = backup(db, saved)
        print(
            f"SQLite backup {saved.stat().st_size} bytes in {time.monotonic() - start:.3f}s",
            flush=True,
        )
        quarantine = temp / "quarantine"
        quarantine.mkdir()
        for path in home.glob("funfleet.sqlite*"):
            path.rename(quarantine / path.name)
        start = time.monotonic()
        shutil.copyfile(saved, db)
        assert hashlib.sha256(db.read_bytes()).hexdigest() == checksum
        with closing(sqlite3.connect(db)) as restored:
            files, native = restored.execute(
                "SELECT files,native FROM sessions WHERE id=?", (thread,)
            ).fetchone()
            assert native and base64.b64decode(json.loads(files)[0]["data"]) == SAMPLE
            assert restored.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        with hub(home, site, new_owner, new_node) as after:
            assert after == identity
            for expired in [owner, old_jwt]:
                site.request(FLEET, expired, status=401)
            site.request("/api/auth", data={"accessToken": owner}, status=401)
            site.request(POLL, node, CHECK_IN, status=401)
            current_jwt = site.request("/api/auth", data={"accessToken": new_owner})["token"]
            history = FLEET + "?thread=" + thread
            assert site.request(history, current_jwt)["messages"][0]["output"] == "loopback-ok"
            assert site.request(attachment, new_owner, raw=True) == SAMPLE
            assert site.request(task_url, new_owner) == cancelled
            elapsed = time.monotonic() - start
            print(
                f"Restored Hub, sessions, both attachments and write state in {elapsed:.3f}s; old credentials rejected",
                flush=True,
            )
            with runner(home, site, temp / "replacement", port, new_owner, new_node) as empty:
                assert not list((empty / "sessions").rglob("*.jsonl"))
                failed = turn(site, new_owner, thread)
                assert failed["state"] == "failed"
                assert any(
                    word in failed["output"].lower()
                    for word in (
                        "did not resume",
                        "no rollout",
                        "not found",
                        "no saved session",
                    )
                )
                assert "loopback-ok" not in failed["output"]
            expected = site.request(history, new_owner)["messages"]
            assert len(expected) == 2 and expected[-1]["output"] == "loopback-ok"

        backup(db, temp / "before-rollback.sqlite")
        switch(home, previous)
        with hub(home, site, new_owner, new_node) as rollback:
            assert rollback == identity
            assert site.request(attachment, new_owner, raw=True) == SAMPLE
            assert site.request(history, new_owner)["messages"] == expected
        switch(home, version)
        with hub(home, site, new_owner, new_node) as final:
            assert final == identity and site.request(task_url, new_owner) == cancelled
            assert site.request(history, new_owner)["messages"] == expected
            assert site.request(attachment, new_owner, raw=True) == SAMPLE

    secrets_used = [
        owner,
        node,
        new_owner,
        new_node,
        jwt,
        old_jwt,
        current_jwt,
        query_marker,
    ]
    logs = list(temp.rglob("*.log")) + [fresh / "hub.log"]
    for log in logs:
        data = log.read_bytes()
        assert not any(value.encode() in data for value in secrets_used), log.name
    assert (temp / "entry/access.log").stat().st_size > 0
    print(
        "Missing native history rejected, downgrade and reactivation retained new records, logs checked",
        flush=True,
    )
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a") as summary:
        print(
            f"候选 `{sha}` 通过安装、升级、HTTPS、SSE、凭据轮换、恢复和回退。"
            f"副本库 {saved.stat().st_size} 字节，恢复并核对读取耗时 {elapsed:.3f} 秒。"
            "测试样本无丢失，执行机原生记录未随库恢复。",
            file=summary,
        )


if __name__ == "__main__":
    os.umask(0o077)
    with (
        TemporaryDirectory() as root,
        ThreadingHTTPServer(("127.0.0.1", 0), Loopback) as model,
    ):
        threading.Thread(target=model.serve_forever, daemon=True).start()
        try:
            verify(Path(root), model.server_port)
        finally:
            model.shutdown()
