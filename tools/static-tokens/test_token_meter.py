import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import token_meter as meter
import on_stop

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


    def test_posthoc(self):
        log(PARENT, "task_started", 1, "task_complete", "task_started", 2, 2,
            "task_complete", "task_started", 3)
        for _ in range(2):
            rows = self.run_cli("S0102a", "--turns", "2", "--stage", "03A", "--rework")["S0102a"]
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["usage"]["total_tokens"], 12)
            self.assertEqual(rows[0]["usage"]["uncached_input_tokens"], 4)
            self.assertTrue(rows[0]["rework"])
        with self.assertRaises(ValueError):
            self.run_cli("S0102b","--turns","2")
        rows = self.run_cli("S0102a","--turns","1,3")["S0102a"]
        self.assertEqual(len(rows),3)
        self.assertFalse(rows[-1]["closed"])
        self.assertEqual(rows[-1]["stage"],"未分类")

    def test_auto(self):
        log(PARENT, "task_started", 1, "task_complete", "task_started", 2)
        self.run_cli("S0102a","--turns","1","--stage","05","--rework")
        rows = self.run_cli("S0102a")["S0102a"]
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["stage"],"05")
        self.assertTrue(rows[0]["rework"])
        self.assertIn("60.0%",(meter.OUT/"reports"/"S0102a.md").read_text(encoding="utf8"))

    def test_child(self):
        log(PARENT, "task_started", 1, "task_complete")
        log(CHILD, "task_started", 1, "task_complete", parent=PARENT)
        args = ("S0102a","--thread",CHILD,"--role","review","--turns","1")
        with self.assertRaises(ValueError):
            self.run_cli(*args)
        self.run_cli("S0102a","--turns","1")
        for _ in range(2):
            self.assertEqual(len(self.run_cli(*args)["S0102a"]),2)

    def test_gaps(self):
        for events in [(3,), (1,2,1)]:
            log(PARENT, "task_started", *events)
            rows = self.run_cli("S0102a","--turns","1")["S0102a"]
            self.assertIsNone(rows[0]["usage"])
        self.assertIn("缺失", (meter.OUT/"reports"/"S0102a.md").read_text(encoding="utf8"))

    def test_stop(self):
        log(PARENT, *["task_started",1,"task_complete","task_started",2,"task_complete",
                      "task_started",3,"task_complete","task_started",4,"task_complete"])
        path = meter.locate(PARENT, DAY)
        lines = path.read_text(encoding="utf8").splitlines()
        commands = iter(["script/static/runtime.ps1 check",
                         "script/static/initialize.ps1 -ManifestJson setId=S0102a",
                         "script/static/finalize.py sets/static/2027-01-02_主题_S0102a",
                         "script/live/runtime.ps1 check"])
        data = []
        for line in lines:
            data.append(line)
            if "task_started" in line:
                data.append(json.dumps(dict(type="response_item",payload=dict(
                    type="custom_tool_call",input=next(commands))),ensure_ascii=False))
        path.write_text("\n".join(data)+"\n",encoding="utf8")
        payload = dict(hook_event_name="Stop",cwd=str(on_stop.ROOT),session_id=PARENT,
                       transcript_path=str(path))
        for _ in range(2):
            on_stop.run(payload)
        db = json.loads((meter.OUT/"usage.json").read_text())
        self.assertEqual(len(db["S0102a"]),3)
        self.assertIn("S0102a.md", (meter.OUT/"Token统计.md").read_text(encoding="utf8"))
        self.assertIn("|3|36|12|", (meter.OUT/"Token统计.md").read_text(encoding="utf8"))

    def test_preview(self):
        log(PARENT, "task_started", 1)
        with patch.object(sys, "argv", ["meter","--date",DAY]):
            meter.main()
        self.assertFalse((meter.OUT/"usage.json").exists())


if __name__ == "__main__":
    unittest.main()
