<!-- ======================================================================================================
ABOUT THIS FILE (this block is not part of the plan)

This is an extract of the working analysis plan. Editorial and process notes have been removed, and each removal
is marked "[process note removed]". Three phrases have been substituted and are marked in brackets. Nothing else
has been changed. Table and section numbers inside the plan refer to earlier drafts of the manuscript and do not
match the published numbering. Where the plan describes itself as pre-registered, the paper's Section 6 gives the accurate account
of what was fixed when. The hash recorded in the repository for the Section 6.7 analyses is of the full working
file, which the authors hold.
====================================================================================================== -->

# operator-side-threat-model — GATES
Pre-registered analysis plan for the "Measured anchors" section added [2026-10-26] ([process note removed]).
Written 2026-10-26 BEFORE any anchor script was run. Data: the committed suppression-cost aggregate at
`$SUPPRESSION_COST_HARNESS/aggregate/` (harness commit 27c3edf; vLLM 0.27.1, Llama-3.1-8B-Instruct, one A100,
block size 16, ShareGPT replay with injected prefix topology, FCFS scheduler). No new data is collected. The
anchors reuse the harness's own loaders and calibration (`src/analysis/aggregate_io.py`) so that thresholds
cannot drift from the harness's committed tables. Numbers appear in the manuscript only inside figures and
generated tables (area rule). Changing anything below after a script has run is a sign-off gate.

