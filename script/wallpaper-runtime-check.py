"""Validate the project Python and exercise both production entry points."""

import hashlib
import json
import platform
import runpy
import sys
import sysconfig
from pathlib import Path

import numpy
import PIL

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LOCK = ROOT / "script/static/runtime.json"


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


def verify_installation(full, lock_path):
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    site = Path(sysconfig.get_path("purelib")).resolve()
    versions = {"pillow": (PIL.__version__, PIL.__file__), "numpy": (numpy.__version__, numpy.__file__)}
    if platform.python_version() != lock["python"] or platform.machine() != lock["architecture"]:
        raise RuntimeError(f"Python version or architecture differs from {lock_path.name}")
    for name, package in lock["packages"].items():
        version, module_path = versions[name]
        if version != package["version"] or not Path(module_path).resolve().is_relative_to(site):
            raise RuntimeError(f"{name} must load the pinned package from {site}")
    if not full:
        return
    for name, digest in lock["pythonFiles"].items():
        if sha256(Path(sys.executable).parent / name) != digest:
            raise RuntimeError(f"Python binary checksum mismatch: {name}")
    for name, package in lock["packages"].items():
        info = f"{name}-{package['version']}.dist-info"
        if package_sha256(site, [*package["directories"], info]) != package["treeSha256"]:
            raise RuntimeError(f"Package file checksum mismatch: {name}")


if __name__ == "__main__":
    full = "--verify-files" in sys.argv
    lock_path = Path(sys.argv[sys.argv.index("--lock") + 1]) if "--lock" in sys.argv else DEFAULT_LOCK
    verify_installation(full, lock_path)
    if "--smoke" in sys.argv:
        runpy.run_path(str(ROOT / "script/static/check.py"), run_name="__main__")
    print(f"{sys.executable} | Python {platform.python_version()} | Pillow {PIL.__version__} | NumPy {numpy.__version__}")
