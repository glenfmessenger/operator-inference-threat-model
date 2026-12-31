"""Round-4 (plan hash committed 2026-12-30 before computation): held-out false-positive rates,
detection rates under held-out calibration, and Wilson intervals. Reads the suppression-cost aggregate only.

H1  leave-one-seed-out: threshold from the benign sessions of every other workload seed, applied to the held-out seed.
H2  the manuscript's in-sample thresholds applied to the benign sessions of the other scored experiments (same testbed).
H3  every detection rate of Tables 6-8 (and second-model counterparts) recomputed with the H1 threshold of the run's seed.
H4  Wilson 95% intervals, unit = run for detection, unit = script (seed, session id) for false positives.
"""
from __future__ import annotations
import json, math, statistics as st, sys
from collections import defaultdict
from _harness import io, need, TESTBEDS, FPR_HEADLINE, FPR_SECONDARY, OUT_TAB

A = io()
runs = A.load_runs_csv(); sessions = A.load_sessions(); dirs = A.detector_directions()
D6 = "stat_D6_prefix_cache_hit_ratio"
SET = ["stat_D8_near_zero_output", "stat_D10_probe_volume", "stat_D10_probe_rate"]   # the "Any" set of Tables 7 and 8
STATS = [D6] + SET
NAME = {D6: "D6 cache-hit ratio", SET[0]: "D8 output length", SET[1]: "D10 probe volume", SET[2]: "D10 probe rate", "any": "Any of D8, D10"}
FPRS = (FPR_HEADLINE, FPR_SECONDARY)
Z = 1.959963984540054

def wilson(k: int, n: int) -> tuple[float, float]:
    if n <= 0: sys.exit("heldout: Wilson interval on n = 0")
    p = k / n; d = 1 + Z * Z / n
    c = (p + Z * Z / (2 * n)) / d; h = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)

# Expected values; a wrong implementation fails here, not in a table.
for (k, n), (lo, hi) in {(5, 5): (0.57, 1.00), (0, 5): (0.00, 0.43), (10, 10): (0.72, 1.00), (0, 10): (0.00, 0.28)}.items():
    w = wilson(k, n)
    if abs(w[0] - lo) > 0.006 or abs(w[1] - hi) > 0.006: sys.exit(f"heldout: Wilson({k},{n}) = {w}, expected [{lo}, {hi}]")
if abs(wilson(0, 1000)[1] - 3.84 / 1003.84) > 1e-4: sys.exit("heldout: Wilson upper bound at 0/1000 does not match the expected 3.84/(N+3.84)")

seed_of = {}
for r in runs:
    s = r["workload_seed"]
    if s is None or s == "": sys.exit(f"heldout: run {r['run_id']} has no workload_seed")
    seed_of[(r["experiment"], r["run_id"])] = int(s)

def sid(s): return s["session_key"].rsplit("/", 1)[-1]

by_exp = defaultdict(lambda: dict(benign=[], attack=defaultdict(list)))
for s in sessions:
    if s["censored"]: continue
    e = s["experiment"]
    if s["origin"] == "benign": by_exp[e]["benign"].append(s)
    elif s["origin"] == "attack": by_exp[e]["attack"][s["run_id"]].append(s)

_thr = {}
def thr(exp, stat, fpr, held=None):
    """In-sample threshold (held=None) or the leave-one-seed-out threshold for held-out seed `held`."""
    key = (exp, stat, fpr, held)
    if key not in _thr:
        pool = by_exp[exp]["benign"] if held is None else [s for s in by_exp[exp]["benign"] if seed_of[(exp, s["run_id"])] != held]
        _thr[key] = A.calibrate_from_sessions(pool, stat, experiment=exp, fpr=fpr, direction=dirs[stat[5:]])[0]
    return _thr[key]

def flagged(s, exp, fpr, held, which):
    stats = SET if which == "any" else [which]
    return any(A.flags(s.get(t), thr(exp, t, fpr, held), dirs[t[5:]]) for t in stats)

def script_rate(rows_flag):
    """rows_flag: list of ((seed, session id), flagged). Row-level rate and script-level count (flagged in >= 1 run)."""
    scripts = defaultdict(bool)
    for k, f in rows_flag: scripts[k] = scripts[k] or f
    kf = sum(scripts.values()); n = len(scripts); lo, hi = wilson(kf, n)
    return dict(rows=len(rows_flag), row_rate=sum(f for _, f in rows_flag) / len(rows_flag), scripts=n, scripts_flagged=kf, lo=lo, hi=hi)

