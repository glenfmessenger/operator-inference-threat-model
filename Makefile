# Regenerates every generated table and figure of the manuscript from data/aggregate.
# Usage:  SUPPRESSION_COST_HARNESS=$(pwd)/data make anchors      (Python 3 with matplotlib)
PY ?= python3
anchors:
	@test -n "$$SUPPRESSION_COST_HARNESS" || { echo "SUPPRESSION_COST_HARNESS unset"; exit 1; }
	cd figures && $(PY) anchor_A.py && $(PY) anchor_B.py && $(PY) anchor_C.py && $(PY) anchor_D.py && $(PY) control.py
	cd figures && $(PY) anchor_A.py --testbed qwen && $(PY) anchor_B.py --testbed qwen && $(PY) anchor_C.py --testbed qwen && $(PY) replication.py && $(PY) heldout.py && $(PY) heldout_rule.py && $(PY) protocol.py
	@for t in anchorA anchorB anchorC anchorC_grid anchorD anchorA_qwen anchorB_qwen anchorC_qwen anchorC_grid_qwen replication control heldout_fpr heldout_xexp heldout_det heldout_macros heldout_rule heldout_rule_macros protocol_macros anchorC_select anchorC_select_qwen anchorC_pair_macros; do test -f tables/$$t.tex || { echo "missing tables/$$t.tex"; exit 1; }; done
.PHONY: anchors
