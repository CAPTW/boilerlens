# Analysis and figure scripts

[Home](../README.md) · [Quick start](../REPRODUCIBILITY.md) · [Documentation](../docs/README.md)

Most of these scripts verify and reanalyse stored boiler trajectories. The rerun and reconstructed-study scripts run new simulations with the fixed engine; their outputs are kept apart from the preserved results. Since the fix-candidate work, `reproduce_analysis.py` refuses to replace the model drum level with the observed level unless `--event-level-source obs` is given, and then reports the run as an analysis-definition change.

## Script guide

| Script | Purpose | Main output |
|---|---|---|
| [_common.py](_common.py) | Shared detector equations, reconstruction, event extraction and comparison helpers | Functions used by the scripts below |
| [test_analysis.py](test_analysis.py) | Unit tests using isolated synthetic and temporary fixtures | Test summary |
| [verify_features.py](verify_features.py) | Check reconstructed features, fitted parameters and reference traces | `feature_verification_report.json` |
| [reproduce_analysis.py](reproduce_analysis.py) | Recompute detector results and compare keyed tables | `reproduction_comparison_report.json` |
| [make_figures_r2.py](make_figures_r2.py) | Generate or assemble Figures 1–7 | `figure_generation_manifest.json` |
| [posthoc_alarm_policies.py](posthoc_alarm_policies.py) · [test_posthoc_policies.py](test_posthoc_policies.py) | Post-hoc policy analysis of existing records: three alarm-combination policies from the preserved tables | [results_posthoc_r2/](../results_posthoc_r2/README.md) |
| [rerun_study.py](rerun_study.py) · [test_rerun_plan.py](test_rerun_plan.py) | Rerun readiness: a document-list check and a separate executable check (values, formats, ranges, sources, metadata consistency, original archives and hashes, load-tape files and their time axis, integer stream IDs, a machine-readable sensor table checked after merging with the base config (the same merge the runner applies), study engine files compared with the candidate engine); per-episode settings overlays | readiness report, `rerun_overlays/` |
| [rerun_runner.py](rerun_runner.py) · [test_rerun_runner.py](test_rerun_runner.py) | Rerun execution path: plan + overlay → engine config (validated load tape, stream IDs and sensor table applied; fault-progress protection recorded only) → paired normal/leak runs with an exogenous-input check (time grid, load command, sensor random draws) → logs, configs, provenance and a hash manifest with per-file engine hashes under `rerun_outputs/`. `--profile study` is refused until the executable check passes and the study engine files equal the candidate engine | `rerun_outputs/<run>/` |
| [reconstructed_inputs.py](reconstructed_inputs.py) | Rule-based seeds and pre-generated load tapes for the reconstructed-configuration study; `--check` regenerates them and compares bytes | `rerun/reconstructed/inputs/` |
| [reconstructed_study.py](reconstructed_study.py) · [test_reconstructed_study.py](test_reconstructed_study.py) | Reconstructed-configuration study: plan with a source class per setting, readiness, freeze (pins), development feasibility runs, the 24 audited runs with end classes and pair checks | `results_reconstructed/<run>/` |
| [reconstructed_report.py](reconstructed_report.py) | Analysis of a study run with `followup_analysis.py` (thresholds from development normals only), report tables, figures and the Korean summary. Before writing it checks the plan, the 24 engine configurations, the analysis code and every raw log against the run records, and stops on any mismatch; `--logs-dir` and `--out` reanalyse downloaded logs into a new directory | `results_reconstructed/<run>/analysis/` or `--out` |
| [followup_analysis.py](followup_analysis.py) · [test_followup_analysis.py](test_followup_analysis.py) | Follow-up analysis definition for new runs (separate from the R2 path): every log is cut at its exposure end before feature reconstruction (a trip or domain exit on the same time as the run end takes precedence, so that row is excluded), fitting, thresholds and normal alarm counts; delay to the first confirmed post-onset alarm within the exposure, censoring by trip or domain exit, negative leads, leak and steam flow at the alarm, P1–P3 policies, normal alarms by split | `followup_*.csv`, `followup_definitions.json` |
| [dev_checks/repro_defects_a_to_f.py](dev_checks/repro_defects_a_to_f.py) | Development reproduction of simulator defects A–E against a given source tree | [docs/fix_candidate/](../docs/fix_candidate/CHANGE_IMPACT_REPORT_KO.md) |
| [dev_checks/repro_review_findings.py](dev_checks/repro_review_findings.py) | Development reproduction of the review findings (stale-sample hold, cascade transfer, strict schema, conditioned logging) on a given source tree | [docs/fix_candidate/](../docs/fix_candidate/CHANGE_IMPACT_REPORT_KO.md) |
| [dev_checks/repro_review3_protection.py](dev_checks/repro_review3_protection.py) · [repro_review3_interval.py](dev_checks/repro_review3_interval.py) · [repro_review3_inputs.py](dev_checks/repro_review3_inputs.py) | Development reproduction of the third review findings (fault-progress protection, effective exposure interval, readiness-to-run input link) against a given code tree | [docs/fix_candidate/](../docs/fix_candidate/CHANGE_IMPACT_REPORT_KO.md) |
| [dev_checks/compare_reanalysis.py](dev_checks/compare_reanalysis.py) | Compare a reanalysis directory with the published analysis of a reconstructed run, file by file | [reanalysis_check](../results_reconstructed/recon24_20261213/reanalysis_check/README.md) |
| [dev_checks/build_file_manifest.py](dev_checks/build_file_manifest.py) | Build `docs/FILE_MANIFEST.*` from the committed (line-ending normalised) bytes, or check a clean clone against it | [docs/FILE_MANIFEST.md](../docs/FILE_MANIFEST.md) |

