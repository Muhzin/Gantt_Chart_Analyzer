# Delay Path Analysis

Python CLI that ingests the provided 100-activity JSONL (`chart.jsonl`) and traces delay propagation across FS/SS/FF predecessors. For a given `target_task_id`, it reports current slippage, separates inherited vs local delay, identifies the first bottleneck in the chain, and projects the completion date for `A100`.

## Dataset
- Format: JSONL, one task per line with `ID`, `Task`, and `Meta`.
- Required fields: `Plan_Start`, `Plan_End`, `Actual_Start`, `Actual_End` (YYYY-MM-DD) plus `Predecessors` string (e.g., `A01-FS`, `A03-SS`, `A07-FF` or `-`).
- FS/FF gates on finish slip; SS gates on start slip. Multiple predecessors can be comma-separated.

## Prerequisites
- Python 3.9+ (standard library only).

## Usage
- Basic: `python delay_path_analysis.py --target A44`
- Custom file: `python delay_path_analysis.py --file chart.jsonl --target A44`
- Provide today to fill missing dates without prompt: `python delay_path_analysis.py --target A44 --today 2025-06-01`

The script will:
1) Parse the dataset and build the dependency graph.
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
New Projected Completion Date for A100: 2026-03-02
```

## Notes
- If a date field is missing and `--today` is not supplied, the script will prompt for a date (example: `2025-06-01`).
- Assumes final milestone is `A100`; adjust `projected_completion` if the final ID changes.
