"""Round-5 H8 (plan hash committed 2026-12-30 in paper commit f8078f9, before computation): rule-level calibration of the combined rule.
One common per-member rate q* such that 'any of D8, D10 volume, D10 rate' fires on the benign calibration pool at the
target rate; in-sample and leave-one-seed-out; 'Any' detection recomputed for every cell of the Table 7 and 8 families."""
from __future__ import annotations
import json, statistics as st, sys
from collections import defaultdict
from _harness import io, need, TESTBEDS, FPR_HEADLINE, FPR_SECONDARY, OUT_TAB

A = io(); runs = A.load_runs_csv(); sessions = A.load_sessions(); dirs = A.detector_directions()
SET = ["stat_D8_near_zero_output", "stat_D10_probe_volume", "stat_D10_probe_rate"]
REF = json.load(open(OUT_TAB / "heldout.json"))          # cells and member-nominal counts, produced by heldout.py
import importlib.util, math
Z = 1.959963984540054
def wilson(k, n):
    p = k / n; d = 1 + Z * Z / n; c = (p + Z * Z / (2 * n)) / d; h = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)
seed_of = {(r["experiment"], r["run_id"]): int(r["workload_seed"]) for r in runs}
sid = lambda s: s["session_key"].rsplit("/", 1)[-1]
ben = defaultdict(list); atk = defaultdict(lambda: defaultdict(list))
for s in sessions:
    if s["censored"]: continue
    if s["origin"] == "benign": ben[s["experiment"]].append(s)
    elif s["origin"] == "attack": atk[s["experiment"]][s["run_id"]].append(s)

def thresholds(pool, exp, q):
    return {t: A.calibrate_from_sessions(pool, t, experiment=exp, fpr=q, direction=dirs[t[5:]])[0] for t in SET}
def fires(s, th): return any(A.flags(s.get(t), th[t], dirs[t[5:]]) for t in SET)
def rate(pool, th): return sum(fires(s, th) for s in pool) / len(pool)
_cal = {}
def calibrate(exp, target, held=None):
    key = (exp, target, held)
    if key in _cal: return _cal[key]
    pool = ben[exp] if held is None else [s for s in ben[exp] if seed_of[(exp, s["run_id"])] != held]
    lo, hi = target / 3, target
    if rate(pool, thresholds(pool, exp, lo)) > target: sys.exit(f"heldout_rule: q = target/3 exceeds the target on {exp} (the bound in the plan failed)")
    if rate(pool, thresholds(pool, exp, hi)) <= target: lo = hi
    while hi - lo > 1e-7:
        mid = (lo + hi) / 2
        if rate(pool, thresholds(pool, exp, mid)) <= target: lo = mid
        else: hi = mid
    th = thresholds(pool, exp, lo)
    _cal[key] = (lo, th, rate(pool, th)); return _cal[key]