Use the [reproduction guide](../docs/REPRODUCTION_GUIDE.md) for installation, commands, output interpretation and recorded test results.

## Choose the input mode

A complete raw input set contains the 24 observation files and 24 trace files named in [episode_metadata.csv](../data/episode_metadata.csv).

- **Complete raw inputs:** the scripts select `full_raw_npz_replay`, including when an archive flag is present. Use the pinned `iapws==1.5.5` environment for the IF97 reference calculations.
- **Incomplete or missing raw inputs:** default execution returns `missing_raw_npz_error` and exit code `1`. Explicit `--archived-tables-only` or `--archived-assets-only` permits checks using the public tables and assets.
- **Unavailable IF97 backend with complete raw inputs:** default execution returns `missing_iapws_error`. The explicit `--allow-approx-density` option is described in the reproduction guide.

Each CLI collects backend metadata before reporting an input error. The helper reports the installed `iapws` version; it does not enforce equality with version `1.5.5`.

## What each mode checks

In raw mode, feature verification reconstructs 144 score and availability arrays and writes `recomputed_fit_params.json`. Analysis compares episode results, summaries, cutoff leads, delay-window checks and the 50-row table cross-check against [preserved results](../results/README.md).

In archive mode, feature checks use [reconstructed table inputs](../data/reconstructed_inputs/README.md). Analysis writes `archived_tables_3_4_5_7_internal_checks.json`; it does not present the preserved 50-row cross-check as a new raw calculation.

Figure 4 is rendered from an episode-results CSV in both modes. The other six figures are regenerated from raw inputs in raw mode; archive mode assembles Figures 1–2 and copies Figures 3 and 5–7 from preserved assets. See the [figure map](../figures/FIGURE_MAP.md).

## Test and comparison boundaries

The unit tests in `test_analysis.py` (eight in the frozen release; nine since the fix-candidate work, adding the event-definition check) use isolated fixtures. With `iapws` installed, the forced-fallback test checks **132 passing and 12 failing arrays out of 144**, causing the overall synthetic comparison to fail as expected. Without `iapws`, that IF97-versus-fallback branch is skipped.

CSV comparisons use defined keys, numeric tolerances and explicit allowances for provenance text or display rounding. A successful comparison does not mean byte-identical files. Likewise, successful figure generation under approximate density does not establish numerical agreement with IF97.

Write new outputs to separate directories such as `results_reproduced/` and `figures_reproduced/`. Keep [results/](../results/) and [figures/](../figures/) as preserved references.
