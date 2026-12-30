"""在 Actions 中验证版本切换和失败保护。"""

import hashlib
import json
import platform
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from scripts.artifacts import TARGETS, activate

assert TARGETS["Darwin", "arm64"] == "macos-arm64"
assert TARGETS["Darwin", "x86_64"] == "macos-x64"
target = TARGETS[platform.system(), platform.machine().lower()]
binary = "funfleet.exe" if platform.system() == "Windows" else "funfleet"


def install(root: Path, run: int, *, corrupt: bool = False, page: str = "index.html") -> None:
    with TemporaryDirectory(dir=root) as tmp:
        stage = Path(tmp)
        rows = []
        for name, entry in [(f"funfleet-{target}", binary), ("funfleet-web", page)]:
            path = stage / f"{name}.zip"
            with ZipFile(path, "w") as archive:
                archive.writestr(entry, str(run))
            digest = "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
            rows.append({"name": name, "digest": "wrong" if corrupt else digest})
        (stage / "artifacts.json").write_text(json.dumps({"artifacts": rows}))
        activate(stage, run, target)


with TemporaryDirectory() as home:
    root = Path(home)
    database = root / "funfleet.sqlite"
    database.write_text("retained")
    install(root, 1)
    install(root, 1)
    if platform.system() == "Windows":
        (root / "current").rename(root / ".previous")
        install(root, 1)
        assert (root / "current" / binary).read_text() == "1"
    install(root, 2)
    assert not (root / ".previous").is_symlink()
    (root / "4").mkdir()
    for existing in (1, 4):
        try:
            install(root, existing)
            raise AssertionError("覆盖了已有版本目录")
        except FileExistsError:
            pass
    assert not list((root / "4").iterdir())
    for bad, page in [(True, "index.html"), (False, "../../../escape"), (False, "missing"), (False, "C:/escape"), (False, "../escape")]:
        try:
            install(root, 3, corrupt=bad, page=page)
            raise AssertionError("接受了不合格构件")
        except ValueError:
            pass
    assert not (root / "escape").exists()
    assert (root / "current/web/index.html").read_text() == "2"
    assert (root / "current" / binary).read_text() == "2"
    assert (root / "1" / binary).read_text() == "1"
    assert database.read_text() == "retained"
