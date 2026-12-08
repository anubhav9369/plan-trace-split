#!/usr/bin/env python3
"""Split one approval trace into smaller traces, one file per group.

A long run leaves one big ``trace.jsonl`` (the format from `plan-trace
<https://github.com/anubhav9369/plan-trace>`_: one JSON event per line
with ``step_id``, ``ts``, ``modality``, ``kind``, ``ref``, ``note``).
Before sign-off the human often wants to hand one step's evidence to
a reviewer, or re-run one kind of event through another tool — that
means pulling the step out by hand. This tool splits the trace into
one file per group instead:

* ``--by step`` — one file per ``step_id`` (hand a step to its reviewer)
* ``--by kind`` — one file per ``kind`` (all sends, all approvals, ...)
* ``--by modality`` — one file per ``modality`` (text vs audio evidence)
* ``--by day`` — one file per UTC date taken from ``ts``

Events keep their input order inside each file unless ``--sort`` is
given, which sorts by ``ts``. The split report goes to stderr so the
files stay the only output; ``--json`` prints the report as JSON.

Usage::

    python3 plan_trace_split.py <trace.jsonl> --by step|kind|modality|day
        --out-dir DIR [--prefix NAME] [--sort] [--json]

Exit codes: ``0`` = split done, ``3`` = INVALID input (missing file,
bad JSON, event missing ``step_id`` / ``ts``, empty trace).
Stdlib only — no dependencies.

Part of the Week 4 multimodal-tracing toolset for BRJP26100123 —
Building Trustworthy AI Systems through Explainability and
Human-in-the-Loop Control (BITS-RMIT).
"""

import argparse
import json
import os
import re
import sys

REQUIRED_FIELDS = ("step_id", "ts")
VALID_BY = ("step", "kind", "modality", "day")


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description="Split one approval trace into one file per group.")
    parser.add_argument("trace", help="trace.jsonl file to split")
    parser.add_argument("--by", choices=VALID_BY, required=True,
                        help="grouping: step, kind, modality or day")
    parser.add_argument("--out-dir", required=True,
                        help="directory to write the split files into")
    parser.add_argument("--prefix", default="trace",
                        help="filename prefix (default: trace)")
    parser.add_argument("--sort", action="store_true",
                        help="sort events by ts inside each group")
    parser.add_argument("--json", action="store_true",
                        help="print the split report as JSON on stderr")
    return parser.parse_args(argv)


def load_trace(path):
    """Read a trace file; raise ValueError with a plain message on bad input."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except OSError as exc:
        raise ValueError(f"cannot read trace file: {exc.strerror or exc}")
    events = []
    for lineno, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            raise ValueError(f"line {lineno}: not valid JSON")
        if not isinstance(event, dict):
            raise ValueError(f"line {lineno}: event is not a JSON object")
        for field in REQUIRED_FIELDS:
            if field not in event or event[field] in (None, ""):
                raise ValueError(f"line {lineno}: event missing '{field}'")
        events.append(event)
    if not events:
        raise ValueError("trace is empty")
    return events


def group_key(event, by):
    if by == "step":
        return str(event["step_id"])
    if by == "kind":
        return str(event.get("kind", "unknown"))
    if by == "modality":
        return str(event.get("modality", "unknown"))
    # day: UTC date taken from the timestamp (first 10 chars, YYYY-MM-DD)
    return str(event["ts"])[:10]


def safe_name(value):
    """Make a group value safe for a filename; keep it recognisable."""
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", value).strip("-.")
    return cleaned or "unknown"


def split_trace(events, by, sort):
    """Group events; returns an ordered dict of group -> event list."""
    groups = {}
    for event in events:
        key = group_key(event, by)
        groups.setdefault(key, []).append(event)
    if sort:
        for key in groups:
            groups[key].sort(key=lambda e: str(e["ts"]))
    return groups


def write_groups(groups, out_dir, prefix, by):
    """Write one JSONL file per group; returns {group: filename}."""
    os.makedirs(out_dir, exist_ok=True)
    written = {}
    for key in sorted(groups):
        filename = f"{prefix}-{by}-{safe_name(key)}.jsonl"
        path = os.path.join(out_dir, filename)
        with open(path, "w", encoding="utf-8") as f:
            for event in groups[key]:
                f.write(json.dumps(event) + "\n")
        written[key] = filename
    return written


def build_report(groups, written, by):
    return {
        "by": by,
        "groups": len(groups),
        "events": sum(len(v) for v in groups.values()),
        "files": [
            {"group": key, "file": written[key], "events": len(groups[key])}
            for key in sorted(groups)
        ],
    }


def print_report(report, as_json):
    if as_json:
        print(json.dumps(report, indent=2), file=sys.stderr)
        return
    print(f"split by {report['by']}: {report['groups']} groups, "
          f"{report['events']} events", file=sys.stderr)
    for entry in report["files"]:
        noun = "event" if entry["events"] == 1 else "events"
        print(f"  {entry['group']}: {entry['events']} {noun} -> "
              f"{entry['file']}", file=sys.stderr)


def main(argv=None):
    args = parse_args(argv)
    try:
        events = load_trace(args.trace)
    except ValueError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 3
    groups = split_trace(events, args.by, args.sort)
    written = write_groups(groups, args.out_dir, args.prefix, args.by)
    print_report(build_report(groups, written, args.by), args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
