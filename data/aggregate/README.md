# Aggregated dataset

Everything in the paper is derivable from this directory. `results/` — 851 MB of
per-request records across 389 runs — was gitignored and did not outlive the
machine that produced it; the raw records of 378 of those runs are preserved
separately in `archive/raw-results.tar.gz` (see `archive/LOCATION.md`).

**Added 2026-09-12.** Commit `54cd6ca` appended 11 runs and 1,413 sessions to
this directory after the archive was built at `08eca86`: the nine `m8_blocksize`
runs (`0480a20b06f20d4d-r00..r02`, `14b78d287f2fbf2b-r00..r02`,
`c1ba95f0d2448312-r00..r02`) and one re-run each of `m2_telemetry_check`
(`2363638325be16c1-r00`) and `m2_preemption_probe` (`c0c3255288594b05-r00`).
For those 11 runs the archive holds nothing: their manifests are committed under
`results/`, their rows are here (`runs.csv`, `sessions.csv.gz`,
`environment.json`), and their raw per-request records and engine snapshots
exist nowhere.
All nine carry status = degraded, as do all 50 non-control m8_reconstruction
runs at block size 16. The status is a bookkeeping defect, not a run condition:
the harness sets degraded when background_active_at_end is False, and that flag
is evaluated after the benign replay task has already been cancelled and awaited
(src/harness/run_reconstruction.py, introduced in 61fa917), so it is False on
every run. The manifests show the condition the flag was meant to detect did not
occur — search time 0.2–93.2 s against an offered benign span of 20.8–116.6 s, shorter than the span on every run, with 232–1,526 benign requests still undispatched at cancellation on all 59 runs. The
other trigger, all_targets_alive, is True for all 59. No committed table or
figure filters on status. Recorded as defect 8 in docs/findings.md (2026-09-12).

Built by `scripts/build_aggregate.py`. Verified sufficient by
`scripts/check_aggregate.py`, which regenerates a figure and a table with the
raw-results path unset, so a regression that reintroduced a dependency on raw
records would fail rather than silently work on this machine.

| file | grain | rows | what it is for |
|---|---|---|---|
| `runs.csv` | one run | 389 | every scalar any table reports |
| `probes.csv` | one residency measurement | 3,424 | the eviction-cliff figure |
| `sessions.csv.gz` | one session | 73,202 | every detector result, at any FPR |
| `environment.json` | once | — | model, vLLM, GPU, patches, per-experiment git shas |

## Why three grains

The analyses do not share a grain, and collapsing to one would have discarded a
result.

**`probes.csv`** exists because the eviction cliff is residency against wait —
twelve points inside a single run. A per-run summary of it would be a summary of
the very shape being measured.

**`sessions.csv.gz`** carries each detector's *statistic* per session rather than
each detector's *detection rate* per run. That distinction is the important one:
calibration is a quantile of the benign statistics and scoring is a comparison
against that quantile, so thresholds, detection rates and ROC at **any** false
positive rate rebuild exactly from the statistics. Storing detection rates would
have frozen the operating point at 0.1%, and the FPR is precisely the axis a
reader is most likely to want moved.

It also carries `censored`, which reproduces `drop_censored()` without the raw
records. That flag is not bookkeeping: sessions truncated by the end of a run
report zero output tokens, and including them drags a low-direction detector's
threshold to zero. It is the defect described in `docs/findings.md`, and without
this column the corrected analysis could not be reproduced.

## Columns that were computed here because they could not be recovered later

Most columns are copied. These are derived, and are stored because their inputs
do not survive:

| column | derived from | why it could not wait |
|---|---|---|
| `predicted_harmonic` | the occupancy trace over the aging window | integrates `snapshots.jsonl`, which is not in the aggregate |
| `occ_aging_mean` | same | same |
| `loc_turnover`, `loc_seconds` | this run's probe bracket | per-run location, not a pooled curve — see below |
| `alloc_blocks_per_s` | per-probe allocation over elapsed time | per-probe, averaged per run |
| `residual`, `residual_harmonic`, `residual_null` | the above | keeps one definition of "residual" |

`loc_*` uses `verify_m4.locate`, imported rather than reimplemented, so there is
exactly one definition of where a transition sits. It is the midpoint of each
run's own last-full/first-empty bracket. **Locating per run and pooling
afterwards is load-bearing**: pooling first turns run-to-run variation in the
transition's *location* into an apparent *width*, which is an error this project
made once and corrected.

## Grouping keys

- Load sweep: `experiment == "m4_load_sweep"`, group by `replay_request_rate`
- Substitution arm: `experiment == "m4_substitution_arm"`, by `topology_substitution`
- D6 crossover: `experiment == "m6a_d6_crossover"`, by `topology_shared_fraction`
- Sybil frontier: `experiment == "m6b_sybil_frontier"`, by `campaign_n_attack_sessions`
- Joint sweep: `experiment == "m7_joint_final"`, by `campaign_probe_output_tokens` × `campaign_n_attack_sessions`
- Reconstruction: `experiment == "m8_reconstruction"`, by `campaign_candidates_per_block`, `campaign_victim_refresh_s`, `campaign_n_attack_sessions`, `campaign_interleave`, `campaign_control_no_victim`

`m7_joint_sweep` and `m7_joint_fixed` are the pre- and post-dispatch-fix
datasets. `m7_joint_final` is the merge the paper uses. All three are kept
because the agreement between the first two on the cells the fix could not
affect is itself a reported result.

## Detector statistics

`sessions.csv.gz` has one `stat_<detector>` column per detector in
`src/detectors/cache_probe.py`. A null means the detector declined to score that
session — D9 needs at least three requests, for instance — and nulls must be
dropped rather than zero-filled, since "no opinion" is not "a low value".

To recalibrate at some FPR *f*: take benign sessions with `censored == False`,
drop nulls, and take the quantile of `stat_X` at *f* (upper tail for
`direction == "high"`, lower for `"low"` — see `environment.json`). Then compare
attack sessions against it. That is the whole of the detector pipeline.
