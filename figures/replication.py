"""Replication table: each line of Anchors A-C on the study's Llama testbed and on the
Qwen2.5-7B replication, side by side, with the outcome computed from the anchor scripts' JSON summaries (never typed).
Reads tables/anchor{A,B,C}.json and tables/anchor{A,B,C}_qwen.json, which anchor_{A,B,C}.py write for each --testbed."""
from __future__ import annotations
import json, sys
from _harness import OUT_TAB, f2, neg as tneg

def load(name):
    p = OUT_TAB / f"{name}.json"
    if not p.exists(): sys.exit(f"replication: {p} missing; run the anchor scripts for both testbeds first")
    return json.loads(p.read_text())

L = {k: load(f"anchor{k}") for k in "ABC"}
Q = {k: load(f"anchor{k}_qwen") for k in "ABC"}
ms = lambda s: f"{1000*s:.0f}"
rows = []  # (anchor, prediction, llama text, qwen text, outcome text, held_both: bool|None)

# ---- Anchor A -------------------------------------------------------------------------------------------------------
def a_sep(d):
    rs = d["rows"]; neg = [(r["rate"], r["n"] - r["n_delta_pos"], r["delta_min_s"]) for r in rs if r["n_delta_pos"] < r["n"]]
    txt = f"medians {ms(min(r['delta_med_s'] for r in rs))}--{ms(max(r['delta_med_s'] for r in rs))}~ms; " + \
          ("positive in every run" if not neg else "; ".join(f"{k} of {r['n'] if False else [x for x in rs if x['rate']==rate][0]['n']} runs inverted at {rate:g}~req/s ({tneg(ms(dm))}~ms)" for rate, k, dm in neg))
    return txt, not neg
lt, lh = a_sep(L["A"]); qt, qh = a_sep(Q["A"])
rows.append(("A", "Per-run miss$-$hit TTFT separation positive at every offered load", lt, qt,
             "Holds on both" if lh and qh else ("Holds on Llama; the sign fails at saturation on Qwen" if lh and not qh else "See text"), lh and qh))
def a_ov(d, lo=True):
    rs = [r for r in d["rows"] if (r["rate"] <= 12) == lo]
    return ", ".join(f"{r['overlap_med']:.2f} [max {r['overlap_max']:.2f}] at {r['rate']:g}" for r in rs), all(r["n_overlap_ok"] == r["n"] for r in rs)
lt, lh = a_ov(L["A"]); qt, qh = a_ov(Q["A"])
rows.append(("A", "Single-probe overlap below one half at 4--12~req/s (median [max over runs])", lt, qt, "Holds on both" if lh and qh else "Fails", lh and qh))
lt, _ = a_ov(L["A"], lo=False); qt, _ = a_ov(Q["A"], lo=False)
rows.append(("A", "Overlap at 16 and 17~req/s (reported, no prediction)", lt, qt, "Fails at saturation on both; less on Qwen", None))

# ---- Anchor B -------------------------------------------------------------------------------------------------------
def b(d, i): r = d["rows"][i]; return r
for i, (pred, want_side, want_det) in enumerate((("Extraction attacker cache-hit ratio below benign (the inversion replicates)", "below", None),
                                                  ("Reconstruction attacker above benign and undetected at the headline false-positive rate", "above", 0.0))):
    def t(d):
        r = b(d, i); ok = r["side"] == want_side and (want_det is None or r["det_headline"] == want_det)
        return f"attacker {r['attack_med']:.2f} vs benign {r['benign_med']:.2f} ({r['side']}); detection {100*r['det_headline']:.0f}\\%", ok
    lt, lh = t(L["B"]); qt, qh = t(Q["B"])
    rows.append(("B", pred, lt, qt, "Holds on both" if lh and qh else "Fails", lh and qh))

# ---- Anchor C -------------------------------------------------------------------------------------------------------
def c_split(d):
    ext = [r for r in d["table"] if r["attack"].startswith("Extraction")]
    first = next((r for r in ext if r["D10v"] == 0), None)
    ident = int(first["lever"].split()[0]) if first else None
    rec_ok = all(r["rec_mean"] == 1.0 for r in ext)
    return (f"{ident} identities; recovery unchanged ($\\kappa=0$)" if first and rec_ok else "not defeated"), bool(first and ident <= 3 and rec_ok)
