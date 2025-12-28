import argparse
import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple


DATE_FMT = "%Y-%m-%d"


def parse_date(raw: str, fallback: Optional[date], field_name: str) -> date:
    """
    Convert a date string to a date object. If missing, use fallback or prompt.
    """
    if raw and raw.strip() not in {"-", ""}:
        return datetime.strptime(raw, DATE_FMT).date()
    if fallback is not None:
        return fallback
    user_input = input(
        f"{field_name} is missing. Enter current date (e.g., 2025-06-01): "
    ).strip()
    return datetime.strptime(user_input, DATE_FMT).date()


def parse_predecessors(raw: str) -> List[Tuple[str, str]]:
    if not raw or raw.strip() in {"-", ""}:
        return []
    pairs: List[Tuple[str, str]] = []
    for token in raw.split(","):
        token = token.strip()
        if "-" not in token:
            continue
        pred_id, dep_type = token.split("-", 1)
        pairs.append((pred_id.strip(), dep_type.strip().upper()))
    return pairs


@dataclass
class Task:
    task_id: str
    name: str
    plan_start: date
    plan_end: date
    actual_start: date
    actual_end: date
    predecessors: List[Tuple[str, str]] = field(default_factory=list)


def actuals_from_timeline(
    timeline: List[Dict[str, str]], today: Optional[date]
) -> Tuple[Optional[date], Optional[date]]:
    """
    Derive actual start/end from the first and last 'X' markers in the timeline.
    """
    x_dates: List[date] = []
    for entry in timeline or []:
        status = str(entry.get("Status", "")).strip().upper()
        if status != "X":
            continue
        x_dates.append(parse_date(entry.get("Date", ""), today, "Timeline.Date"))
    if not x_dates:
        return None, None
    return min(x_dates), max(x_dates)


def load_tasks(path: Path, today: Optional[date]) -> Dict[str, Task]:
    tasks: Dict[str, Task] = {}
    with path.open() as fh:
        for line in fh:
            record = json.loads(line)
            meta = record["Meta"]
            timeline = record.get("Timeline", []) or []
            timeline_start, timeline_end = actuals_from_timeline(timeline, today)
            task = Task(
                task_id=record["ID"],
                name=record["Task"],
                plan_start=parse_date(meta.get("Plan_Start", ""), today, "Plan_Start"),
                plan_end=parse_date(meta.get("Plan_End", ""), today, "Plan_End"),
                actual_start=timeline_start
                or parse_date(meta.get("Actual_Start", ""), today, "Actual_Start"),
                actual_end=timeline_end
                or parse_date(meta.get("Actual_End", ""), today, "Actual_End"),
                predecessors=parse_predecessors(meta.get("Predecessors", "")),
            )
            tasks[task.task_id] = task
    return tasks


def positive_days(delta: timedelta) -> int:
    return max(0, delta.days)


@dataclass
class Analysis:
    task_id: str
    current_slippage: int
    inherited_delay: int
    local_delay: int
    root_cause: Optional[str]
    chain: List[str]


def gating_delay(task: Task, dependency: str) -> int:
    if dependency in {"FS", "FF"}:
        return positive_days(task.actual_end - task.plan_end)
    if dependency == "SS":
        return positive_days(task.actual_start - task.plan_start)
    return positive_days(task.actual_start - task.plan_start)


def analyze_task(
    task_id: str, tasks: Dict[str, Task], cache: Dict[str, Analysis]
) -> Analysis:
    if task_id in cache:
        return cache[task_id]

    task = tasks[task_id]
    start_slip = positive_days(task.actual_start - task.plan_start)
    best_pred_delay = 0
    best_pred_chain: List[str] = []
    best_root: Optional[str] = None

    for pred_id, dep_type in task.predecessors:
        pred_analysis = analyze_task(pred_id, tasks, cache)
        pred_task = tasks[pred_id]
        dep_delay = gating_delay(pred_task, dep_type)
        inherited = max(dep_delay, pred_analysis.current_slippage)
        if inherited > best_pred_delay:
            best_pred_delay = inherited
            best_pred_chain = pred_analysis.chain
            best_root = pred_analysis.root_cause or pred_id

    inherited_delay = best_pred_delay
    local_delay = max(0, start_slip - inherited_delay)

    if start_slip == 0:
        root_cause = best_root
    elif inherited_delay >= start_slip and best_root:
        root_cause = best_root
    else:
        root_cause = task_id

    chain = best_pred_chain + [task_id] if best_pred_chain else [task_id]
    analysis = Analysis(
        task_id=task_id,
        current_slippage=start_slip,
        inherited_delay=inherited_delay,
        local_delay=local_delay,
        root_cause=root_cause,
        chain=chain,
    )
    cache[task_id] = analysis
    return analysis


def projected_completion(tasks: Dict[str, Task], cache: Dict[str, Analysis]) -> date:
    final_id = "A100"
    analysis = analyze_task(final_id, tasks, cache)
    final_task = tasks[final_id]
    duration = final_task.actual_end - final_task.actual_start
    projected_start = final_task.plan_start + timedelta(days=analysis.current_slippage)
    return projected_start + duration


def print_report(target_id: str, tasks: Dict[str, Task], cache: Dict[str, Analysis]):
    analysis = analyze_task(target_id, tasks, cache)
    task = tasks[target_id]
    primary = analysis.root_cause or "None"
    chain_str = " -> ".join(analysis.chain)

    print("Root Cause Report")
    print(f"Task: {task.name} ({task.task_id})")
    print(f"Current Slippage: {analysis.current_slippage} days")
    print(f"Inherited Delay: {analysis.inherited_delay} days")
    print(f"Local Delay: {analysis.local_delay} days")
    print(f"Primary Bottleneck: {primary}")
    print(f"Chain of Impact: {chain_str}")


def main():
    parser = argparse.ArgumentParser(description="Delay Path Analysis for JSONL plans.")
    parser.add_argument(
        "--file",
        default="chart.jsonl",
        help="Path to the JSONL dataset (default: chart.jsonl).",
    )
    parser.add_argument(
        "--target",
        required=True,
        help="Target task ID to analyze (e.g., A44).",
    )
    parser.add_argument(
        "--today",
        help="Current date to fill missing Actual dates, format YYYY-MM-DD (e.g., 2025-06-01).",
    )
    args = parser.parse_args()

    today = (
        datetime.strptime(args.today, DATE_FMT).date()
        if args.today
        else date.today()
    )

    dataset_path = Path(args.file)
    if not dataset_path.exists():
        raise SystemExit(f"Dataset not found at {dataset_path}")

    tasks = load_tasks(dataset_path, today)
    cache: Dict[str, Analysis] = {}

    if args.target not in tasks:
        raise SystemExit(f"Task {args.target} not found in dataset.")

    print_report(args.target, tasks, cache)
    new_finish = projected_completion(tasks, cache)
    print(f"New Projected Completion Date for A100: {new_finish.isoformat()}")


if __name__ == "__main__":
    main()
