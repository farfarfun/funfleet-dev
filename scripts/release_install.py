"""校验指定提交的候选构件，沿用工作区安装器原子切换 Linux 与 Web。"""

import hashlib
import json
import os
import platform
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from artifacts import activate


def digest(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def checksums(bundle: Path) -> str:
    rows = []
    for path in sorted(bundle.iterdir()):
        if path.is_symlink() or not path.is_file() or not re.fullmatch(r"[\w.-]+", path.name):
            raise ValueError("构件必须为普通文件")
        if path.name != "SHA256SUMS":
            rows.append(f"{digest(path)}  {path.name}\n")
    return "".join(rows)


def install(bundle: Path, expected_sha: str, home: Path) -> None:
    if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
        raise SystemExit("该候选仅支持 Linux x64")
    bundle = bundle.resolve()
    if checksums(bundle) != (bundle / "SHA256SUMS").read_text():
        raise ValueError("候选文件清单或摘要不匹配")
    metadata = (bundle / "artifacts.json").read_bytes()
    manifest = json.loads(metadata)
    if not re.fullmatch("[0-9a-f]{40}", expected_sha) or manifest["workspace"] != expected_sha:
        raise ValueError("候选版本与指定提交不符")
    if manifest["role"] == "candidate" and not (bundle / "write-image.tar.gz").is_file():
        raise ValueError("缺少写入镜像")
    version = int(manifest["version"])
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    web = home / "web"
    if web.is_symlink():
        if web.readlink() != Path("current/web"):
            raise FileExistsError("web 链接指向非安装目录")
    elif web.exists():
        raise FileExistsError("web 目录已存在")
    with TemporaryDirectory(dir=home, prefix=".candidate.") as tmp:
        stage = Path(tmp)
        (stage / "artifacts.json").write_bytes(metadata)
        for archive in ("funfleet-linux-x64.zip", "funfleet-web.zip"):
            (stage / archive).symlink_to(bundle / archive)
        activate(stage, version)
    if not web.is_symlink():
        web.symlink_to("current/web")
    print(f"已安装 {expected_sha} 到 {home / str(version)}")


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 3:
        raise SystemExit("用法 release_install.py 构件目录 工作区完整提交号")
    root = Path(os.environ.get("FUNFLEET_HOME") or Path.home() / ".local/share/funfleet")
    install(Path(sys.argv[1]), sys.argv[2], root.resolve())