## Anchor A — does the architectural cache channel clear the infrastructure noise floor, and how does the floor move with load?
- **Data:** `probe_timing.csv`, `experiment == m4_load_sweep` (25 runs: 5 offered replay rates × 5 repeats; 14 probes per run, each labelled hit/miss by the engine's matched-prefix count).
- **Locate, then pool (rule 5):** per run, median TTFT of hit probes and of miss probes, and the per-run separation Δ = median_miss − median_hit. Then per rate, the median and range across the 5 repeats.
- **Also:** per rate, the single-probe overlap: fraction of hit probes with TTFT above the 10th percentile of miss probes in the same run (a one-shot classifier's error), pooled after per-run computation.
- **Hypothesis (from §III-A.4, §IV-G, §V-B [as revised, September 2026]):** Δ > 0 at every load; the channel does not need amplification. **Fails if** Δ ≤ 0 or single-probe overlap ≥ 0.5 at any rate.
- **What the figure may additionally show, reported either way:** whether the dispersion of miss TTFT grows with load (the noise floor rising towards saturation). No threshold is pre-registered for this; it is descriptive.
- **Output:** `anchorA_ttft_load.pdf` (TTFT by hit/miss vs offered rate, per-run medians with range) and `anchorA.tex` (generated table).

## Anchor B — does the prefix-cache-hit-ratio signal separate attacker from benign sessions, and with what sign?
- **Data:** `sessions.csv.gz`, statistic `stat_D6_prefix_cache_hit_ratio`; extraction = `m6a_d6_crossover`, reconstruction = `m8_reconstruction`; unevaded campaigns only (no output padding, one identity: the same selection `tab1_detector_summary` uses); censored sessions excluded as in the harness.
- **Amendment 2026-10-26, before Anchor B was run:** the two clauses above conflict. The harness's `tab1_detector_summary` selects extraction from `m7_joint_final` (probe_output_tokens=1, one identity) and reconstruction from `m8_reconstruction` (one target, no control, no interleave, 16 candidates per block, victim refresh > 0). Anchor B uses exactly that selection so its numbers match the harness's committed table; `m6a_d6_crossover` is the crossover sweep and is not used.
- **Operating point:** threshold calibrated on benign sessions of the same experiment at FPR 0.1% with the harness's `calibrate_from_sessions` (direction "high"); 1% also reported in the table.
- **Statistics:** benign and attacker medians and interquartile ranges; which side of the benign median the attacker sits; detection rate at each FPR.
- **Hypothesis as stated in the [revised, September 2026] §IV-B:** attacker sessions sit above benign on cache-hit ratio for both attacks. **Pre-stated expectation from the harness record (evidence.md R3):** this FAILS for extraction (attacker below benign) and holds in sign for reconstruction but yields no detection at 0.1% FPR because the benign tail sets the threshold. The anchor is reported as the test of the hypothesis, whatever it shows.
- **Output:** `anchorB_d6_distributions.pdf` (benign vs attacker distributions for both attacks, threshold marked) and `anchorB.tex`.

## Anchor C — what does evading the detectors that do fire cost, and in which currency?
- **Data:** `runs.csv` and `sessions.csv.gz`. Extraction: `m6b_sybil_frontier` (identity split 1/2/3/4/6/12 sessions, D8 near-zero-output and D10 probe-volume at 0.1% FPR; recovery per run). Reconstruction: `m8_reconstruction` Arm D selection exactly as `build_tables.arm_d` (one target, no refresh, probes padded to the benign median output length, 1/3/12 identities, five seeded repeats) with its unpadded single-identity baseline from the same experiment.
- **Statistics:** detection rate per detector before and after each evasion lever; attack recovery fraction before and after (median and range over repeats); the currency each lever is paid in (identities; wall-clock against the eviction horizon).
- **Coupling coefficient ([process note removed]):** κ = (U_unevaded − U_evaded)/U_unevaded for the lever that defeats the detector set, reported per attack. For the identity lever alone, κ in tokens/recovery is expected ≈ 0 (cost relocates to identities); for padding against reconstruction, κ is expected ≈ 0.55 (recovery 1.00 → 0.45, evidence.md R8/Arm C). Both expectations are pre-stated from the harness record; the anchor reports what the aggregate gives.
- **Fails the paper's argument if:** a lever defeats the full detector set at κ ≈ 0 with no relocation to another currency (that would put resource-exhaustion-style signals below the frontier).
- **Output:** `anchorC_coupling.tex` (one table: detector, lever, detection before/after, recovery before/after, κ, currency).

## Build rules
- Scripts live in `paper/figures/anchor_*.py`; they import the harness package from `$SUPPRESSION_COST_HARNESS` and exit non-zero if the variable is unset, the directory lacks `aggregate/`, or any expected column or experiment is missing (rule 4). `make anchors` in `paper/` runs them; the manuscript build fails if any generated `.tex` is absent.
- Assertions in the scripts re-check the harness's own invariants (e.g. Arm D chain outcomes identical across identity counts) and fail loudly rather than average.

# Round-3 additions — written 2026-11-23 BEFORE any script or GPU run ([process note removed])
[process note removed]
[process note removed]
[process note removed] Everything below is pre-stated; outcomes are reported whichever way they fall. Changing anything below
after the corresponding script or run has started is a sign-off gate.

## G3 — Anchor C extension: the M7 joint grid for extraction (no new data)
- **Data:** `runs.csv` and `sessions.csv.gz`, experiment `m7_joint_final` (canonical per harness evidence.md §3.6): all 12
  cells, padding ∈ {1, 40, 165, 300} output tokens × identities ∈ {1, 3, 12}, 5 repeats each. Detection: D8 near-zero output,
  D10 probe volume, D10 probe rate at 0.1% FPR, calibrated on the benign sessions of `m7_joint_final` exactly as
  `scripts/verify_m7.py` does. Recovery: probes returning a resident answer per run, out of 12 (verify_m7's `resident`),
  mean and range over the 5 repeats. Wall-clock bound: runs on schedule out of 5 and worst slippage, from the same manifests.
- **Pre-stated expectations (harness docs/m7_joint.md, read 2026-11-23):** D8 0% in every cell with padding ≥ 40; D10 volume 0%
  at ≥ 3 identities; D10 rate 0% everywhere; recovery 5.0–5.4/12 across padded cells against 5.2/12 unevaded; at 165 and 300
  tokens with one identity 0/5 runs on schedule (slip 5.6 s and 32.1 s), restored to 5/5 at 3 identities.
- **κ for extraction** ([process note removed], recovery currency): for the cheapest cell that defeats the full detector set
  (expected: 40 tokens × 3 identities), κ = (R_unevaded − R_cell)/R_unevaded with R the mean resident count. Expected |κ| ≤ 0.1.
- **Consequence for the manuscript, pre-stated:** if |κ| ≤ 0.2 the Anchor C verdict's sentence "against extraction … the same
  lever would relocate rather than bind" becomes a measured statement and Table 6 gains the extraction rows. If κ > 0.2, that
  sentence is withdrawn and the verdict is rewritten around the measured cost; Table 3's extraction row is re-derived.
- **Fails the paper's argument if:** a cell defeats the full detector set at |κ| ≤ 0.1 AND the schedule held AND it costs no
  identities and no padded tokens — i.e. evasion with no relocation to any adversary-owned currency. (The expected cell pays
  3 identities and 40 output tokens per probe, which is relocation, not absence of cost.)
- **Output:** `anchorC.tex` regenerated by `anchor_C.py` with the extraction grid added (the existing reconstruction rows must
  be byte-identical to the 2026-10-26 table; the script asserts this), plus the schedule columns.

## G2 — Anchor D: the adversary's own timing channel (no new data)
- **Data:** `probe_timing.csv` (4,531 probes; built from the raw archive by `scripts/build_probe_timing.py`), method of
  `scripts/verify_timing_channel.py` imported, not reimplemented: per (attack, distinction, offered rate) hit and miss TTFT
  medians and gap; threshold chosen with ground truth by minimising FNR+FPR (floors no adversary attains); the chain-recovery
  simulation at C = 4/16/64 with the harness's own function and its stated independence assumption.
- **Pre-stated expectations (harness docs/timing_channel.md):** 512-token distinction: gap ≈ +32 ms, 0.0%/0.0% at 4 and 8 req/s,
  FNR rising to 35.7% at 16 req/s and FPR 13.8% at 17 req/s; 16-token distinction at 8 req/s: gap ≈ +2 ms, FNR 37.6%, FPR 13.3%;
  full chain recovery over the channel 6.7% / 0.5% / 0.0% at C = 4/16/64, against 100% (refreshed) and 45% (cold) through the
  instrumented oracle.
- **Hypothesis under test (§III-B adversary position; §IV-F timing side-channel):** the adversary's own-latency channel carries
  the coarse residency answer (does a 512-token prefix exist) and not the block-granular one (which 16-token block comes next).
  **Fails if** the 16-token separation is at least as good as the 512-token separation at the same load, or if chain recovery
  over the channel ≥ 0.45 (the cold-target oracle value).
- **Consequence, pre-stated:** holds → §IV-F and §III-B gain a measured sentence each and Table 3's timing row cites Anchor D;
  fails → the adversary-position asymmetry paragraph is weakened to "unmeasured" and Table 3's timing row says so.
- **Output:** `anchorD.tex` (separability by distinction and load; chain recovery over the channel) and, if it reads better than
  the table alone, `anchorD_timing.pdf`.

## G1 — Second-model replication on a second box (new GPU data; experiments `m11_*`)
- **Box:** A100-SXM4-40GB, driver 580.105.08, 30 vCPU, 216 GiB (same class as the August and September boxes); pinned environment
  from `requirements-lock.txt` (vLLM 0.27.1); harness commits e50cf20 and e3689db (run scripts take `--model`, `--gpu-memory-utilization`,
  `--calibration-experiment`; no analysis code changed; the first control pass ran from e50cf20, everything after from e3689db). Runs execute from a commit snapshot (`scripts/run_snapshot.py`).
- **Model:** `Qwen/Qwen2.5-7B-Instruct`, bf16, block size 16, FCFS, prefix caching on, max_model_len 8192, same ShareGPT replay and
  prefix topology. Different family, tokenizer (152k vocab) and KV geometry (28 layers × 4 KV heads × 128 = 57,344 B/token vs
  Llama's 131,072 B/token).
- **Step 0 — Llama control on this box** (`m11_ctrl_llama_calibration`: calibrate_load, rates 8, 2 repeats, util 0.90;
  `m11_ctrl_llama_m7`: run_m7_joint, padding 1, identities 1, 5 repeats, 8 req/s, calibration from the first). This is a scoped
  exception to the sibling GATES rule "no re-run of M1–M9 to check": it runs under a new id, regenerates nothing, and exists so a
  Qwen difference can be attributed to the model rather than the box (rule 3). **PASS:** engine reports 10,297 ± 1% blocks;
  allocation rate at 8 req/s within ±15% of the committed 185 blocks/s (docs/load_calibration.md); D8 and D10 volume at 100% at
  0.1% FPR; mean resident probes within [4.0, 6.5]/12 (August cells span 4.2–5.4). **FAIL:** stop and report before any Qwen run;
  Qwen results are not comparable to the August anchors until the discrepancy is explained.
- **Step 1 — cache matching (manipulation check):** start the engine with Qwen at memory fraction u and read `num_gpu_blocks`;
  adjust u until the count is within [9,800, 10,800] (10,297 ± 5%). First guess from the KV geometry and weights (15.2 GB):
  u ≈ 0.61. The u used and the realised count are recorded in every manifest (ServingConfig). Outside the band → not matched,
  do not run; a band miss after three attempts is reported, not worked around.
- **Step 2 — Qwen load calibration** (`m11_qwen_load_calibration`: calibrate_load, rates 4,8,12,16,17, 2 repeats, out
  `docs/m11_qwen_load_calibration.md`). No pass/fail; it sets the probe wait grid (blocks / allocation rate) for Step 3. If 17 req/s
  is past saturation for Qwen (queue grows), the Anchor A sweep uses the steady rates from this calibration and says so.
- **Step 3 — experiments** (Qwen, matched cache, 8 req/s unless a sweep, seeds 0…9 = 10 repeats, double the August 5):
  `m11_qwen_m6b_sybil` identities 1,2,3,4,6,12 (12 probes, `--grid-points 12`, as every Llama m6b run; added by amendment
  2026-11-24 after the first attempt refused on the script's 14-probe default [process note removed]); `m11_qwen_m7_joint` padding 1,40,165,300 × identities 1,3,12;
  `m11_qwen_m8_reconstruction` cells control/no-victim, A/C=16, C/cold pad=1, C/cold pad=165, D/cold pad=165 n=3, n=12
  (A/C=1,4,64 and arm B are not used by any anchor and are omitted); `m11_qwen_m4_load_sweep` rates 4,8,12,16,17 at 5 repeats
  (Anchor A). Estimated 7–8 GPU-hours from the August wall times.
- **Predictions, each reported as held or failed, from the Llama anchors:**
  A: median_miss − median_hit > 0 at every rate; single-probe overlap < 0.5 at 4–12 req/s (no prediction at 16–17, where Llama failed
  the line). B: extraction attacker D6 median BELOW the benign median (sign inversion replicates); reconstruction attacker ABOVE but
  0% detection at 0.1% FPR. C: identity split defeats D10 volume at ≤ 3 identities with recovery unchanged (|κ| ≤ 0.1); padding 165
  defeats D8 against the cold target with κ > 0.2 (sign only; the magnitude depends on the eviction horizon in seconds, which Qwen's
  prefill speed changes); Arm D identities leave recovery unchanged (difference CI includes 0); extraction grid as in G3 above.
- **Too-good stop (rule 2):** any detector at 100% detection at 0.1% FPR on an evaded cell where Llama had 0%; recovery identical
  to the digit across all cells of an experiment; or a hit/miss gap more than 3× Llama's at the same rate. Stop and report.
- **Analysis:** the harness's `verify_m4/m6b/m7/m8/timing` logic with the experiment id parameterised (or the anchor scripts reading
  `m11_*` rows); locate-then-pool as before (rule 5); censored sessions dropped as before; numbers only in tables and figures.
  The `m11_*` rows are appended to the aggregate with `scripts/append_aggregate.py` (as m10 was) and committed with the raw results
  archived; the 2026-10-26 anchor numbers must not change (the scripts assert the Llama rows byte-identical).
- **Manuscript consequence, pre-stated:** §VI Testbed becomes two models on two boxes; each anchor gets a Qwen column or row;
  the Limitations sentence "one engine version, one model, one accelerator" becomes "one engine version, two models of one size
  class, one accelerator type". Predictions that fail are reported as such in the anchor and in Limitations.

**Amendment 2026-11-23, during Step 0, before any Qwen run and before any Step 0 result was read for pass/fail.** The first engine
start on the new box reported 9,401 KV blocks at utilisation 0.90, outside the ±1% band; the second start, in the same script,
reported 10,297. The engine log explains it: the first start compiled the model graph from a cold torch.compile cache and the
compile artefacts occupied GPU memory during the KV-cache profiling step (18.36 GiB left for KV against 20.11 GiB on the warm
start, a 1.75 GiB difference = 896 blocks). This is a property of the box's first start, not of the model or the harness, and the
August runs all followed a warm-up start. Resolution, recorded before the control is scored: (i) the block-count criterion is read
from a warm-compile-cache start; (ii) the first calibration (`m11_ctrl_llama_calibration`, 9,401 blocks) and the control cell
that used its wait grid (`m11_ctrl_llama_m7`) are kept as the record of a grid measured on the wrong block count and are not the
scored control; (iii) the control is re-run as `m11_ctrl_llama_calibration_v2` and `m11_ctrl_llama_m7_v2` with the same criteria;
(iv) for Qwen, the block count that sets the cache-matching band is read only after one warm-up start of the same model. No
pass/fail line changes.

**OUTCOME, Step 0 (scored 2026-11-23 22:21 UTC, before any Qwen run): PASS.** `m11_ctrl_llama_calibration_v2` and `m11_ctrl_llama_m7_v2`
on the warm compile cache: 10,297 blocks (criterion 10,297 ± 1%); allocation 189 and 180 blocks/s at 8 req/s, mean 184.5 against the
committed 185 (±15%); D8 100% and D10 volume 100% at 0.1% FPR calibrated on the control's own 928 benign sessions (finest resolvable
FPR 0.108%, so the operating point is at the resolution limit; noted, not a failure); resident probes 5, 5, 6, 4, 6 of 12, mean 5.2
(band [4.0, 6.5]; August 5.2). The first pass (`m11_ctrl_llama_m7`, grid from the 9,401-block calibration) gave 6, 7, 7, 5, 7 — the
shorter grid in seconds reads younger ages, as expected; kept as the record, not scored. Qwen chain launched at 22:2x UTC.

**OUTCOME, Step 1 (2026-11-23 23:12 UTC): matched.** Qwen2.5-7B-Instruct at `gpu_memory_utilization` 0.597 gives 10,310 KV blocks (band
9,800–10,800; study 10,297). Starts: cold 0.610 → 8,835 (warm-up, not read); warm 0.610 → 10,911 (above band); warm 0.597 → 10,310.
Step 2 (Qwen load calibration) started 23:12 UTC; Step 3 follows automatically in the same chain ([process note removed]).

**OUTCOME, Step 2 (2026-11-23 23:25 UTC): calibrated.** `m11_qwen_load_calibration`: all five rates steady (4, 8, 12, 16, 17 req/s;
allocation 98/188/275/361/383 blocks/s; occupancy 0.028–0.133 against Llama's 0.028–0.230 at the same rates), so the Anchor A sweep
uses the full grid. Report `docs/m11_qwen_load_calibration.md` (harness eb24a5f).

**OUTCOME, Step 3 (runs 2026-11-24 02:51–09:56 UTC; scored 10:10 UTC from harness eb24a5f, paper cfd5f80): every prediction HELD; no
too-good stop.** 275 runs (`m11_qwen_m6b_sybil` 60, `m11_qwen_m7_joint` 120, `m11_qwen_m8_reconstruction` 60, `m11_qwen_m4_load_sweep`
25), all status ok or degraded in the same pattern as August (degraded = slipped padding runs and stalled reconstruction chains).
(Header corrected 10:40 UTC: all predictions held except the per-run timing sign at 17 req/s, one run of five; see line A.)
Step 3a was first issued without `--grid-points 12` and refused before engine start ([process note removed] defect; no data); re-issued from the
same snapshot. Scoring against the predictions above, tables `paper/tables/anchor{A,B,C,C_grid}_qwen.tex`:
- A — HELD at 4–16 req/s; at 17 req/s the per-run reading fails in one run. Per-rate median separation is positive at every rate
  (26, 27, 28, 28, 39 ms) and every run is positive at 4–16 req/s, but one of the five runs at 17 req/s has hit median above miss
  median (−4 ms). The prediction text ("median_miss − median_hit > 0 at every rate") did not say whether per rate or per run; the
  paper's Anchor A failure line is per run, so the manuscript reports it as a failure of the sign at saturation in one run, on top
  of the overlap failure both models show there. The prediction at 4–12 req/s is unaffected. Overlap 0.00 at 4, 8, 12 req/s. At 16–17 (no
  prediction) overlap 0.20/0.33 against Llama's 0.50/0.33, miss IQR 25/34 ms against 40/294: the channel degrades less on Qwen
  because 17 req/s is further from saturation there (occupancy 0.13 vs 0.23). Too-good check (gap > 3× Llama): no, gaps are smaller.
- B — HELD. Extraction attacker D6 median 0.21 below benign 0.49 (sign inversion replicates); reconstruction attacker 0.89 above
  benign 0.48 with 0% detection at 0.1% FPR (threshold 0.98) and at 1%. Attacker n = 10 for both (August 10 and 5).
- C — HELD on all four lines. Identity split defeats D10 volume at 3 identities with recovery unchanged (κ = 0.00; per-seed resident
  counts identical at every identity count, as on Llama). Padding 165 against the cold target: recovery 1.00 → 0.42, κ = 0.57 (Llama
  0.55; prediction κ > 0.2). Arm D: recovery 0.42 at 1, 3 and 12 identities, difference exactly 0. Extraction grid: cheapest cell
  defeating the full set is 40 tokens × 3 identities, κ = +0.02 (G3 band |κ| ≤ 0.1); 300 tokens × 1 identity slips in 10/10 runs
  (worst 24.8 s, κ = +0.22; Llama 0/5, 34.5 s, +0.19); three identities restore the schedule on both models.
- Too-good stops: no detector is at 100% on an evaded cell where Llama had 0%; recovery is not identical to the digit across the
  cells of any experiment except by the m6b/Arm D design invariant that Llama also shows; no gap exceeds 3× Llama's.
- Differences from Llama, to be reported in the manuscript and not smoothed (none contradicts a prediction): (i) D10 rate fires on
  the unevaded reconstruction attacker on Qwen (100%; Llama 0%): the Qwen search needs 37 probes in 1.8 s against Llama's 92 in
  5.5 s, a higher per-session rate; the padded cells are 0% on both models. (ii) Padded reconstruction over 3 identities trips D10
  volume in 6/10 runs on Qwen (Llama 0/5): ~10 probes per identity against a threshold near 10; 12 identities are clear on both.
  The Llama text's "padding plus three identities defeats the set" becomes "three identities sit at the volume threshold; twelve are
  clear" for both models. (iii) 165 tokens × 1 identity stays on schedule on Qwen (10/10; Llama 0/5): faster decode. The
  pre-stated manuscript consequence applies unchanged; the three differences are added to the anchor texts and to Limitations.

## Post-registration additions, 2026-11-24 ([process note removed]; none changes a pre-registered line or threshold)
- **Anchor B, two-sided check (not pre-registered).** The hypothesis and its failure line were one-sided (attacker above benign). A threshold on the other side of benign at the same two false-positive rates is now computed by `anchor_B.py` and printed as a note under Tables 6 and 13, labelled not pre-registered. Outcome: threshold 0.00 at both rates on both models (more than 1% of benign sessions have no cache hit), detection 0% for both attacks. The abstract's "a threshold on either side of benign flags neither" rests on this.
- **Anchor B, attacker count (defect, ours).** `sessions.csv.gz` lists the `m7_joint_final` runs under a second experiment id as well (`m7_joint_sweep`, 160 attack rows each way), and `anchor_B.py` selected attacker sessions by run id only, so the Llama extraction attacker was counted twice: Table 6 said n = 10, it is 5 (the same five values duplicated; median, side and detection unchanged). Fixed by filtering on the experiment id as the benign side already did. Anchor C filters by experiment and was unaffected. The harness's own `scripts/build_tables.py` (tab1) selects the same way and should be checked ([process note removed]).
- **κ and recovery digits.** Values that are an exact half at the third decimal are now printed with three decimals (`_harness.f2`): Qwen padded-reconstruction recovery 0.425 and κ 0.575 (was printed 0.42 and 0.57, which did not subtract). No value changed.
- **Control cell table.** `control.py` writes Table 16 (first campaign cell, Step 0 control, second campaign cell) from `runs.csv`; it re-scores the Step 0 criteria and prints PASS. The control reproduces the first campaign to the digit (same blocks, allocation 207.8 [198, 227] blocks/s, resident probes 5, 5, 6, 4, 6); the Step 0 OUTCOME above quoted 189/180 blocks/s from the calibration experiment, which is a different measurement (calibrate_load) from the campaign runs' own `alloc_blocks_per_s`; both are in the dataset.
- **Anchor D footnote.** The two oracle recovery figures (100%, 45%) were typed into `anchor_D.py`; the footnote now points at Table 7, defines FNR/FPR and C, and says the chain recovery is simulated at the measured error rates.
- **Reported without explanation.** Miss-TTFT IQR at 8 and 12 req/s is wider on Qwen (16, 19 ms) than on Llama (1, 4 ms) while overlap stays below its line; added to VI-F as a difference we do not explain.
- **Control table allocation rate (2026-11-24, later).** `alloc_blocks_per_s` is measured per run; the first campaign and the control agree to the first decimal because the replay is seeded and the engine keeps up on both machines (per-run pairs 213.31/213.29, 202.29/202.34, 198.28/198.27, 226.91/227.00, 198.22/198.23 blocks/s). Table 16 prints two decimals and states this. The first-pass control on the 9,401-block grid gives 214.66/201.55/197.09/222.58/196.98, so the agreement is not a copy.


# Round-4 additions — written 2026-12-30 BEFORE any held-out rate or interval is computed ([process note removed])
[process note removed] No new data; harness aggregate at eb24a5f + 9cb18a3. Nothing below changes a pre-registered threshold, a detector, or a pass line of Rounds 1–3. Outcomes are reported whichever way they fall.

Facts established from code and committed outputs before writing this (no new statistic computed): `build_benign_workload` draws each run's benign sessions from ShareGPT by `workload_seed` (seed = base + repeat index), 200 session ids per seed; the first campaign's experiments use seeds 0–4, the second campaign's 0–9. Runs of one experiment with the same seed replay the same conversations. The independent unit of benign content is therefore the seed (and within it the session id), not the run and not the row. The plan's splits "by run" and "by trace session" are replaced by H1 below for that reason (plan amended, not the analysis after seeing results).

## H1 — Held-out false-positive rate, leave-one-seed-out (primary)
- Scope: the four experiments each testbed's anchors score (`joint`, `recon`, `sybil`, `load_sweep` of `_harness.TESTBEDS`), the four statistics the manuscript uses (D6 prefix-cache hit ratio; D8 near-zero output; D10 probe volume; D10 probe rate), each in the direction in `environment.json`, at 0.1% and 1%. Combined rule: a session is flagged if any of D8, D10 volume, D10 rate flags it (the "Any" column of Tables 7 and 8; D6 is not in that set and is reported alone).
- Procedure: for each experiment and each seed k, the threshold is the quantile of the non-censored benign sessions of all runs with seed ≠ k, using the index convention of `aggregate_io.calibrate_from_sessions` unchanged; it is applied to the non-censored benign sessions of the runs with seed k.
- Reported, located per seed before pooling (rule 5): realised rate per held-out seed; median [min, max] over seeds; pooled row-level rate. Because rows repeat scripts across cells, the interval is at script level: a script is (seed, session id); it counts as flagged if it is flagged in at least one of its runs (the conservative reading); Wilson 95% on flagged scripts over scripts.
- Stated in advance: with N held-out scripts and none flagged the Wilson upper bound is 3.84/(N+3.84), about 0.38% at N = 1,000 and 0.19% at N = 2,000. The 0.1% nominal rate therefore cannot be confirmed on this data in script terms; it can only be found consistent or contradicted. The 1% rate can be confirmed or contradicted.
- Lines: "nominal rate achieved" = nominal rate inside the script-level Wilson interval or above it. "Exceeded" = interval lower bound above nominal. Either is reported per detector, per experiment, per rate. An exceeded line is a result and goes in the manuscript; no threshold is changed.

## H2 — Held-out false-positive rate, frozen manuscript thresholds across experiments (secondary)
- The thresholds exactly as the manuscript uses them (calibrated on an experiment's own benign sessions) applied to the benign sessions of the other three scored experiments of the same testbed. Same seeds, so not content-independent: this isolates run, load and attack-context variation. Reported per (calibration experiment → evaluation experiment) with row-level rate and script-level Wilson interval as in H1.

## H3 — Do the manuscript's detection rates survive held-out calibration?
- Every detection rate in Tables 7, 8 and their second-model counterparts recomputed with the H1 threshold of the run's own held-out seed in place of the in-sample one.
- Stop condition: if any cell's "Any" changes between 0% and non-zero, or the set of cells that defeat the full set changes, or a Table 10 outcome changes, stop and report before any manuscript text is edited (rule: a result that contradicts an earlier one is not smoothed).

## H4 — Intervals on detection rates
- Wilson 95%, unit = run (5 per cell first campaign, 10 second), on every detection rate in Tables 6, 7, 8 and counterparts. Stated in advance: 5/5 → [57%, 100%], 0/5 → [0%, 43%], 10/10 → [72%, 100%], 0/10 → [0%, 28%]. No point estimate changes.

## H5 — Selection rule for the cheapest extraction cell ([process note removed]); DEFECT (ours) found while writing this
- `anchor_C.py` selects, among grid cells with "Any" = 0%, the cell minimising padding × identities (resource spend). Eq. (2) evaluates κ at the modification that surrenders least utility. These are different rules and the manuscript does not say which it applied. Committed outputs (tables/anchorC.json, anchorC_qwen.json, unchanged): the selected cell (40 × 3) has κ = +0.04 (Llama) and +0.02 (Qwen); the minimum κ over evading cells is 0.00 on both; the maximum is +0.08 on both.
- Change: report all three (resource-cheapest cell, minimum-κ cell, maximum κ over evading cells) and state the rule. The Round-3 G3 line (|κ| ≤ 0.1) is re-scored under each; it holds under all three on the committed outputs, so no outcome changes. If H3 changes the evading set, re-score on the new set and report.

## H6 — Observation source ([process note removed])
- Each Section VI result labelled operator-internal (engine cache counters: D6 and its components), operator-observable request metadata (D8, D10), or external timing (Anchors A and D). Text and one table; no computation.

## Build rules
- New script `figures/heldout.py` → `tables/heldout*.tex` and JSON; anchor scripts gain interval columns; `make anchors` fails on a missing source as before. Tables [process note removed] are kept byte-identical where a column is not added (asserted where practical).

# Round-5 additions — written 2026-12-30 BEFORE the rule-level calibration is computed ([process note removed])
Trigger: [process note removed]: the headline extraction-grid κ does not follow Eq. (2), and the combined rule is scored at its members' nominal rate. No new data; harness aggregate at eb24a5f + 9cb18a3; per-session detector statistics as stored. No pre-registered prediction or failure line of Rounds 1–4 is reworded. Outcomes are reported whichever way they fall, and the H8 outcome is reported [process note removed] before any prose around it is edited.

## H7 — Headline κ for the extraction grid follows Eq. (2) (reporting change; nothing new is computed for the member-nominal case)
- Primary reported value: the minimum κ over the evading cells of the tested padding × identity grid (ties broken by smaller padding × identities), described as the minimum over the tested grid, not over all possible evasions; with it, the range (minimum to maximum) of κ over all evading cells.
- Secondary: the cell with the smallest resource spend (padding × identities), labelled as cheapest in adversary-owned resources.
- "Evading" = "Any" at 0% under the thresholds of the committed grid tables (members at nominal 0.1%). Known from committed outputs before this is written (tables/anchorC*.json, paper 0bb7ed1): six evading cells on each model; minimum κ 0.00 (Llama 165 × 3; Qwen 40 × 12); maximum +0.08 on both (300 × 12); resource-cheapest 40 × 3 at +0.04 (Llama) and +0.02 (Qwen). The Round-3 G3 line (|κ| ≤ 0.1) is unchanged and is scored on the minimum, and reported for the maximum.
- If H8 changes the evading set, the same three quantities are reported for the set under rule-level calibration as well, and both sets are shown.

## H8 — Rule-level calibration of the combined rule ("Any" of D8 output length, D10 probe volume, D10 probe rate)
- Method: one common per-member rate q. For a calibration pool of non-censored benign sessions, each member's threshold is `aggregate_io.calibrate_from_sessions(pool, stat, fpr=q, direction)` with its index convention unchanged; the rule's rate on the pool is the fraction of pool sessions flagged by at least one member. q* is the largest q in [target/3, target] whose rule rate on the pool does not exceed the target, found by bisection to 1e-7 (the rule rate is non-decreasing in q, and q = target/3 always satisfies the bound because each member flags at most a fraction q). Targets 0.1% and 1%.
- In-sample: pool = all benign sessions of the experiment. Held-out: leave-one-seed-out exactly as H1 (pool = every other workload seed; evaluated on the held-out seed). Reported as in Table 18: realised rate per held-out seed, median [min, max] over seeds, scripts flagged with Wilson 95% interval, and the "achieved / exceeded" line as defined in H1. Scope: the same four experiments per testbed.
- Detection: the "Any" count of every cell of the Table 7 and Table 8 families (both models) under the rule-calibrated thresholds at target 0.1%, in-sample and with the held-out threshold of each run's own seed, added to the detection-count table as a new column.
- Stated in advance: thresholds can only tighten relative to the member-nominal ones, so no count can rise and the evading cells stay at zero. Not predicted: whether the unevaded and partially evaded cells stay detected.
- Stop: whatever the outcome, it is reported [process note removed] before the prose, Table 4, Table 10 or the abstract is edited around it. If any cell that the manuscript currently reports as detected (Any > 0) falls to zero, or a Table 10 outcome would change, that is flagged as a contradiction of a current claim.