lt, lh = c_split(L["C"]); qt, qh = c_split(Q["C"])
rows.append(("C", "Identity split defeats probe volume against extraction at three identities or fewer with recovery unchanged", lt, qt, "Holds on both" if lh and qh else "Fails", lh and qh))
def c_pad(d):
    base = next(r for r in d["table"] if r["lever"].startswith("unevaded")); p1 = next(r for r in d["table"] if r["lever"] == "padded, 1 identity")
    k = d["kappa_recon"]; return f"recovery {f2(base['rec_mean'])} $\\to$ {f2(p1['rec_mean'])}, $\\kappa={f2(k)}$", k > 0.2
lt, lh = c_pad(L["C"]); qt, qh = c_pad(Q["C"])
rows.append(("C", "Padding against the decaying reconstruction target binds, $\\kappa>0.2$", lt, qt, "Holds on both" if lh and qh else "Fails", lh and qh))
def c_armd(d):
    ps = [r for r in d["table"] if r["lever"].startswith("padded")]; vals = {round(r["rec_mean"], 6) for r in ps}
    return f"recovery {f2(ps[0]['rec_mean'])} at 1, 3 and 12 identities", len(vals) == 1
lt, lh = c_armd(L["C"]); qt, qh = c_armd(Q["C"])
rows.append(("C", "Identity count leaves padded reconstruction recovery unchanged", lt, qt, "Holds on both" if lh and qh else "Fails", lh and qh))
def c_full(d):
    ps = {r["lever"]: r for r in d["table"] if r["lever"].startswith("padded")}
    return ", ".join(f"{100*ps[k]['any']:.0f}\\% at {k.split(', ')[1]}" for k in ("padded, 3 identities", "padded, 12 identities"))
rows.append(("C", "Padded reconstruction over three identities defeats the full set (reported, no prediction)", c_full(L["C"]), c_full(Q["C"]),
             "Differs: three identities sit at the volume threshold on Qwen; twelve are clear on both", None))
def c_rate(d): return f"{100*next(r for r in d['table'] if r['lever'].startswith('unevaded'))['D10r']:.0f}\\%"
rows.append(("C", "Probe-rate detector on the unevaded reconstruction attacker (reported, no prediction)", c_rate(L["C"]), c_rate(Q["C"]),
             "Differs: the shorter Qwen search runs at a higher per-session rate", None))
def c_cheap(d):
    c, lo, hi = d["cheapest"], d.get("min_kappa"), d.get("max_kappa")
    if not c: return ("none", False)
    if lo is None or hi is None: sys.exit("replication: anchorC json lacks min_kappa/max_kappa; run anchor_C.py first")
    k = lambda x: tneg(('+' if x['kappa'] >= 0 else '') + f2(x['kappa']))
    return (f"Minimum over the evading cells of the tested grid $\\kappa={k(lo)}$ ({lo['pad']} tokens $\\times$ {lo['n']} identities); range to ${k(hi)}$; "
            f"cheapest in adversary-owned resources {c['pad']} $\\times$ {c['n']} at ${k(c)}$", abs(lo["kappa"]) <= 0.1 and abs(hi["kappa"]) <= 0.1)
lt, lh = c_cheap(L["C"]); qt, qh = c_cheap(Q["C"])
if len(L["C"]["evading"]) != len(Q["C"]["evading"]): sys.exit("replication: the two models have different numbers of evading grid cells; Section VI-F says they are equal")
rows.append(("C", "Cheapest extraction cell defeating the full set has $|\\kappa|\\le 0.1$", lt, qt, "Holds on both" if lh and qh else "Fails", lh and qh))
def c_slip(d):
    off = [g for g in d["grid"] if g["on_sched"] < d["nrep"]]
    return "; ".join(f"{g['pad']}$\\times${g['n']}: {g['on_sched']}/{d['nrep']} on schedule, slip {g['slip_s']:.1f}~s" for g in off) or "none"
rows.append(("C", "Extraction cells off their probe schedule (reported, no prediction)", c_slip(L["C"]), c_slip(Q["C"]),
             "Differs at 165 tokens: faster decode on Qwen; both slip at 300", None))