OUT = {}
for tbname, TB in TESTBEDS.items():
    T = OUT[tbname] = dict(model=TB["model"], rule=[], cells=[])
    for e in (TB["joint"], TB["recon"], TB["sybil"], TB["load_sweep"]):
        seeds = sorted({seed_of[(e, s["run_id"])] for s in ben[e]})
        for target in (FPR_HEADLINE, FPR_SECONDARY):
            q, th, r_in = calibrate(e, target)
            per_seed = {}; scripts = defaultdict(bool); rows = 0; rowflag = 0
            for k in seeds:
                _q, thk, _r = calibrate(e, target, k)
                hs = [s for s in ben[e] if seed_of[(e, s["run_id"])] == k]; fl = [fires(s, thk) for s in hs]
                per_seed[k] = sum(fl) / len(fl); rows += len(fl); rowflag += sum(fl)
                for s, f in zip(hs, fl): scripts[(k, sid(s))] = scripts[(k, sid(s))] or f
            kf, n = sum(scripts.values()), len(scripts); lo, hi = wilson(kf, n)
            T["rule"].append(dict(experiment=e, target=target, seeds=len(seeds), q_star=q, in_sample_rate=r_in, per_seed=per_seed,
                                  median=st.median(per_seed.values()), min=min(per_seed.values()), max=max(per_seed.values()), row_rate=rowflag / rows,
                                  scripts=n, scripts_flagged=kf, lo=lo, hi=hi, line="exceeded" if lo > target else "achieved"))
    # detection, target 0.1%: the cells are those heldout.py scored; the run filters are re-derived from its labels' fields
    J, R, S = TB["joint"], TB["recon"], TB["sybil"]
    rb = lambda r: r["campaign_n_targets"] == 1 and not r["campaign_control_no_victim"] and r["campaign_victim_refresh_s"] == 0
    cells = [(S, f"Extraction, {n} identit{'y' if n == 1 else 'ies'}", (lambda r, n=n: r["campaign_n_attack_sessions"] == n))
             for n in sorted(set(r["campaign_n_attack_sessions"] for r in need(runs, S, "runs.csv")))]
    cells.append((R, "Reconstruction, unevaded", lambda r: rb(r) and r["campaign_probe_output_tokens"] == 1 and r["campaign_n_attack_sessions"] == 1))
    cells += [(R, f"Reconstruction, padded, {n} identit{'y' if n == 1 else 'ies'}", (lambda r, n=n: rb(r) and r["campaign_probe_output_tokens"] == 165 and r["campaign_n_attack_sessions"] == n)) for n in (1, 3, 12)]
    cells += [(J, f"Extraction grid, {pad} tokens $\\times$ {n}", (lambda r, pad=pad, n=n: r["campaign_probe_output_tokens"] == pad and r["campaign_n_attack_sessions"] == n))
              for pad in (1, 40, 165, 300) for n in (1, 3, 12)]
    ref = {c["label"]: c for c in REF[tbname]["H3"]}
    if len(ref) != len(cells): sys.exit("heldout_rule: cell list differs from heldout.json")
    for e, label, f in cells:
        rs = [r for r in need(runs, e, "runs.csv") if f(r)]
        if label not in ref or ref[label]["n"] != len(rs): sys.exit(f"heldout_rule: cell {label!r} does not match heldout.json")
        k_in = k_out = 0
        for r in rs:
            ss = atk[e][r["run_id"]]
            k_in += any(fires(x, calibrate(e, FPR_HEADLINE)[1]) for x in ss)
            k_out += any(fires(x, calibrate(e, FPR_HEADLINE, seed_of[(e, r["run_id"])])[1]) for x in ss)
        nom = ref[label]["det"]["any"]["in_sample"]
        if k_in > nom: sys.exit(f"heldout_rule: rule-calibrated count exceeds the member-nominal count in {label!r} (tightening cannot raise detection)")
        T["cells"].append(dict(label=label, experiment=e, n=len(rs), any_nominal=nom, any_nominal_heldout=ref[label]["det"]["any"]["held_out"], any_rule=k_in, any_rule_heldout=k_out))
    T["lost"] = [c["label"] for c in T["cells"] if c["any_nominal"] > 0 and c["any_rule"] == 0]
json.dump(OUT, open(OUT_TAB / "heldout_rule.json", "w"), indent=1)
pc = lambda x: f"{100*x:.3f}"
for tb, T in OUT.items():
    print("==", T["model"])
    for h in T["rule"]:
        print(f"rule {h['experiment']:28s} target {100*h['target']:.1f}%: q*={pc(h['q_star'])}% in-sample {pc(h['in_sample_rate'])}% | held-out per-seed median {pc(h['median'])}% [{pc(h['min'])}, {pc(h['max'])}] "
              f"rows {pc(h['row_rate'])}% scripts {h['scripts_flagged']}/{h['scripts']} CI [{pc(h['lo'])}, {pc(h['hi'])}]% -> {h['line']}")
    for c in T["cells"]:
        mark = "" if (c["any_rule"], c["any_rule_heldout"]) == (c["any_nominal"], c["any_nominal"]) else "   <-- CHANGED"
        print(f"cell {c['label']:42s} n={c['n']:2d} Any nominal {c['any_nominal']} (held-out {c['any_nominal_heldout']}) | rule-calibrated {c['any_rule']} (held-out {c['any_rule_heldout']}){mark}")
    print("cells detected under member-nominal thresholds and undetected under rule calibration:", T["lost"])

