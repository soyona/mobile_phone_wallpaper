"""Compatibility entry for finalizing a wallpaper release."""
import sys
from pathlib import Path

from release_archive import run_cli

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from script.live import finalize as live_release
from script.static import finalize as static_release


def verify_number(group, live=False, *, quiet=False):
    verify = live_release.verify_number if live else static_release.verify_number
    return verify(group, quiet=quiet)


check_replay = live_release.check_replay


def finalize(group, live=False, platform='xhs'):
    if live:
        live_release.finalize(group, platform, verify=lambda path, **opts: verify_number(path, True, **opts),
                              replay=check_replay)
    else:
        static_release.finalize(group, platform, verify=verify_number)


if __name__ == '__main__':
    run_cli(finalize, legacy=True)
