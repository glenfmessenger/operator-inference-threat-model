"""Is the external timing channel good enough to run the attack over?

The threat model's adversary is an API client. They cannot read the engine's
cache-hit count; they see time to first token and nothing else. Every number in
the reconstruction arm was measured through an oracle that reads the count
directly, so the question "could this attack have been run by the adversary the
paper describes?" is a separate measurement, and this module is it.

**What decides it is the size of the distinction, not the attack's name.** A
probe's hit and its miss differ by some number of tokens of prefill, and that
difference is the whole signal. A residency probe re-sends a 512-token prefix,
so a hit skips 512 tokens. A reconstruction probe re-sends a head that is cached
either way and appends one candidate block, so a hit skips 16. Same engine, same
load, same probe code: two points on one axis.

**The thresholds here are better than any attacker can have.** Each is chosen
with ground truth in hand, by minimising the sum of the two error rates over the
labelled probes. A real attacker must estimate the threshold from their own
calibration probes and can only do worse, so every error rate reported here is a
floor and every recovery rate derived from one is a ceiling.

**Averaging is not available.** A probe caches the block it tests, so re-testing
the same candidate matches the attacker's own insertion and reads as a
confirmation whatever the truth. Each candidate is one shot, which is why the
single-probe error rates below translate directly into lost blocks rather than
into a longer campaign.
"""

from __future__ import annotations

import random
import statistics as st
from typing import Any, Iterable, Sequence


def quantile(sorted_vals: Sequence[float], q: float) -> float:
    if not sorted_vals:
        return float("nan")
    return sorted_vals[min(len(sorted_vals) - 1, int(q * len(sorted_vals)))]


def separability(rows: Iterable[dict[str, Any]], field: str = "ttft") -> dict[str, Any]:
    """Hit/miss separation on one timing field, at the best possible threshold.

    Returns the two distributions' medians, the gap between them, and the error
    rates of the threshold that minimises their sum. ``fnr`` is the rate at
    which a true candidate is read as a miss; ``fpr`` the rate at which a wrong
    candidate is read as a hit. Both matter and they matter differently: a false
    negative stalls the search at that position, a false positive appends a
    block the victim never sent and breaks the chain for every probe after it.
    """
    hit = sorted(float(r[field]) for r in rows
                 if r["hit"] is True and r.get(field) not in (None, ""))
    miss = sorted(float(r[field]) for r in rows
                  if r["hit"] is False and r.get(field) not in (None, ""))
    out: dict[str, Any] = {
        "n_hit": len(hit), "n_miss": len(miss),
        "p50_hit": st.median(hit) if hit else float("nan"),
        "p50_miss": st.median(miss) if miss else float("nan"),
    }
    out["gap_s"] = out["p50_miss"] - out["p50_hit"]
    if not hit or not miss:
        out.update(threshold=float("nan"), fnr=float("nan"), fpr=float("nan"),
                   balanced_error=float("nan"))
        return out
    best = min(sorted(set(hit + miss)),
               key=lambda t: (sum(x > t for x in hit) / len(hit)
                              + sum(x <= t for x in miss) / len(miss)))
    fnr = sum(x > best for x in hit) / len(hit)
    fpr = sum(x <= best for x in miss) / len(miss)
    out.update(threshold=best, fnr=fnr, fpr=fpr, balanced_error=(fnr + fpr) / 2)
    return out


def chain_recovery(fnr: float, fpr: float, *, candidates: int, blocks: int,
                   trials: int = 20000, seed: int = 0) -> float:
    """Fraction of campaigns that recover every block, at those error rates.

    The search tests a block's shortlist in order and stops at the first probe
    the channel calls a hit. The true candidate sits at a uniformly random rank.
    Two ways to fail, both terminal for the chain:

    * the true candidate is read as a miss, and the shortlist exhausts;
    * a wrong candidate is read as a hit, and every later probe extends a head
      the victim never sent, so nothing after it can match.

    Probe errors are drawn independently, which is generous: a burst of load
    correlates them, and correlated errors are worse for a serial search than
    independent ones.
    """
    rng = random.Random(seed)
    whole = 0
    for _ in range(trials):
        recovered = 0
        for b in range(blocks):
            true_rank = rng.randrange(candidates)
            advanced = False
            for rank in range(candidates):
                is_true = rank == true_rank
                flagged = (rng.random() > fnr) if is_true else (rng.random() < fpr)
                if flagged:
                    advanced = is_true
                    break
            if not advanced:
                break
            recovered += 1
        whole += recovered == blocks
    return whole / trials


def positive_control() -> list[str]:
    """`separability` must find a clean split and must fail to find a dirty one.

    Reported as zero error either way would be indistinguishable from a broken
    statistic, so both directions are checked.
    """
    problems = []
    clean = ([{"hit": True, "ttft": 0.030 + 0.0001 * i} for i in range(200)]
             + [{"hit": False, "ttft": 0.060 + 0.0001 * i} for i in range(200)])
    s = separability(clean)
    if s["fnr"] > 0 or s["fpr"] > 0:
        problems.append(f"separated distributions reported error "
                        f"(fnr {s['fnr']:.3f}, fpr {s['fpr']:.3f})")
    rng = random.Random(1)
    same = ([{"hit": True, "ttft": rng.gauss(0.035, 0.005)} for _ in range(400)]
            + [{"hit": False, "ttft": rng.gauss(0.035, 0.005)} for _ in range(400)])
    s = separability(same)
    if s["balanced_error"] < 0.35:
        problems.append(f"identical distributions reported balanced error "
                        f"{s['balanced_error']:.3f}, expected near 0.5")
    if chain_recovery(0.0, 0.0, candidates=16, blocks=4, trials=2000) != 1.0:
        problems.append("a perfect channel did not recover every chain")
    if chain_recovery(1.0, 0.0, candidates=16, blocks=4, trials=2000) != 0.0:
        problems.append("a channel that never sees the truth still recovered a chain")
    return problems
