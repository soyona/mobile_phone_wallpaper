"""Validate the project Python and exercise both production entry points."""

import hashlib
import json
import platform
import subprocess
import sys
import sysconfig
import tempfile
from pathlib import Path

import numpy
import PIL
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
LOCK = json.loads((ROOT / "script/wallpaper-runtime.json").read_text(encoding="utf-8"))
EXPORT = ROOT / "script/export-wallpaper.py"
COMPOSE = ROOT / "library/devices/Generic/Studio-01/source/compose-publication.py"


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def package_sha256(site, directories):
    files = (
        file for directory in directories for file in (site / directory).rglob("*")
        if file.is_file() and file.suffix != ".pyc"
    )
    digest = hashlib.sha256()
    for file in sorted(files, key=lambda path: path.relative_to(site).as_posix()):
        name = file.relative_to(site).as_posix().encode()
        digest.update(name + b"\0" + hashlib.sha256(file.read_bytes()).digest())
    return digest.hexdigest().upper()


def verify_installation(full):
    site = Path(sysconfig.get_path("purelib")).resolve()
    versions = {"pillow": (PIL.__version__, PIL.__file__), "numpy": (numpy.__version__, numpy.__file__)}
    if platform.python_version() != LOCK["python"] or platform.machine() != LOCK["architecture"]:
        raise RuntimeError("Python version or architecture differs from wallpaper-runtime.json")
    for name, package in LOCK["packages"].items():
        version, module_path = versions[name]
        if version != package["version"] or not Path(module_path).resolve().is_relative_to(site):
            raise RuntimeError(f"{name} must load the pinned package from {site}")
    if not full:
        return
    for name, digest in LOCK["pythonFiles"].items():
        if sha256(Path(sys.executable).parent / name) != digest:
            raise RuntimeError(f"Python binary checksum mismatch: {name}")
    for name, package in LOCK["packages"].items():
        info = f"{name}-{package['version']}.dist-info"
        if package_sha256(site, [*package["directories"], info]) != package["treeSha256"]:
            raise RuntimeError(f"Package file checksum mismatch: {name}")


def run_entry(script, *args):
    command = [sys.executable, "-E", "-s", "-B", "-X", "utf8", str(script), *map(str, args)]
    result = subprocess.run(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(result.stdout.decode("utf-8", errors="replace").strip())
    return result.stdout


def smoke_test():
    scratch = ROOT / ".tmp"
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="runtime-check-", dir=scratch) as work:
        directory = Path(work)
        source = directory / "input.png"
        Image.new("RGB", (90, 160), (20, 65, 110)).save(source)
        run_entry(EXPORT, source, "--target", "standard", "--delivery", "4k", "--output-dir", directory)
        exported = directory / "input-2160x3840.png"
        publication = directory / "cover.png"
        run_entry(
            COMPOSE, exported, "--profile", "xhs", "--view", "front",
            "--screen-mode", "lockscreen", "--output", publication,
        )
        for path, size in ((exported, (2160, 3840)), (publication, (1080, 1440))):
            with Image.open(path) as image:
                if image.format != "PNG" or image.size != size:
                    raise RuntimeError(f"Unexpected image format or dimensions: {path}")
                image.load()


if __name__ == "__main__":
    full = "--verify-files" in sys.argv
    verify_installation(full)
    if "--smoke" in sys.argv:
        smoke_test()
    print(f"{sys.executable} | Python {platform.python_version()} | Pillow {PIL.__version__} | NumPy {numpy.__version__}")
