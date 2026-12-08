"""Tests for plan_trace_split.py — 12 tests, stdlib only."""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import plan_trace_split as pts


def make_event(step, ts, kind="propose", modality="text", ref="-", note=""):
    return {"step_id": step, "ts": ts, "modality": modality,
            "kind": kind, "ref": ref, "note": note}


class SplitTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.trace = os.path.join(self.tmp.name, "trace.jsonl")
        self.out = os.path.join(self.tmp.name, "out")
        self.events = [
            make_event("s1", "2026-12-08T09:00:00Z", "propose"),
            make_event("s1", "2026-12-08T09:02:00Z", "approve", "audio",
                       "evidence/call.mp3"),
            make_event("s2", "2026-12-08T09:05:00Z", "send"),
            make_event("s2", "2026-12-09T10:00:00Z", "propose"),
        ]
        self._write_trace(self.events)

    def tearDown(self):
        self.tmp.cleanup()

    def _write_trace(self, events, raw_lines=None):
        with open(self.trace, "w", encoding="utf-8") as f:
            if raw_lines is not None:
                f.writelines(raw_lines)
            else:
                for event in events:
                    f.write(json.dumps(event) + "\n")

    def _read_group(self, filename):
        with open(os.path.join(self.out, filename), encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]

    def _run(self, *argv):
        err = io.StringIO()
        with redirect_stderr(err):
            code = pts.main(list(argv))
        return code, err.getvalue()

    def test_split_by_step_groups_and_counts(self):
        code, _ = self._run(self.trace, "--by", "step", "--out-dir", self.out)
        self.assertEqual(code, 0)
        self.assertEqual(len(self._read_group("trace-step-s1.jsonl")), 2)
        self.assertEqual(len(self._read_group("trace-step-s2.jsonl")), 2)

    def test_split_by_kind(self):
        code, _ = self._run(self.trace, "--by", "kind", "--out-dir", self.out)
        self.assertEqual(code, 0)
        self.assertEqual(len(self._read_group("trace-kind-propose.jsonl")), 2)
        self.assertEqual(len(self._read_group("trace-kind-send.jsonl")), 1)

    def test_split_by_modality(self):
        code, _ = self._run(self.trace, "--by", "modality",
                            "--out-dir", self.out)
        self.assertEqual(code, 0)
        self.assertEqual(len(self._read_group("trace-modality-text.jsonl")), 3)
        self.assertEqual(len(self._read_group("trace-modality-audio.jsonl")), 1)

    def test_split_by_day(self):
        code, _ = self._run(self.trace, "--by", "day", "--out-dir", self.out)
        self.assertEqual(code, 0)
        self.assertEqual(len(self._read_group("trace-day-2026-12-08.jsonl")), 3)
        self.assertEqual(len(self._read_group("trace-day-2026-12-09.jsonl")), 1)

    def test_events_keep_input_order_inside_group(self):
        code, _ = self._run(self.trace, "--by", "step", "--out-dir", self.out)
        self.assertEqual(code, 0)
        rows = self._read_group("trace-step-s2.jsonl")
        self.assertEqual([r["ts"] for r in rows],
                         ["2026-12-08T09:05:00Z", "2026-12-09T10:00:00Z"])

    def test_sort_orders_events_by_ts(self):
        shuffled = [self.events[1], self.events[0],
                    self.events[3], self.events[2]]
        self._write_trace(shuffled)
        code, _ = self._run(self.trace, "--by", "step", "--out-dir", self.out,
                            "--sort")
        self.assertEqual(code, 0)
        rows = self._read_group("trace-step-s1.jsonl")
        self.assertEqual([r["ts"] for r in rows],
                         ["2026-12-08T09:00:00Z", "2026-12-08T09:02:00Z"])

    def test_json_report_structure(self):
        code, err = self._run(self.trace, "--by", "step",
                              "--out-dir", self.out, "--json")
        self.assertEqual(code, 0)
        report = json.loads(err)
        self.assertEqual(report["by"], "step")
        self.assertEqual(report["groups"], 2)
        self.assertEqual(report["events"], 4)
        self.assertEqual(report["files"][0]["group"], "s1")
        self.assertEqual(report["files"][0]["events"], 2)

    def test_group_value_made_filename_safe(self):
        self._write_trace([make_event("s1/review", "2026-12-08T09:00:00Z")])
        code, _ = self._run(self.trace, "--by", "step", "--out-dir", self.out)
        self.assertEqual(code, 0)
        self.assertTrue(os.path.exists(
            os.path.join(self.out, "trace-step-s1-review.jsonl")))

    def test_missing_file_is_invalid(self):
        code, err = self._run(os.path.join(self.tmp.name, "nope.jsonl"),
                              "--by", "step", "--out-dir", self.out)
        self.assertEqual(code, 3)
        self.assertIn("INVALID", err)

    def test_bad_json_line_is_invalid(self):
        self._write_trace(None, raw_lines=['{"step_id": "s1",\n'])
        code, err = self._run(self.trace, "--by", "step", "--out-dir", self.out)
        self.assertEqual(code, 3)
        self.assertIn("INVALID", err)

    def test_event_missing_step_id_is_invalid(self):
        self._write_trace([{"ts": "2026-12-08T09:00:00Z", "kind": "propose"}])
        code, err = self._run(self.trace, "--by", "step", "--out-dir", self.out)
        self.assertEqual(code, 3)
        self.assertIn("INVALID", err)

    def test_empty_trace_is_invalid(self):
        self._write_trace([])
        code, err = self._run(self.trace, "--by", "step", "--out-dir", self.out)
        self.assertEqual(code, 3)
        self.assertIn("INVALID", err)


if __name__ == "__main__":
    unittest.main()