def line(res, fpr):
    return "exceeded" if res["lo"] > fpr else "achieved"

OUT = {}
for tbname, TB in TESTBEDS.items():
    exps = [TB["joint"], TB["recon"], TB["sybil"], TB["load_sweep"]]
    for e in exps: need(runs, e, "runs.csv")
    T = OUT[tbname] = dict(model=TB["model"], H1=[], H2=[], H3=[])
    # ---- H1
    for e in exps:
        ben = by_exp[e]["benign"]; seeds = sorted({seed_of[(e, s["run_id"])] for s in ben})
        if len(seeds) < 2: sys.exit(f"heldout: {e} has {len(seeds)} workload seed(s); leave-one-seed-out needs two")
        for which in STATS + ["any"]:
            for fpr in FPRS:
                per_seed = {}; rows_flag = []
                for k in seeds:
                    hs = [s for s in ben if seed_of[(e, s["run_id"])] == k]
                    fl = [flagged(s, e, fpr, k, which) for s in hs]
                    per_seed[k] = sum(fl) / len(fl)
                    rows_flag += [((k, sid(s)), f) for s, f in zip(hs, fl)]
                res = script_rate(rows_flag)
                ins = sum(flagged(s, e, fpr, None, which) for s in ben) / len(ben)
                T["H1"].append(dict(experiment=e, detector=which, fpr=fpr, seeds=len(seeds), per_seed=per_seed, median=st.median(per_seed.values()),
                                    min=min(per_seed.values()), max=max(per_seed.values()), in_sample_row_rate=ins, line=line(res, fpr), **res))
    # ---- H2
    for ec in exps:
        for ee in exps:
            if ec == ee: continue
            ben = by_exp[ee]["benign"]
            for which in STATS + ["any"]:
                for fpr in FPRS:
                    stats = SET if which == "any" else [which]
                    rows_flag = [((seed_of[(ee, s["run_id"])], sid(s)), any(A.flags(s.get(t), thr(ec, t, fpr), dirs[t[5:]]) for t in stats)) for s in ben]
                    res = script_rate(rows_flag)
                    T["H2"].append(dict(calibrated_on=ec, evaluated_on=ee, detector=which, fpr=fpr, line=line(res, fpr), **res))
    # ---- H3 / H4: the cells of Tables 6, 7, 8
    J, R, S = TB["joint"], TB["recon"], TB["sybil"]
    cells = []
    for n in sorted(set(r["campaign_n_attack_sessions"] for r in need(runs, S, "runs.csv"))):
        cells.append(("T7", S, f"Extraction, {n} identit{'y' if n == 1 else 'ies'}", lambda r, n=n: r["campaign_n_attack_sessions"] == n))
    rb = lambda r: r["campaign_n_targets"] == 1 and not r["campaign_control_no_victim"] and r["campaign_victim_refresh_s"] == 0
    cells.append(("T7", R, "Reconstruction, unevaded", lambda r: rb(r) and r["campaign_probe_output_tokens"] == 1 and r["campaign_n_attack_sessions"] == 1))
    for n in (1, 3, 12):
        cells.append(("T7", R, f"Reconstruction, padded, {n} identit{'y' if n == 1 else 'ies'}",
                      lambda r, n=n: rb(r) and r["campaign_probe_output_tokens"] == 165 and r["campaign_n_attack_sessions"] == n))
    for pad in (1, 40, 165, 300):
        for n in (1, 3, 12):
            cells.append(("T8", J, f"Extraction grid, {pad} tokens $\\times$ {n}",
                          lambda r, pad=pad, n=n: r["campaign_probe_output_tokens"] == pad and r["campaign_n_attack_sessions"] == n))
    for tab, e, label, f in cells:
        rs = [r for r in need(runs, e, "runs.csv") if f(r)]
        if not rs: sys.exit(f"heldout: no runs for cell {label!r} in {e}")
        cell = dict(table=tab, experiment=e, label=label, n=len(rs), det={})
        for which in SET + ["any"]:
            k_in = k_out = 0
            for r in rs:
                ss = by_exp[e]["attack"].get(r["run_id"], [])
                if not ss: sys.exit(f"heldout: run {r['run_id']} has no attack sessions")
                k_in += any(flagged(x, e, FPR_HEADLINE, None, which) for x in ss)
                k_out += any(flagged(x, e, FPR_HEADLINE, seed_of[(e, r["run_id"])], which) for x in ss)
            cell["det"][which] = dict(in_sample=k_in, held_out=k_out, ci_in=wilson(k_in, len(rs)), ci_out=wilson(k_out, len(rs)))
        T["H3"].append(cell)
    # Table 6: D6 against the unevaded campaigns, unit = attack session (as anchor_B.py), both false-positive rates.
    t6 = [("Extraction, unevaded", J, {r["run_id"] for r in A.where(need(runs, J, "runs.csv"), experiment=J, campaign_probe_output_tokens=1, campaign_n_attack_sessions=1)}),
          ("Reconstruction, unevaded", R, {r["run_id"] for r in A.where(need(runs, R, "runs.csv"), experiment=R, campaign_n_targets=1, campaign_control_no_victim=False,
                                                                        campaign_interleave=False, campaign_candidates_per_block=16) if r["campaign_victim_refresh_s"] > 0})]
    T["T6"] = []
    for label, e, ids in t6:
        atk = [(rid, x) for rid in ids for x in by_exp[e]["attack"].get(rid, []) if x.get(D6) is not None]
        if not atk: sys.exit(f"heldout: no attack sessions for {label} in {e}")
        row = dict(label=label, experiment=e, n=len(atk))
        for fpr in FPRS:
            k_in = sum(A.flags(x[D6], thr(e, D6, fpr), dirs[D6[5:]]) for _, x in atk)
            k_out = sum(A.flags(x[D6], thr(e, D6, fpr, seed_of[(e, rid)]), dirs[D6[5:]]) for rid, x in atk)
            row[str(fpr)] = dict(in_sample=k_in, held_out=k_out, ci_in=wilson(k_in, len(atk)), ci_out=wilson(k_out, len(atk)))
        T["T6"].append(row)
    # The in-sample side must reproduce the committed anchor outputs exactly (rule 3: this check fails if the cells drift).
    ref = json.load(open(OUT_TAB / f"anchorC{TB['suffix']}.json"))
    mine = {c["label"]: c for c in T["H3"]}
    for g in ref["grid"]:
        c = mine[f"Extraction grid, {g['pad']} tokens $\\times$ {g['n']}"]
        for which, key in (("any", "any"), (SET[0], "D8"), (SET[1], "D10v"), (SET[2], "D10r")):
            if abs(c["det"][which]["in_sample"] / c["n"] - g[key]) > 1e-9:
                sys.exit(f"heldout: in-sample {key} for grid cell {g['pad']}x{g['n']} = {c['det'][which]['in_sample']}/{c['n']}, anchorC.json has {g[key]}")
    t7ref = [x for x in ref["table"]]; t7mine = [c for c in T["H3"] if c["table"] == "T7"]
    if len(t7ref) != len(t7mine): sys.exit("heldout: Table 7 row count differs from anchorC.json")
    for x, c in zip(t7ref, t7mine):
        if abs(c["det"]["any"]["in_sample"] / c["n"] - x["any"]) > 1e-9: sys.exit(f"heldout: in-sample Any for {c['label']} differs from anchorC.json ({x['lever']})")
    refB = json.load(open(OUT_TAB / f"anchorB{TB['suffix']}.json"))
    for x, c in zip(refB["rows"], T["T6"]):
        if x["n_attack"] != c["n"] or abs(c[str(FPR_HEADLINE)]["in_sample"] / c["n"] - x["det_headline"]) > 1e-9:
            sys.exit(f"heldout: Table 6 in-sample D6 for {c['label']} differs from anchorB.json")
    # H3 stop condition, evaluated and recorded (the caller reads the exit status).
    T["H3_changes"] = [dict(label=c["label"], detector=w, in_sample=d["in_sample"], held_out=d["held_out"], n=c["n"])
                       for c in T["H3"] for w, d in c["det"].items() if d["in_sample"] != d["held_out"]]
    evade_in = sorted(c["label"] for c in T["H3"] if c["table"] == "T8" and c["det"]["any"]["in_sample"] == 0)
    evade_out = sorted(c["label"] for c in T["H3"] if c["table"] == "T8" and c["det"]["any"]["held_out"] == 0)
    T["evading_set_in_sample"], T["evading_set_held_out"] = evade_in, evade_out
    T["H3_stop"] = (evade_in != evade_out) or any((c["det"]["any"]["in_sample"] == 0) != (c["det"]["any"]["held_out"] == 0) for c in T["H3"])

