"""从同一次成功的 GitHub Actions 运行安装命令行和 Web。"""

import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from artifacts import activate

API = "repos/farfarfun/funfleet-dev/actions"


def github(path: str, output: Path | None = None):
    cmd = ["gh", "api", "--hostname", "github.com", f"{API}/{path}"]
    if output is None:
        return json.loads(subprocess.check_output(cmd))
    with output.open("xb") as stream:
        subprocess.run(cmd, stdout=stream, check=True)


def install() -> None:
    target = {
        ("Linux", "x86_64"): "linux-x64",
        ("Darwin", "arm64"): "macos-arm64",
        ("Windows", "amd64"): "windows-x64",
    }.get((platform.system(), platform.machine().lower()))
    if not target:
        raise SystemExit("仅支持 Linux x64、macOS ARM64 和 Windows x64")
    workflow, event = ("ci", "push") if target == "linux-x64" else ("desktop", "workflow_dispatch")
    runs = github(f"workflows/{workflow}.yml/runs?branch=master&event={event}&status=success&per_page=10")
    names = [f"funfleet-{target}", "funfleet-web"]
    for row in runs["workflow_runs"]:
        run = int(row["id"])
        metadata = github(f"runs/{run}/artifacts")
        artifacts = {item["name"]: item for item in metadata["artifacts"] if not item["expired"]}
        if all(name in artifacts for name in names):
            break
    else:
        raise SystemExit("找不到同一次成功构建的命令行和 Web 构件")
    home = Path(os.environ.get("FUNFLEET_HOME") or Path.home() / ".local/share/funfleet").resolve()
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    web = home / "web"
    if web.is_symlink():
        if web.readlink() != Path("current/web"):
            raise FileExistsError("web 链接指向非安装目录")
    elif web.exists():
        raise FileExistsError("web 目录已存在")
    with TemporaryDirectory(dir=home, prefix=".download.") as tmp:
        stage = Path(tmp)
        (stage / "artifacts.json").write_text(json.dumps({"artifacts": list(artifacts.values())}))
        for name in names:
            github(f"artifacts/{int(artifacts[name]['id'])}/zip", stage / f"{name}.zip")
        activate(stage, run, target)
    # Windows stores a raw forward slash in older links and fails to traverse it.
    if os.name == "nt" and web.is_symlink() and os.readlink(web) == "current/web":
        web.unlink()
    if not web.is_symlink():
        web.symlink_to(Path("current") / "web", target_is_directory=True)
    binary = "funfleet.exe" if os.name == "nt" else "funfleet"
    print(f"已安装 GitHub Actions {run}，请使用 {home / 'current' / binary}")


if __name__ == "__main__":
    if os.name == "nt":
        sys.stdout.reconfigure(encoding="utf-8")
    os.umask(0o077)
    install()