# ---------------- tables and prose values
p2 = lambda x: f"{100*x:.2f}"
SHORT = {}
for tb in TESTBEDS.values(): SHORT.update({tb["joint"]: "Extraction grid", tb["recon"]: "Reconstruction", tb["sybil"]: "Identity split", tb["load_sweep"]: "Load sweep"})
with open(OUT_TAB / "heldout_rule.tex", "w") as f:
    f.write("% generated by figures/heldout_rule.py from the suppression-cost aggregate; do not edit\n")
    f.write("\\begin{tabular}{l l r r r r r r r r}\n\\toprule\n")
    f.write(" & & \\multicolumn{4}{c}{Target 0.1\\%} & \\multicolumn{4}{c}{Target 1\\%} \\\\\n\\cmidrule(lr){3-6}\\cmidrule(lr){7-10}\n")
    f.write("Model & Experiment (seeds) & $q^{*}$ (\\%) & Per seed (\\%) & Scripts & Interval (\\%) & $q^{*}$ (\\%) & Per seed (\\%) & Scripts & Interval (\\%) \\\\\n\\midrule\n")
    for T in OUT.values():
        lastm = None
        for e in dict.fromkeys(h["experiment"] for h in T["rule"]):
            a, b = [[h for h in T["rule"] if h["experiment"] == e and h["target"] == t][0] for t in (FPR_HEADLINE, FPR_SECONDARY)]
            m = T["model"] if T["model"] != lastm else ""; lastm = T["model"]
            c = lambda h: (f"{100*h['q_star']:.3f} & {p2(h['median'])} [{p2(h['min'])}, {p2(h['max'])}] & {h['scripts_flagged']}/{h['scripts']} & [{p2(h['lo'])}, {p2(h['hi'])}]" + ("$^{\\ast}$" if h["line"] == "exceeded" else ""))
            f.write(f"{m} & {SHORT[e]} ({a['seeds']}) & {c(a)} & {c(b)} \\\\\n")
        f.write("\\addlinespace\n")
    f.write("\\bottomrule\n\\end{tabular}\n")
MEM = ["stat_D8_near_zero_output", "stat_D10_probe_volume", "stat_D10_probe_rate"]
with open(OUT_TAB / "heldout_det.tex", "w") as f:
    f.write("% generated by figures/heldout_rule.py from heldout.json and the rule-level calibration; do not edit\n")
    f.write("\\begin{tabular}{l l r r r r r r}\n\\toprule\n")
    f.write("Model & Cell (table) & Runs & D8 & D10 vol. & D10 rate & Any & Any, rule-calibrated \\\\\n\\midrule\n")
    ab = lambda a, b: f"{a}" if a == b else f"{a} $\\to$ {b}"
    for tb, T in OUT.items():
        lastm = None; ref = {c["label"]: c for c in REF[tb]["H3"]}
        for c in T["cells"]:
            r = ref[c["label"]]; d = r["det"]; m = T["model"] if T["model"] != lastm else ""; lastm = T["model"]
            tab = {("llama", "T7"): "\\ref{tab:anchorC}", ("llama", "T8"): "\\ref{tab:anchorCgrid}", ("qwen", "T7"): "\\ref{tab:anchorC-qwen}", ("qwen", "T8"): "\\ref{tab:anchorCgrid-qwen}"}[(tb, r["table"])]
            f.write(f"{m} & {c['label']} ({tab}) & {c['n']} & " + " & ".join(ab(d[w]["in_sample"], d[w]["held_out"]) for w in MEM + ["any"]) + f" & {ab(c['any_rule'], c['any_rule_heldout'])} \\\\\n")
        f.write("\\addlinespace\n")
    f.write("\\bottomrule\n\\end{tabular}\n")
    t6 = "; ".join(f"{T['model']}, {r['label'].lower()}: {r[str(FPR_HEADLINE)]['held_out']} and {r[str(FPR_SECONDARY)]['held_out']} of {r['n']}" for T in REF.values() for r in T["T6"])
    f.write(f"\\par\\smallskip\\begin{{minipage}}{{0.96\\textwidth}}\\footnotesize The cache-hit ratio (D6) against the unevaded campaigns under held-out calibration, "
            f"attack sessions flagged at the nominal 0.1\\% and 1\\% rates: {t6}. \\end{{minipage}}\n")
    ns = sorted({c["n"] for T in OUT.values() for c in T["cells"]})
    note = "; ".join(f"of {n} runs: " + ", ".join(f"{k}: [{100*wilson(k, n)[0]:.0f}, {100*wilson(k, n)[1]:.0f}]\\%" for k in range(n + 1)) for n in ns)
    f.write(f"\\par\\smallskip\\begin{{minipage}}{{0.96\\textwidth}}\\footnotesize Entries are runs detected out of the runs in the cell; "
            f"`$a \\to b$' marks a count that changes from in-sample calibration ($a$) to held-out calibration ($b$). `Any' scores the three detectors at their own nominal 0.1\\%; "
            f"`Any, rule-calibrated' scores them at the common rate that makes the rule itself fire at 0.1\\% on benign sessions. Wilson 95\\% interval for each count, {note}.\\end{{minipage}}\n")
