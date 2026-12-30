"""校验同一次构建的命令行和 Web 构件，再切换版本。"""

import hashlib
import json
import os
import shutil
from pathlib import Path
from zipfile import ZipFile

TARGETS = {
    ("Linux", "x86_64"): "linux-x64",
    ("Darwin", "arm64"): "macos-arm64",
    ("Darwin", "x86_64"): "macos-x64",
    ("Windows", "amd64"): "windows-x64",
}


def unpack(path: Path, digest: str, target: Path) -> None:
    with path.open("rb") as stream:
        if digest != "sha256:" + hashlib.file_digest(stream, "sha256").hexdigest():
            raise ValueError(f"{path.name} 摘要不匹配")
    with ZipFile(path) as archive:
        if sum(entry.file_size for entry in archive.infolist()) > 512 * 1024**2:
            raise ValueError("构件解压后过大")
        for entry in archive.infolist():
            name = Path(entry.filename)
            reserved = os.path.isreserved(name) if hasattr(os.path, "isreserved") else name.is_reserved()
            if name.anchor or ".." in name.parts or reserved or "\\" in entry.filename or ":" in entry.filename:
                raise ValueError("构件包含非法文件路径")
            if entry.is_dir():
                continue
            dest = target / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(entry) as source, dest.open("xb") as output:
                shutil.copyfileobj(source, output)


def activate(stage: Path, run: int, target: str = "linux-x64") -> None:
    root = stage.parent
    metadata = json.loads((stage / "artifacts.json").read_text())
    digests = {row["name"]: row["digest"] for row in metadata["artifacts"]}
    bundle = stage / "release"
    if target not in TARGETS.values() or run <= 0:
        raise ValueError("无效的平台或版本")
    name = f"funfleet-{target}"
    binary = "funfleet.exe" if target == "windows-x64" else "funfleet"
    unpack(stage / f"{name}.zip", digests[name], bundle)
    unpack(stage / "funfleet-web.zip", digests["funfleet-web"], bundle / "web")
    if not (bundle / "web/index.html").is_file():
        raise ValueError("缺少 Web 入口")
    (bundle / binary).chmod(0o700)
    version = root / str(run)
    current = root / "current"
    backup = root / ".previous"
    if os.name == "nt" and backup.is_symlink():
        if not str(backup.readlink()).isdecimal():
            raise FileExistsError("发现未知的恢复链接")
        if not current.is_symlink():
            backup.rename(current)
        else:
            backup.unlink()
    if version.is_symlink():
        raise FileExistsError("版本目录不能使用链接")
    if current.is_symlink():
        prior = current.readlink()
        if not str(prior).isdecimal() or (root / prior).is_symlink():
            raise FileExistsError("current 链接指向非安装目录")
        if prior == Path(str(run)) and version.is_dir():
            return
    elif current.exists():
        raise FileExistsError("current 不是安装器管理的链接")
    if version.exists():
        raise FileExistsError("目标版本目录已经存在")
    link = stage / "next"
    link.symlink_to(version.name, target_is_directory=True)
    bundle.rename(version)
    try:
        if os.name == "nt" and current.is_symlink():
            # Windows cannot replace a directory symlink directly.
            current.rename(backup)
            try:
                link.rename(current)
            except OSError:
                backup.rename(current)
                raise
        else:
            link.replace(current)
    except OSError:
        version.rename(bundle)
        raise
    if os.name == "nt" and backup.is_symlink():
        backup.unlink()
