import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import token_meter as meter

PARENT = "00000000-0000-0000-0000-000000000001"
CHILD = "00000000-0000-0000-0000-000000000002"
DAY = "2027-01-02"


def usage(n):
    return dict(zip(meter.FIELDS, (10*n, 6*n, 2*n, n, 12*n)))


def log(thread, *events, parent=None):
    folder = meter.HOME / "2027/01/02"
    folder.mkdir(parents=True, exist_ok=True)
    source = {"subagent":{"thread_spawn":{"parent_thread_id":parent}}} if parent else "vscode"
    data = [dict(type="session_meta", payload=dict(id=thread, source=source))]
    for e in events:
        p = dict(type=e) if isinstance(e, str) else dict(type="token_count", info=dict(
            total_token_usage=usage(e), last_token_usage=usage(1)))
        data.append(dict(type="event_msg", payload=p))
    (folder / f"rollout-test-{thread}.jsonl").write_text(
        "".join(json.dumps(o)+"\n" for o in data), encoding="utf8")


class TestMeter(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.multiple(meter, HOME=Path(tmp.name)/"sessions", OUT=Path(tmp.name)/"out"))
        self.enterContext(patch.dict(os.environ, CODEX_THREAD_ID=PARENT))

    def run_cli(self, *args):
        with patch.object(sys, "argv", ["meter", *args, "--date", DAY]):
            meter.main()
        return json.loads((meter.OUT/"usage.json").read_text())

    def test_turn_and_stage(self):
        events = ["task_started", 1, "task_complete", "task_started", 2, 2]
        log(PARENT, *events)
        self.run_cli("draft", "01")
        self.run_cli("S0102a", "02", "--bind", PARENT)
        log(PARENT, *events, 3)
        self.run_cli("S0102a", "02")
        self.run_cli("S0102a", "02", "--rework")
        log(PARENT, *events, 3, 4, "task_complete", "task_started", 5)
        rows = self.run_cli("S0102a")["S0102a"]
        self.assertEqual([r["usage"]["total_tokens"] for r in rows], [12]*3)
        self.assertTrue(rows[-1]["rework"])
        self.assertTrue(all(r["closed"] for r in rows))
        self.assertEqual(rows[0]["usage"]["uncached_input_tokens"], 4)
        log(CHILD, "task_started", 1)
        with patch.dict(os.environ, CODEX_THREAD_ID=CHILD):
            self.assertEqual(len(self.run_cli("S0102a","04")["S0102a"]),4)

    def test_child(self):
        log(CHILD, "task_started", 1, "task_complete", parent=PARENT)
        for _ in range(2):
            rows = self.run_cli("S0102a", "03A", "--child", "review", CHILD)["S0102a"]
            self.assertEqual(len(rows), 1)
        with self.assertRaises(ValueError):
            self.run_cli("S0102b", "03A", "--child", "review", CHILD)
        log(CHILD, "task_started", 1, parent=CHILD)
        with self.assertRaises(ValueError):
            self.run_cli("S0102a", "03A", "--child", "review", CHILD)

    def test_gaps(self):
        for events in [(3,), (1, 2, 1)]:
            log(PARENT, "task_started", *events)
            self.assertIsNone(self.run_cli("S0102a","01")["S0102a"][0]["usage"])
        self.run_cli("S0102a","04","--missing","worker")
        self.assertIn("缺失", (meter.OUT/"S0102a.md").read_text(encoding="utf8"))


if __name__ == "__main__":
    unittest.main()
