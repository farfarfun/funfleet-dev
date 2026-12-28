"""在 Actions 中验证版本切换和失败保护。"""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from scripts.artifacts import activate


def install(root: Path, run: int, *, corrupt: bool = False, page: str = "index.html") -> None:
    with TemporaryDirectory(dir=root) as tmp:
        stage = Path(tmp)
        rows = []
        for name, entry in [("funfleet-linux-x64", "funfleet"), ("funfleet-web", page)]:
            path = stage / f"{name}.zip"
            with ZipFile(path, "w") as archive:
                archive.writestr(entry, str(run))
            digest = "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
            rows.append({"name": name, "digest": "wrong" if corrupt else digest})
        (stage / "artifacts.json").write_text(json.dumps({"artifacts": rows}))
        activate(stage, run)


with TemporaryDirectory() as home:
    root = Path(home)
    database = root / "funfleet.sqlite"
    database.write_text("retained")
    install(root, 1)
    install(root, 1)
    install(root, 2)
    for bad, page in [(True, "index.html"), (False, "../../../escape"), (False, "missing")]:
        try:
            install(root, 3, corrupt=bad, page=page)
            raise AssertionError("接受了不合格构件")
        except ValueError:
            pass
    assert not (root / "escape").exists()
    assert (root / "current/web/index.html").read_text() == "2"
    assert (root / "current/funfleet").read_text() == "2"
    assert (root / "1/funfleet").read_text() == "1"
    assert database.read_text() == "retained"
