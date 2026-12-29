"""校验指定提交的候选构件，沿用工作区安装器原子切换 Linux 与 Web。"""

import argparse
import hashlib
import json
import os
import platform
import re
import subprocess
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


def verify(bundle: Path, expected_sha: str) -> dict:
    if (platform.system(), platform.machine()) != ("Linux", "x86_64"):
        raise SystemExit("该候选仅支持 Linux x64")
    if checksums(bundle) != (bundle / "SHA256SUMS").read_text():
        raise ValueError("候选文件清单或摘要不匹配")
    manifest = json.loads((bundle / "artifacts.json").read_bytes())
    if not re.fullmatch("[0-9a-f]{40}", expected_sha) or manifest["workspace"] != expected_sha:
        raise ValueError("候选版本与指定提交不符")
    if manifest["role"] == "candidate" and not (bundle / "write-image.tar.gz").is_file():
        raise ValueError("缺少写入镜像")
    return manifest


def load_image(bundle: Path, manifest: dict) -> str:
    if manifest["role"] != "candidate" or not manifest.get("layers"):
        raise ValueError("缺少候选镜像信息")
    # Docker's classic and containerd stores may assign different IDs to one archive.
    # Use the same Docker environment as the Runner, regardless of the caller's remote context.
    output = subprocess.check_output(
        ["/usr/bin/docker", "image", "load", "--input", bundle / "write-image.tar.gz"], text=True, env={}
    )
    # Some Docker versions print unpacking errors alongside an ID and exit zero.
    loaded = re.fullmatch(r"Loaded image ID: (sha256:[0-9a-f]{64})", output.strip())
    if not loaded:
        raise ValueError("镜像导入失败或无法确认唯一的本机镜像 ID")
    image = loaded[1]
    info, = json.loads(subprocess.check_output(["/usr/bin/docker", "image", "inspect", image], env={}))
    if (info["Id"] != image or info["Os"] != "linux" or info["Architecture"] != "amd64"
            or info["RootFS"]["Layers"] != manifest["layers"]):
        raise ValueError("导入镜像的平台或文件系统层与候选不符")
    return image


def install(bundle: Path, manifest: dict, home: Path) -> None:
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
        (stage / "artifacts.json").write_bytes((bundle / "artifacts.json").read_bytes())
        for archive in ("funfleet-linux-x64.zip", "funfleet-web.zip"):
            (stage / archive).symlink_to(bundle / archive)
        activate(stage, version)
    if not web.is_symlink():
        web.symlink_to("current/web")
    print(f"已安装 {manifest['workspace']} 到 {home / str(version)}")


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path, help="构件目录")
    parser.add_argument("sha", help="工作区完整提交号")
    parser.add_argument("--load-write-image", action="store_true", help="仅导入隔离写入镜像，输出本机 ID")
    args = parser.parse_args()
    bundle = args.bundle.resolve()
    manifest = verify(bundle, args.sha)
    if args.load_write_image:
        print(load_image(bundle, manifest))
    else:
        root = Path(os.environ.get("FUNFLEET_HOME") or Path.home() / ".local/share/funfleet")
        install(bundle, manifest, root.resolve())