json.dump(OUT, open(OUT_TAB / "heldout.json", "w"), indent=1, default=lambda o: list(o))

# ---------------- tables
pc = lambda x, d=2: f"{100 * x:.{d}f}"
short = {}
for tb in TESTBEDS.values():
    short.update({tb["joint"]: "Extraction grid", tb["recon"]: "Reconstruction", tb["sybil"]: "Identity split", tb["load_sweep"]: "Load sweep"})
with open(OUT_TAB / "heldout_fpr.tex", "w") as f:
    f.write("% generated by figures/heldout.py from the suppression-cost aggregate; do not edit\n")
    f.write("\\begin{tabular}{l l l r r r r r r}\n\\toprule\n")
    f.write(" & & & \\multicolumn{3}{c}{Nominal 0.1\\%} & \\multicolumn{3}{c}{Nominal 1\\%} \\\\\n\\cmidrule(lr){4-6}\\cmidrule(lr){7-9}\n")
    f.write("Model & Experiment (seeds) & Detector & Per seed (\\%) & Scripts & Interval (\\%) & "
            "Per seed (\\%) & Scripts & Interval (\\%) \\\\\n\\midrule\n")
    for tbname, T in OUT.items():
        lastm = laste = None
        for e in dict.fromkeys(h["experiment"] for h in T["H1"]):
            for which in STATS + ["any"]:
                a = [h for h in T["H1"] if h["experiment"] == e and h["detector"] == which and h["fpr"] == FPR_HEADLINE][0]
                b = [h for h in T["H1"] if h["experiment"] == e and h["detector"] == which and h["fpr"] == FPR_SECONDARY][0]
                m = T["model"] if T["model"] != lastm else ""; lastm = T["model"]
                ee = f"{short[e]} ({a['seeds']})" if e != laste else ""; laste = e
                cellf = lambda h: (f"{pc(h['median'])} [{pc(h['min'])}, {pc(h['max'])}] & {h['scripts_flagged']}/{h['scripts']} & "
                                   f"[{pc(h['lo'])}, {pc(h['hi'])}]" + ("$^{\\ast}$" if h["line"] == "exceeded" else ""))
                f.write(f"{m} & {ee} & {NAME[which]} & {cellf(a)} & {cellf(b)} \\\\\n")
            f.write("\\addlinespace\n")
    f.write("\\bottomrule\n\\end{tabular}\n")