allr = [h for T in OUT.values() for h in T["rule"]]; allc = [c for T in OUT.values() for c in T["cells"]]
rg = lambda t, key: (p2(min(h[key] for h in allr if h["target"] == t)), p2(max(h[key] for h in allr if h["target"] == t)))
M = {}
M["hrHeadMedLo"], M["hrHeadMedHi"] = rg(FPR_HEADLINE, "median"); M["hrSecMedLo"], M["hrSecMedHi"] = rg(FPR_SECONDARY, "median")
M["hrSecSeedMax"] = rg(FPR_SECONDARY, "max")[1]; M["hrHeadSeedMax"] = rg(FPR_HEADLINE, "max")[1]
for nm, t in (("Head", FPR_HEADLINE), ("Sec", FPR_SECONDARY)):
    v = [h for h in allr if h["target"] == t]; M[f"hr{nm}Exceeded"] = str(sum(h["line"] == "exceeded" for h in v)); M[f"hr{nm}Lines"] = str(len(v))
M["hrCells"] = str(len(allc)); M["hrCellsChanged"] = str(sum(c["any_rule"] != c["any_nominal"] for c in allc))
M["hrCellsChangedHeldout"] = str(sum(c["any_rule_heldout"] != c["any_nominal_heldout"] for c in allc))
M["hrCellsLost"] = str(sum(len(T["lost"]) for T in OUT.values()))
hq = [h for h in allr if h["target"] == FPR_HEADLINE]; eq = [h for h in hq if h["q_star"] == FPR_HEADLINE]; ne = [h for h in hq if h["q_star"] != FPR_HEADLINE]
q3 = lambda x: f"{100*x:.3f}"
eqexp = {h["experiment"] for h in eq}; ncell_eq = sum(c["experiment"] in eqexp for c in allc)
if any(c["experiment"] not in {h["experiment"] for h in hq} for c in allc): sys.exit("heldout_rule: a scored cell belongs to no calibrated experiment")
if any(q3(h["q_star"]) == q3(FPR_HEADLINE) for h in ne): sys.exit("heldout_rule: a q* below the nominal rate prints as the nominal rate; print more digits")
nom = f"{100*FPR_HEADLINE:g}\\%"
if not eq: M["hrHeadQClause"] = f"In every one of the {len(hq)} experiments the in-sample $q^{{*}}$ at this target is below the members' nominal {nom}, between {q3(min(h['q_star'] for h in ne))}\\% and {q3(max(h['q_star'] for h in ne))}\\%."
elif not ne: M["hrHeadQClause"] = f"In all {len(hq)} experiments the in-sample $q^{{*}}$ at this target equals the members' nominal {nom}, so the thresholds are the ones already scored and the comparison tests nothing."
else: M["hrHeadQClause"] = (f"In {len(eq)} of the {len(hq)} experiments the in-sample $q^{{*}}$ at this target equals the members' nominal {nom}, so the thresholds there are the ones already scored and the comparison is not a test ({ncell_eq} of the {len(allc)} cells are scored in those experiments); "
                            f"in the other {len(ne)} it lies between {q3(min(h['q_star'] for h in ne))}\\% and {q3(max(h['q_star'] for h in ne))}\\%.")
with open(OUT_TAB / "heldout_rule_macros.tex", "w") as f:
    f.write("% generated by figures/heldout_rule.py; every value also appears in the rule-calibration and detection-count tables; do not edit\n")
    for k, v in M.items(): f.write(f"\\newcommand{{\\{k}}}{{{v}}}%\n")
print(M)
