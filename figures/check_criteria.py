"""Build check: the kappa values typed by hand into the Anchor C row of the evaluation-criteria table equal the generated values of the replication table.
Usage: check_criteria.py <manuscript.tex>. Exits non-zero on a mismatch, or if either side cannot be found (a check that finds nothing is not a pass)."""
import json, re, sys
from _harness import OUT_TAB
if len(sys.argv) != 2: sys.exit("usage: check_criteria.py <manuscript.tex>")
tex = open(sys.argv[1]).read()
gen = json.load(open(OUT_TAB / "replication_check.json")); rep = open(OUT_TAB / "replication.tex").read()
row = next((l for l in rep.splitlines() if "Padding against the decaying reconstruction target binds" in l), None)
if row is None: sys.exit("check_criteria: the padded-reconstruction line is not in replication.tex")
shown = re.findall(r"\\kappa=([0-9.]+)\$", row.split("&", 2)[2])
if shown != [gen["kappa_recon_llama"], gen["kappa_recon_qwen"]]: sys.exit(f"check_criteria: replication.tex shows {shown}, generator recorded {gen}")
a = tex.find("\\label{tab:criteria}"); 
if a < 0: sys.exit("check_criteria: evaluation-criteria table not found in the manuscript")
b = tex.find("\\end{tabular}", a); line = next((l for l in tex[a:b].splitlines() if l.startswith("C &")), None)
if line is None: sys.exit("check_criteria: Anchor C row not found in the evaluation-criteria table")
cells = line.split("&")
if len(cells) != 5: sys.exit(f"check_criteria: Anchor C row has {len(cells)} cells, expected 5")
def typed(cell, who):
    m = re.search(r"Reconstruction:?\s*\$\\kappa=([0-9.]+)\$", cell)
    if not m: sys.exit(f"check_criteria: no reconstruction kappa found in the {who} outcome cell")
    return m.group(1)
got = [typed(cells[3], "first-model"), typed(cells[4], "second-model")]
if got != shown: sys.exit(f"check_criteria: criteria table has kappa {got}, replication table has {shown}")
print(f"check_criteria: criteria-table reconstruction kappa {got} equals the replication table")
