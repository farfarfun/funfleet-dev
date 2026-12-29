"""在 Actions 中打包经固定指针检出的 Linux、Web 和写入镜像。"""

import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from release_install import checksums, digest


def package(source: Path) -> None:
    temp = Path(os.environ["RUNNER_TEMP"])
    bundle = temp / "bundle"
    bundle.mkdir()
    role = os.environ["ROLE"]
    candidate = role == "candidate"

    def output(*args: str) -> str:
        return subprocess.check_output(args, cwd=source, text=True).strip()

    sha = output("git", "rev-parse", "HEAD")
    expected = os.environ["GITHUB_SHA" if candidate else "BASELINE"]
    if sha != expected:
        raise ValueError("工作区提交不符")
    components = {}
    for line in output("git", "ls-tree", "HEAD:apps").splitlines():
        mode, kind, commit, name = line.split()
        if (mode, kind) != ("160000", "commit") or output(
            "git", "-C", f"apps/{name}", "rev-parse", "HEAD"
        ) != commit:
            raise ValueError("组件与工作区指针不符")
        components[name] = commit
    client = source / "apps/funfleet-client"
    web = client / "build/web"
    archives = []
    for name, files, base in [
        (
            "funfleet-linux-x64",
            [source / "target/release/funfleet"],
            source / "target/release",
        ),
        ("funfleet-web", sorted(web.rglob("*")), web),
    ]:
        path = bundle / f"{name}.zip"
        with ZipFile(path, "x", compression=ZIP_DEFLATED, compresslevel=1) as archive:
            for item in files:
                if item.is_file():
                    archive.write(item, item.relative_to(base))
        archives.append({"name": name, "digest": "sha256:" + digest(path)})

    run = int(os.environ["GITHUB_RUN_ID"])
    attempt = int(os.environ["GITHUB_RUN_ATTEMPT"])
    manifest = {
        "role": role,
        "run": run,
        "attempt": attempt,
        "version": f"{run}{attempt:03d}{int(candidate)}",
        "workspace": sha,
        "components": components,
        "artifacts": archives,
        "rust": output("rustc", "--version"),
        "flutter": json.loads(output("flutter", "--version", "--machine"))["frameworkVersion"],
        "cli": tomllib.loads((source / "apps/funfleet-cli/Cargo.toml").read_text())["package"]["version"],
        "client": next(
            row.split()[1]
            for row in (client / "pubspec.yaml").read_text().splitlines()
            if row.startswith("version:")
        ),
    }
    if candidate:
        image = (temp / "image-id").read_text().strip()
        if not re.fullmatch("sha256:[0-9a-f]{64}", image):
            raise ValueError("缺少镜像 ID")
        layers = json.loads(output("docker", "image", "inspect", "--format", "{{json .RootFS.Layers}}", image))
        manifest.update(image=image, layers=layers, codex="0.154.0")
        shutil.move(temp / "write-image.tar.gz", bundle)
        for resource in (
            "scripts/release_install.py",
            "scripts/artifacts.py",
            "scripts/write.Dockerfile",
            "docs/project/project-governance/008-release.md",
            "Cargo.lock",
            "apps/funfleet-client/pubspec.lock",
        ):
            shutil.copyfile(source / resource, bundle / Path(resource).name)
    (bundle / "artifacts.json").write_text(json.dumps(manifest, indent=2) + "\n")
    sums = bundle / "SHA256SUMS"
    sums.write_text(checksums(bundle))
    print((bundle / "artifacts.json").read_text(), sums.read_text())
    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a") as summary:
        print(f"**{role}** `{sha}`\n\nSHA256SUMS `{digest(sums)}`", file=summary)


if __name__ == "__main__":
    package(Path(sys.argv[1]))