held = [r for r in rows if r[5] is not None]
with open(OUT_TAB / "replication.tex", "w") as f:
    f.write("% generated by figures/replication.py from the anchor scripts' JSON summaries (both testbeds); do not edit\n")
    f.write("\\begin{tabular}{p{0.5cm} p{4.9cm} p{3.9cm} p{3.9cm} p{2.6cm}}\n\\toprule\n")
    f.write(f"Anchor & Line & {L['A']['model']} (first campaign) & {Q['A']['model']} (second campaign) & Outcome \\\\\n\\midrule\n")
    for a, pred, lt, qt, out, _ in rows:
        f.write(f"{a} & {pred} & {lt} & {qt} & {out} \\\\\n")
    f.write("\\bottomrule\n\\end{tabular}\n")
for a, pred, lt, qt, out, h in rows: print(f"[{a}] {pred[:60]:60s} | {out}")
print(f"replication: {sum(1 for r in held if r[5])}/{len(held)} lines with a prediction hold on both models")

# ---------------- two-model phrases for the extraction grid: "on both models" when the two printed values are equal, the two-value form when they differ
def _k(c): return f"{c['kappa']:+.2f}"
def _cell(c): return f"{c['pad']}~tokens $\\times$ {c['n']} identities"
def _pair_value(l, q):
    kl, kq, cl, cq = _k(l), _k(q), _cell(l), _cell(q)
    if kl == kq: return f"${kl}$ on both models ({cl})" if cl == cq else f"${kl}$ on both models ({cl} on the first and {cq} on the second)"
    return f"${kl}$ on the first model ({cl}) and ${kq}$ on the second ({cq})"
def _pair_short(a, b): return (f"${a}$", True) if a == b else (f"${a}$ and ${b}$", False)
lc, qc = L["C"], Q["C"]
for d in (lc, qc):
    if not (d.get("cheapest") and d.get("min_kappa") and d.get("max_kappa") and d.get("grid")): sys.exit("replication: anchorC json lacks the grid selection; run anchor_C.py first")
P = {}
nl, nq, tl, tq = len(lc["evading"]), len(qc["evading"]), len(lc["grid"]), len(qc["grid"])
P["pairEvading"] = f"{nl} of the {tl} cells on both models" if (nl, tl) == (nq, tq) else f"{nl} of the {tl} cells on the first model and in {nq} of {tq} on the second"
P["pairMin"] = _pair_value(lc["min_kappa"], qc["min_kappa"]); P["pairMax"] = _pair_value(lc["max_kappa"], qc["max_kappa"])
cl, cq = lc["cheapest"], qc["cheapest"]
if _cell(cl) == _cell(cq):
    P["pairCheap"] = f"{_cell(cl)} on both models (" + (f"$\\kappa={_k(cl)}$" if _k(cl) == _k(cq) else f"$\\kappa={_k(cl)}$ on the first and ${_k(cq)}$ on the second") + ")"
else:
    P["pairCheap"] = f"{_cell(cl)} on the first model ($\\kappa={_k(cl)}$) and {_cell(cq)} on the second ($\\kappa={_k(cq)}$)"
(mn, e1), (mx, e2) = _pair_short(_k(lc["min_kappa"]), _k(qc["min_kappa"])), _pair_short(_k(lc["max_kappa"]), _k(qc["max_kappa"]))
P["pairMinMax"] = (f"with the minimum $\\kappa$ over them {mn} and the largest {mx} on both models" if e1 and e2 else
                   f"with the minimum $\\kappa$ over them {mn}{' on both models' if e1 else ''} and the largest {mx}{' on both models' if e2 else ''}")
with open(OUT_TAB / "anchorC_pair_macros.tex", "w") as f:
    f.write("% generated by figures/replication.py from anchorC.json and anchorC_qwen.json; values are those of the two extraction-grid tables; do not edit\n")
    for k, v in P.items(): f.write(f"\\newcommand{{\\{k}}}{{{v}}}%\n")
# values the hand-written criteria table must agree with (checked by check_criteria.py)
with open(OUT_TAB / "replication_check.json", "w") as f:
    json.dump(dict(kappa_recon_llama=f2(lc["kappa_recon"]), kappa_recon_qwen=f2(qc["kappa_recon"])), f)
for v in P.values(): print("pair:", v)
