"""Register a confirmed static post without loading production dependencies."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from publication import register, ws


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path')
    parser.add_argument('--platform', required=True, choices=['xhs', 'douyin'])
    parser.add_argument('--date')
    parser.add_argument('--url')
    parser.add_argument('--correct-time', action='store_true')
    args = parser.parse_args()
    try:
        print(json.dumps(register(**vars(args)), ensure_ascii=False))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
