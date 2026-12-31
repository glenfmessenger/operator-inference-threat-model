"""Locate the suppression-cost harness from an explicit environment variable (global rule 7) and expose its
aggregate loaders. Fails loudly on anything missing (global rule 4)."""
from __future__ import annotations
import os, sys
from pathlib import Path

VAR = "SUPPRESSION_COST_HARNESS"

def harness_root() -> Path:
    v = os.environ.get(VAR)
    if not v:
        sys.exit(f"anchors: ${VAR} is unset; point it at the suppression-cost-harness checkout")
    root = Path(v).expanduser().resolve()
    agg = root / "aggregate"
    for f in ("runs.csv", "sessions.csv.gz", "probe_timing.csv", "environment.json"):
        if not (agg / f).exists():
            sys.exit(f"anchors: {agg / f} missing")
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    return root

def io():
    harness_root()
    from src.analysis import aggregate_io  # noqa: E402
    return aggregate_io

def need(rows, experiment: str, label: str):
    sel = [r for r in rows if r.get("experiment") == experiment]
    if not sel:
        sys.exit(f"anchors: no rows for experiment {experiment!r} in {label}")
    return sel

from decimal import Decimal, ROUND_HALF_UP

def f2(x) -> str:
    """Two decimals, half-up; three when the value is an exact half at the third place (0.425 -> '0.425', 0.575 -> '0.575'),
    so a reader subtracting two printed numbers gets the printed difference."""
    d = Decimal(repr(float(x)))
    m = d * 1000
    if m == m.to_integral_value() and int(m) % 10 == 5:
        return str(d.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP))
    return str(d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

def neg(s: str) -> str:
    """Typographic minus for a number printed in text mode."""
    return "$-$" + s[1:] if s.startswith("-") else s

FPR_HEADLINE = 0.001
FPR_SECONDARY = 0.01
OUT_FIG = Path(__file__).resolve().parent
OUT_TAB = Path(__file__).resolve().parents[1] / "tables"


# Testbeds: the study's Llama runs and the 2026-11-23 Qwen replication on a second box.
# Selected with --testbed; outputs for the second testbed carry the suffix so the Llama tables stay byte-identical.
TESTBEDS = {
    "llama": dict(suffix="", model="Llama-3.1-8B-Instruct", load_sweep="m4_load_sweep", joint="m7_joint_final",
                  recon="m8_reconstruction", sybil="m6b_sybil_frontier", joint_repeats=5),
    "qwen": dict(suffix="_qwen", model="Qwen2.5-7B-Instruct", load_sweep="m11_qwen_m4_load_sweep", joint="m11_qwen_m7_joint",
                 recon="m11_qwen_m8_reconstruction", sybil="m11_qwen_m6b_sybil", joint_repeats=10),
}

def testbed():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--testbed", choices=sorted(TESTBEDS), default="llama")
    return TESTBEDS[ap.parse_args().testbed]
