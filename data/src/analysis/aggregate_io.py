"""Reading the aggregated dataset. The only input any figure or table may use.

Figures and final tables read ``aggregate/``, never ``results/``. The raw
records do not outlive the machine that produced them, so an analysis that
reaches for one is an analysis that stops working — and stops working silently,
on someone else's computer, months later.

Types are restored on load. CSV has no types, and a ``loc_turnover`` read as the
string ``"0.72"`` compares, sorts and averages wrongly in ways that look like
results rather than like bugs. Empty strings become ``None`` rather than ``0.0``:
a detector that declined to score a session has no opinion, which is not the
same as a low score, and zero-filling would quietly move every threshold.
"""

from __future__ import annotations

import csv
import gzip
import json
import math
from pathlib import Path
from typing import Any, Iterable

AGGREGATE = Path(__file__).resolve().parents[2] / "aggregate"

#: Columns that must stay strings even though they look numeric.
_TEXT = frozenset({
    "run_id", "experiment", "config_fingerprint", "git_sha", "model",
    "vllm_version", "torch_version", "gpu", "sybil_regime", "status",
    "applied_patches", "session_key", "origin", "prefix_id", "target_id",
    "replay_dataset_path", "workload_dataset_path", "topology_substitution",
    "recovery_exhausted_at",
})


def _coerce(key: str, value: str) -> Any:
    if value == "":
        return None
    if key in _TEXT:
        return value
    if value in ("True", "False"):
        return value == "True"
    try:
        f = float(value)
    except ValueError:
        return value
    return int(f) if f.is_integer() and abs(f) < 2**53 and "." not in value else f


def _read(path: Path, opener=open) -> list[dict[str, Any]]:
    if not path.exists():
        raise FileNotFoundError(
            f"{path} is missing. The aggregated dataset is what the paper is "
            "built from; rebuild it with scripts/build_aggregate.py on a "
            "machine that still has results/.")
    with opener(path, "rt", newline="") as fh:
        return [{k: _coerce(k, v) for k, v in row.items()}
                for row in csv.DictReader(fh)]


def load_runs_csv() -> list[dict[str, Any]]:
    return _read(AGGREGATE / "runs.csv")


def load_probes() -> list[dict[str, Any]]:
    return _read(AGGREGATE / "probes.csv")


def load_sessions() -> list[dict[str, Any]]:
    return _read(AGGREGATE / "sessions.csv.gz", opener=gzip.open)


def load_probe_timing() -> list[dict[str, Any]]:
    """Per-probe timing: one row per probe, with the hit/miss answer and TTFT.

    Built from the raw archive by ``scripts/build_probe_timing.py``. The rest of
    the aggregate stores per-session statistics, which cannot answer whether the
    attack was runnable over the external timing channel; this can.
    """
    rows = _read(AGGREGATE / "probe_timing.csv")
    for r in rows:
        # "True"/"False" round-trip as bools via _coerce, but an empty
        # distinction (a probe with no recorded prefix size) must stay None.
        if r.get("hit") not in (True, False):
            raise ValueError(f"probe_timing.csv: non-boolean hit {r.get('hit')!r}")
    return rows


def load_environment() -> dict[str, Any]:
    return json.loads((AGGREGATE / "environment.json").read_text())


def where(rows: Iterable[dict], **eq: Any) -> list[dict[str, Any]]:
    """Rows matching every key=value. Values may be a set for membership."""
    out = []
    for r in rows:
        if all(r.get(k) in v if isinstance(v, (set, frozenset))
               else r.get(k) == v for k, v in eq.items()):
            out.append(r)
    return out


def group(rows: Iterable[dict], key: str) -> dict[Any, list[dict[str, Any]]]:
    out: dict[Any, list[dict]] = {}
    for r in rows:
        out.setdefault(r.get(key), []).append(r)
    return dict(sorted(out.items(), key=lambda kv: (kv[0] is None, kv[0])))


def calibrate_from_sessions(sessions: list[dict], stat: str, *,
                            experiment: str, fpr: float,
                            direction: str) -> tuple[float, int]:
    """Reproduce a detector threshold from stored per-session statistics.

    This is the whole detector pipeline: calibration is a quantile of the
    benign statistics, so storing the statistics rather than the detection
    rates is what lets the operating point be moved after the fact.

    Censored sessions are excluded, matching ``drop_censored``. They are
    truncated by the end of a run rather than by anything a user did, and
    including them collapses a low-direction threshold onto their zeros.
    """
    vals = sorted(
        r[stat] for r in sessions
        if r["experiment"] == experiment and r["origin"] == "benign"
        and not r["censored"] and r.get(stat) is not None)
    if not vals:
        raise ValueError(f"no benign {stat} values for {experiment!r}")
    # Index convention copied from Detector.calibrate, not re-derived. An
    # off-by-one here would move every threshold in the paper by one benign
    # session and would look like a result rather than a discrepancy.
    n = len(vals)
    if direction == "high":
        idx = min(n - 1, max(0, int(math.ceil((1 - fpr) * n)) - 1))
    else:
        idx = min(n - 1, max(0, int(math.floor(fpr * n))))
    return float(vals[idx]), n


def flags(value: float | None, threshold: float, direction: str) -> bool:
    if value is None:
        return False
    return value > threshold if direction == "high" else value < threshold


def detector_directions() -> dict[str, str]:
    return {d["name"]: d["direction"] for d in load_environment()["detectors"]}
