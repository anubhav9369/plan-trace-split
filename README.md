# plan-trace-split

Split one approval trace into smaller traces — one file per step, kind,
modality, or day — so a single step's evidence can be handed to a
reviewer or fed to another tool without pulling it out by hand.

A long run leaves one big `trace.jsonl` (the format from
[`plan-trace`](https://github.com/anubhav9369/plan-trace): one JSON
event per line with `step_id`, `ts`, `modality`, `kind`, `ref`,
`note`). Before sign-off the human often wants one step's record on
its own, or all the sends in one place, or the text evidence apart
from the audio evidence. This tool does that split in one command.

## What it does

| `--by` | One file per ... | Use it to ... |
|---|---|---|
| `step` | `step_id` | hand a step's evidence to its reviewer |
| `kind` | `kind` | pull out all sends, approvals, or blocks |
| `modality` | `modality` | separate text evidence from audio evidence |
| `day` | UTC date from `ts` | break a multi-day run into per-day traces |

Events keep their input order inside each file unless `--sort` is
given, which sorts by `ts`. Group values are made filename-safe
(`s1/review` becomes `s1-review`). The split report goes to stderr,
so the files are the only output; `--json` prints the report as JSON.

## Usage

```bash
python3 plan_trace_split.py <trace.jsonl> --by step|kind|modality|day \
    --out-dir DIR [--prefix NAME] [--sort] [--json]
```

Exit codes: `0` = split done, `3` = INVALID input (missing file, bad
JSON, event missing `step_id` / `ts`, empty trace).

## Example

`examples/trace.jsonl` holds one run of 8 events across 3 steps and
2 days:

```bash
python3 plan_trace_split.py examples/trace.jsonl --by step --out-dir examples/split-by-step
# split by step: 3 groups, 8 events
#   s1: 3 events -> trace-step-s1.jsonl
#   s2: 3 events -> trace-step-s2.jsonl
#   s3: 2 events -> trace-step-s3.jsonl

python3 plan_trace_split.py examples/trace.jsonl --by day --out-dir examples/split-by-day --json
# (report as JSON on stderr; see examples/split-by-day-report.json)
#   2026-12-08: 6 events -> trace-day-2026-12-08.jsonl
#   2026-12-09: 2 events -> trace-day-2026-12-09.jsonl
```

The `s1` file now holds just that step's propose, voice note, and
approval — the exact bundle a reviewer needs, with nothing else in
it. Splitting by day separates the next morning's refund correction
(`s3`) from the previous day's deploy run, so each day's sign-off
stands on its own trace.

## Tests

```bash
python3 -m unittest discover -s tests -v
# 12 tests, all passing
```

Part of the Week 4 multimodal-tracing toolset for BRJP26100123 —
Building Trustworthy AI Systems through Explainability and
Human-in-the-Loop Control (BITS-RMIT).
