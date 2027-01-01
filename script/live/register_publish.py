"""Record a user-confirmed XHS publication without reopening the delivery."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import publication


def register(group, date=None, link=None, correct_time=False):
    return publication.register(group, 'xhs', date, link, correct_time, kind='live')['missing']


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', type=Path)
    parser.add_argument('--date')
    parser.add_argument('--link')
    parser.add_argument('--correct-time', action='store_true')
    args = parser.parse_args()
    try:
        result = publication.register(args.group, 'xhs', args.date, args.link, args.correct_time, kind='live')
        missing = result['missing']
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f"小红书实况已登记 {result['setId']} {result['name']} {result['time']}" + ('，待补充 ' + '、'.join(missing) if missing else ''))
