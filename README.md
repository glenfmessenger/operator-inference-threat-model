# Data and code: "Operator-Side LLM Inference Security: A Threat Model and Detection Frontier"

Glen Messenger and James Chou.

Everything needed to regenerate every measured number, table and figure in the manuscript. The manuscript cites this
repository at the tag `peerj-submission-v1`. The manuscript itself is not included.

## Contents
- `data/aggregate/` — the dataset: one row per run (`runs.csv`), per session (`sessions.csv.gz`), per residency probe
  (`probes.csv`) and per timed probe (`probe_timing.csv`), plus `environment.json` (models, engine version, hardware,
  detector definitions). `data/aggregate/README.md` documents every file and column. The dataset holds telemetry
  only: no prompt or completion text.
- `data/src/analysis/` — the loader, detector-calibration and timing-channel code the scripts import, copied verbatim
  from the authors' measurement harness, a private repository, at commit 9cb18a3.
- `figures/*.py` — one script per result: `anchor_A.py` to `anchor_D.py`, `replication.py`, `control.py`,
  `heldout.py` (held-out false-positive rates, detection under held-out calibration, Wilson intervals),
  `heldout_rule.py` (rule-level calibration of the combined rule), `protocol.py` (protocol facts quoted in the text)
  and `check_criteria.py` (a build check of the manuscript source against the generated tables; it needs the manuscript
  source, which is not included, so `make anchors` does not run it here).
  `figures/*.pdf` are the four measured figures as used.
- `tables/` — the generated tables (`.tex`) and their machine-readable summaries (`.json`) as used in the manuscript.
- `ANALYSIS_PLAN_public.md` — the analysis plan, as an extract. It contains the plan's hypotheses, failure criteria,
  amendments and scored outcomes; process notes have been removed and each removal is marked (see the note at the
  top of the file). It is not the full working file.
- `LICENSE` — which licence applies to which files; `LICENSE-APACHE-2.0` and `LICENSE-CC-BY-4.0` are the full licence texts.

The dataset is the harness dataset at the cited commit with two changes, the hostname field in `environment.json` replaced and one word changed in `data/aggregate/README.md` ("reviewer" to "reader"), and nothing else.

## Testbed
vLLM 0.27.1 with prefix caching on a single NVIDIA A100 (40 GB). First campaign: Llama-3.1-8B-Instruct
(experiments `m4_load_sweep`, `m6b_sybil_frontier`, `m7_joint_final`, `m8_reconstruction`). Second campaign:
Qwen2.5-7B-Instruct on a second A100 with the KV cache matched to the first campaign's block count (`m11_qwen_*`);
`m11_ctrl_llama_*` is the first model re-run on the second machine as a control. Benign traffic is replayed from the
public ShareGPT trace, drawn by workload seed.

## Regenerate
    pip install matplotlib
    SUPPRESSION_COST_HARNESS=$(pwd)/data make anchors

This rewrites `tables/` and the four measured figures. The scripts stop with an error on any missing or malformed
input. `heldout.py` additionally checks that its in-sample detection counts reproduce `tables/anchorB*.json` and
`tables/anchorC*.json` exactly before it writes anything.

## Licence
Data, tables, figures and the analysis plan extract: CC BY 4.0. Scripts: Apache 2.0. See `LICENSE`.
