"""Reporting layer: export logs, statistics and configuration as CSV or JSON.

The file extension chosen by the user (.csv / .json) selects the format.
"""
from __future__ import annotations

import csv
import json
import time
from pathlib import Path
from typing import Iterable, List

from .benchmark import BenchmarkResult


def _fmt(path: str) -> str:
    return "json" if Path(path).suffix.lower() == ".json" else "csv"


def _write_csv(path: str, fieldnames: List[str], rows: Iterable[dict]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _write_json(path: str, data) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, default=str)


# ----------------------------------------------------------------------- logs
def log_rows(sims) -> List[dict]:
    return [{"simulation": s.NAME, "time_s": round(e.timestamp, 3), "source": e.source,
             "level": e.level, "message": e.message}
            for s in sims for e in s.monitor.events]


def export_logs(sims, path: str) -> str:
    rows = log_rows(sims)
    if _fmt(path) == "json":
        _write_json(path, rows)
    else:
        _write_csv(path, ["simulation", "time_s", "source", "level", "message"], rows)
    return path


# ----------------------------------------------------------------- statistics
STAT_FIELDS = ["kind", "simulation", "strategy", "status", "execution_time_s", "avg_wait_s",
               "max_wait_s", "throughput_ops_s", "completed_ops", "starvation_events",
               "deadlocks", "notes"]


def statistics_rows(sims, results: List[BenchmarkResult]) -> List[dict]:
    rows = []
    for s in sims:
        st = s.stats()
        rows.append({"kind": "live", "simulation": s.NAME, "strategy": "", "status": st["status"],
                     "execution_time_s": round(st["elapsed"], 3), "avg_wait_s": round(st["avg_wait"], 3),
                     "max_wait_s": round(st["max_wait"], 3), "throughput_ops_s": round(st["throughput"], 2),
                     "completed_ops": st["completed"], "starvation_events": st["starvation_events"],
                     "deadlocks": st["deadlocks"], "notes": st["notes"]})
    for r in results:
        rows.append({"kind": "benchmark", "simulation": r.suite, "strategy": r.label,
                     "status": "finished" if r.finished else "did not finish",
                     "execution_time_s": r.execution_time, "avg_wait_s": r.avg_wait,
                     "max_wait_s": r.max_wait, "throughput_ops_s": r.throughput,
                     "completed_ops": r.completed, "starvation_events": r.starvation_events,
                     "deadlocks": r.deadlocks, "notes": r.notes})
    return rows


def export_statistics(sims, results, path: str) -> str:
    rows = statistics_rows(sims, results)
    if _fmt(path) == "json":
        _write_json(path, rows)
    else:
        _write_csv(path, STAT_FIELDS, rows)
    return path


# -------------------------------------------------------------- configuration
def export_configuration(sims, path: str) -> str:
    if _fmt(path) == "json":
        _write_json(path, {s.NAME: s.get_config() for s in sims})
    else:
        rows = [{"simulation": s.NAME, "parameter": k, "value": v}
                for s in sims for k, v in s.get_config().items()]
        _write_csv(path, ["simulation", "parameter", "value"], rows)
    return path


# ------------------------------------------------------------------ everything
def export_full_report(sims, results, path: str) -> str:
    report = {
        "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
        "configuration": {s.NAME: s.get_config() for s in sims},
        "statistics": statistics_rows(sims, results),
        "deadlocks": {s.NAME: s.monitor.deadlocks for s in sims},
        "starvation_events": {s.NAME: s.monitor.starvation_events for s in sims},
        "logs": log_rows(sims),
    }
    _write_json(path, report)
    return path