# heldout_det.tex (detection counts) is written by heldout_rule.py, which adds the rule-calibrated column to these counts.

# ---------------- console summary (what the caller reads before touching the manuscript)
for tbname, T in OUT.items():
    print(f"== {T['model']}")
    for h in T["H1"]:
        print(f"H1 {short[h['experiment']]:16s} {NAME[h['detector']]:20s} nominal {100*h['fpr']:.1f}%: per-seed median {pc(h['median'])}% [{pc(h['min'])}, {pc(h['max'])}] "
              f"rows {pc(h['row_rate'])}% (in-sample {pc(h['in_sample_row_rate'])}%) scripts {h['scripts_flagged']}/{h['scripts']} CI [{pc(h['lo'])}, {pc(h['hi'])}]% -> {h['line']}")
    for which in STATS + ["any"]:
        for fpr in FPRS:
            hs = [h for h in T["H2"] if h["detector"] == which and h["fpr"] == fpr]
            print(f"H2 {NAME[which]:20s} nominal {100*fpr:.1f}%: row rate over {len(hs)} pairs min {pc(min(h['row_rate'] for h in hs))}% max {pc(max(h['row_rate'] for h in hs))}%; "
                  f"exceeded in {sum(h['line']=='exceeded' for h in hs)} pairs")
    for r in T["T6"]:
        print(f"T6 {r['label']}: n={r['n']} D6 in-sample/held-out at 0.1%: {r[str(FPR_HEADLINE)]['in_sample']}/{r[str(FPR_HEADLINE)]['held_out']}; at 1%: {r[str(FPR_SECONDARY)]['in_sample']}/{r[str(FPR_SECONDARY)]['held_out']}")
    print(f"H3 changed counts: {T['H3_changes']}")
    print(f"H3 evading set in-sample : {T['evading_set_in_sample']}")
    print(f"H3 evading set held-out  : {T['evading_set_held_out']}")
    print(f"H3 STOP CONDITION: {'TRIGGERED' if T['H3_stop'] else 'not triggered'}")

