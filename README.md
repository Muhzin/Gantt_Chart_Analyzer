# Delay Path Analysis

Python CLI that ingests the 100-activity JSONL (`chart.jsonl`) and traces delay propagation across FS/SS/FF predecessors. For a given `target_task_id`, it reports current slippage, separates inherited vs local delay, identifies the first bottleneck in the chain, and projects the completion date for `A100`.

## Dataset
- Format: JSONL, one task per line with `ID`, `Task`, `Meta`, and `Timeline`.
- `Meta`: `Plan_Start`, `Plan_End`, optional `Actual_Start`/`Actual_End` (YYYY-MM-DD), and `Predecessors` (e.g., `A01-FS`, `A03-SS`, `A07-FF` or `-`).
- `Timeline`: list of `{ "Date": "YYYY-MM-DD", "Status": "X" }`. Only `X` matters; the first `X` is actual start and the last `X` is actual finish. (The old `S...F` markers are no longer used.)
- FS/FF gate on finish slip; SS gates on start slip. Multiple predecessors can be comma-separated.

Example:
```json
{"ID": "A100", "Task": "Stakeholder Final Meeting", "Meta": {"Plan_Start": "2026-01-24", "Plan_End": "2026-01-24", "Predecessors": "A99-FF", "Status": "Pending"}, "Timeline": [{"Date": "2026-01-31", "Status": "X"}]}
```

## Prerequisites
- Python 3.9+ (standard library only).

## Usage
- Basic: `python delay_path_analysis.py --target A44`
- Custom file: `python delay_path_analysis.py --file chart.jsonl --target A44`
- Provide today to fill missing dates without prompt: `python delay_path_analysis.py --target A44 --today 2025-06-01`

The script will:
1) Parse the dataset, deriving actuals from the timeline `X` markers (falling back to `Actual_*` if needed), and build the dependency graph.
2) Recursively compute slippage, separating inherited vs local delay.
3) Print a Root Cause Report and the projected completion date for `A100`.

## Output
```
Root Cause Report
Task: Lowering and Backfilling (A44)
Current Slippage: 6 days
Inherited Delay: 6 days
Local Delay: 0 days
Primary Bottleneck: A39
Chain of Impact: A39 -> A40 -> A41 -> A42 -> A43 -> A44
New Projected Completion Date for A100: 2026-01-31
```

## Notes
- If a date field is missing and `--today` is not supplied, the script will prompt for a date (example: `2025-06-01`).
- Actual start/finish prefer the timeline `X` entries; `Actual_Start`/`Actual_End` in `Meta` act only as fallback.
- Assumes final milestone is `A100`; adjust `projected_completion` if the final ID changes.
