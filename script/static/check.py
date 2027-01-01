"""Exercise the 4K export and XHS lock-screen production entry points."""
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
EXPORT = ROOT / "script/export-wallpaper.py"
COMPOSE = ROOT / "library/devices/Generic/Studio-01/source/compose-publication.py"


def run_entry(script, *args):
    command = [sys.executable, "-E", "-s", "-B", "-X", "utf8", str(script), *map(str, args)]
    result = subprocess.run(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(result.stdout.decode("utf-8", errors="replace").strip())
    return result.stdout


def smoke_test():
    with tempfile.TemporaryDirectory(prefix="runtime-check-") as work:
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
    smoke_test()