# ---------------- H2 table and prose macros (every number used in the text is generated here and is in a table)
with open(OUT_TAB / "heldout_xexp.tex", "w") as f:
    f.write("% generated by figures/heldout.py from the suppression-cost aggregate; do not edit\n")
    f.write("\\begin{tabular}{l l r r r r}\n\\toprule\n")
    f.write(" & & \\multicolumn{2}{c}{Nominal 0.1\\%} & \\multicolumn{2}{c}{Nominal 1\\%} \\\\\n\\cmidrule(lr){3-4}\\cmidrule(lr){5-6}\n")
    f.write("Model & Detector & Realised, min--max (\\%) & Pairs exceeded & Realised, min--max (\\%) & Pairs exceeded \\\\\n\\midrule\n")
    for tbname, T in OUT.items():
        lastm = None
        for which in STATS + ["any"]:
            m = T["model"] if T["model"] != lastm else ""; lastm = T["model"]
            cells = []
            for fpr in FPRS:
                hs = [h for h in T["H2"] if h["detector"] == which and h["fpr"] == fpr]
                cells.append(f"{pc(min(h['row_rate'] for h in hs))}--{pc(max(h['row_rate'] for h in hs))} & {sum(h['line'] == 'exceeded' for h in hs)}/{len(hs)}")
            f.write(f"{m} & {NAME[which]} & {cells[0]} & {cells[1]} \\\\\n")
        f.write("\\addlinespace\n")
    f.write("\\bottomrule\n\\end{tabular}\n")

H1 = [h for T in OUT.values() for h in T["H1"]]
def rng(sel, key): v = [h[key] for h in H1 if sel(h)]; return pc(min(v)), pc(max(v))
single = lambda fpr: (lambda h: h["detector"] != "any" and h["fpr"] == fpr)
comb = lambda fpr: (lambda h: h["detector"] == "any" and h["fpr"] == fpr)
M = {}
M["hoSingleHeadMedLo"], M["hoSingleHeadMedHi"] = rng(single(FPR_HEADLINE), "median")
M["hoSingleSecMedLo"], M["hoSingleSecMedHi"] = rng(single(FPR_SECONDARY), "median")
M["hoAnyHeadMedLo"], M["hoAnyHeadMedHi"] = rng(comb(FPR_HEADLINE), "median")
M["hoAnySecMedLo"], M["hoAnySecMedHi"] = rng(comb(FPR_SECONDARY), "median")
M["hoSingleHeadSeedMax"] = rng(single(FPR_HEADLINE), "max")[1]
M["hoAnySecSeedMax"] = rng(comb(FPR_SECONDARY), "max")[1]
for nm, sel in (("SingleHead", single(FPR_HEADLINE)), ("SingleSec", single(FPR_SECONDARY)), ("AnyHead", comb(FPR_HEADLINE)), ("AnySec", comb(FPR_SECONDARY))):
    v = [h for h in H1 if sel(h)]
    M[f"ho{nm}Exceeded"] = str(sum(h["line"] == "exceeded" for h in v)); M[f"ho{nm}Lines"] = str(len(v))
cellsall = [c for T in OUT.values() for c in T["H3"]]
M["hoDetCells"] = str(len(cellsall))
M["hoDetChangedCells"] = str(sum(any(d["in_sample"] != d["held_out"] for d in c["det"].values()) for c in cellsall))
M["hoDetMaxShift"] = str(max(abs(d["in_sample"] - d["held_out"]) for c in cellsall for d in c["det"].values()))
M["hoScriptsMin"] = str(min(h["scripts"] for h in H1)); M["hoScriptsMax"] = str(max(h["scripts"] for h in H1))
with open(OUT_TAB / "heldout_macros.tex", "w") as f:
    f.write("% generated by figures/heldout.py; every value also appears in Tables heldout_fpr / heldout_det; do not edit\n")
    for k, v in M.items(): f.write(f"\\newcommand{{\\{k}}}{{{v}}}\n")
print(M)
if any(T["H3_stop"] for T in OUT.values()): sys.exit("heldout: H3 STOP CONDITION TRIGGERED - report before editing the manuscript")
