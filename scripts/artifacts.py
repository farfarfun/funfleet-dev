"""校验同一次构建的 Linux 和 Web 构件，再切换版本。"""

import hashlib
import json
import shutil
from pathlib import Path
from zipfile import ZipFile


def unpack(path: Path, digest: str, target: Path) -> None:
    with path.open("rb") as stream:
        if digest != "sha256:" + hashlib.file_digest(stream, "sha256").hexdigest():
            raise ValueError(f"{path.name} 摘要不匹配")
    with ZipFile(path) as archive:
        if sum(entry.file_size for entry in archive.infolist()) > 512 * 1024**2:
            raise ValueError("构件解压后过大")
        for entry in archive.infolist():
            name = Path(entry.filename)
            if name.is_absolute() or ".." in name.parts:
                raise ValueError("构件包含非法文件路径")
            if entry.is_dir():
                continue
            dest = target / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(entry) as source, dest.open("xb") as output:
                shutil.copyfileobj(source, output)


def activate(stage: Path, run: int) -> None:
    root = stage.parent
    metadata = json.loads((stage / "artifacts.json").read_text())
    digests = {row["name"]: row["digest"] for row in metadata["artifacts"]}
    bundle = stage / "release"
    unpack(stage / "funfleet-linux-x64.zip", digests["funfleet-linux-x64"], bundle)
    unpack(stage / "funfleet-web.zip", digests["funfleet-web"], bundle / "web")
    if not (bundle / "web/index.html").is_file():
        raise ValueError("缺少 Web 入口")
    (bundle / "funfleet").chmod(0o700)
    version = root / str(run)
    current = root / "current"
    if current.is_symlink() and current.readlink() == Path(str(run)) and version.is_dir():
        return
    if current.exists() and not current.is_symlink():
        raise FileExistsError("current 不是安装器管理的链接")
    bundle.rename(version)
    link = stage / "next"
    link.symlink_to(version.name)
    link.replace(current)
