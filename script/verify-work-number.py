"""Compatibility entry for number verification."""
import argparse
import sys
from pathlib import Path

from release_number import check_copy, check_pixels

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def verify(group, live=False, *, quiet=False):
    if live:
        from script.live.verify_number import verify as run
    else:
        from script.static.verify_number import verify as run
    return run(group, quiet=quiet)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', type=Path)
    parser.add_argument('--live', action='store_true')
    args = parser.parse_args()
    try:
        verify(args.group, args.live)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))

