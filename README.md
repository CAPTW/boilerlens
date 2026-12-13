[![BoilerLens — See what control can conceal. Research companion for feedwater-demand residuals and early tube-leak warning.](docs/assets/boilerlens-banner.svg)](https://captw.github.io/boilerlens/)

# BoilerLens

**Comparing alarm configurations in a closed-loop boiler simulation.**

[Project page](https://captw.github.io/boilerlens/) · [Research guide](docs/README.md) · [Reproduce](REPRODUCIBILITY.md) · [Figures](figures/FIGURE_MAP.md) · [Citation](CITATION.cff)

BoilerLens is the research companion for the registered manuscript:

> **Feedwater-Demand Residuals for Early Tube-Leak Warning in a Closed-Loop Auxiliary-Boiler Simulation**

**Research question.** In a closed-loop marine auxiliary-boiler simulation, how do alarm configurations built on state deviation, flow residual and feedwater-command residual compare, and how do thresholds and persistence conditions change when an alarm is confirmed?

Closed-loop control can compensate for a developing tube leak, so the regulated pressure and drum level may move little while the controller works harder. The study compares four alarm configurations on paired normal and leak runs of the same simulator.

## Study at a glance

| Study element | Scope |
|---|---|
| Simulation | Deterministic closed-loop auxiliary-boiler model; 24 episodes of 6 h, 2 s step, controller fed by observed signals |
| Paired design | 12 normal–leak pairs sharing seed and inputs within each block: development D1–D4 (references and thresholds from normal runs only) and evaluation E1–E8. Base steam-valve command 0.55 (D1–D2, E1–E4) or 0.50 (D3–D4, E5–E8); this is a valve command, not a percentage of rated load |
| Alarm configurations | State-only (pressure and level deviation), flow-only (flow residual), demand-only (feedwater-command residual), combined (maximum of flow and demand scores) |
| Detector windows and confirmation | State detector: two-sided 120 s EWMA of pressure and level deviations. Flow and command residuals: 600 s trailing window. Every configuration: 600 s persistence to confirm an alarm, then 1,800 s re-notification wait |
| Metrics | Primary: detection delay over all eight evaluation leak blocks. Also reported: same-block alarm-time differences and alarms in normal evaluation runs. Auxiliary: lead before a defined functional-degradation interval |

Sources: [episode metadata](data/episode_metadata.csv), [block design](data/block_design.json), [analysis definitions](code/_common.py).

## Results and their status

**Current result: reconstructed-configuration study (재구성 설정 신규 실험)** ([results_reconstructed](results_reconstructed/README.md), run `recon24_20261213`): 24 new episodes with the fixed engine and an explicitly reconstructed configuration, frozen before the run. Every setting carries a source class (preserved record, manuscript or supplement, adopted public base value, or new choice; see [SETTINGS_PROVENANCE.md](rerun/reconstructed/SETTINGS_PROVENANCE.md)). This is a new experiment, not a restoration of the R2 runs or a reproduction of their results. All 24 runs produced a full log: 18 reached the 6 h horizon and 6 leak runs ended in a protection trip; none failed. Thresholds come from the four development normal runs only. Over the eight evaluation leak blocks, flow residual and combined each alarmed in 8 of 8 blocks (median delay 100.9 and 111.7 min), state deviation in 7 of 8 (152.6 min, every alarm after the functional-degradation interval had begun) and command residual in only 1 of 8 (3 not detected, 4 ended by a trip first). In the eight evaluation normal runs (45.33 h monitored in total), command and combined alarmed once each in 2 runs; state and flow did not alarm. The feedwater command was at 0.95 or above for 9 to 20% of the monitored time even in normal runs, which is a likely reason for the weak command signal and needs author review of the reconstructed feedwater settings. See the [Korean summary](results_reconstructed/recon24_20261213/analysis/SUMMARY_KO.md) and [tables](results_reconstructed/recon24_20261213/analysis/).

**Preserved R2 results (보존된 R2 결과)** (frozen release, from the original study trajectories): median detection delay over the eight evaluation leak blocks is 127.3 min (state-only), 86.4 min (flow-only), 75.9 min (demand-only) and 75.9 min (combined). Flow-only alarms earlier than demand-only in E5 and E6. In the eight evaluation normal runs (45.33 h monitored in total, 5.67 h each), state-only records one alarm and the others none. As an auxiliary metric, the median lead before the functional-degradation interval is 59.0 min for demand-only and combined over seven observed events; E5 has no observed event within 6 h. "Early" here means before that defined interval; it is not time to rupture or trip. See [summary.csv](results/summary.csv) and [episode_results.csv](results/episode_results.csv).

**Post-hoc policy analysis of existing records (기존 기록의 사후 정책 분석)** ([results_posthoc_r2](results_posthoc_r2/README.md)): three combination policies are recomputed from the preserved R2 tables to separate the threshold effect from the combination-order effect. Per-component thresholds with OR alarm 382 s earlier in E5 and 690 s earlier in E6 than the preserved combined rule; the median delay is unchanged at 75.9 min. This is an analysis of stored records, not a new simulation.

The new results differ from R2 for several reasons acting together: the engine fixes ([change and impact report](docs/fix_candidate/CHANGE_IMPACT_REPORT_KO.md)), settings that had to be reconstructed, new load tapes and random draws, and the changed analysis definition. They cannot be attributed to any one of these.

These findings apply to this deterministic simulation. They do not establish field performance, small-leak detection limits, crack growth or remaining life. The cited research version is [v1.0.6-pub053-r2](https://github.com/CAPTW/boilerlens/releases/tag/v1.0.6-pub053-r2); later branches do not change that tag.

## Quick start: verify the public materials

Follow the [Python 3.12 setup](REPRODUCIBILITY.md#2-set-up-python-312) to clone the repository, create an isolated environment, and install [requirements-lock.txt](requirements-lock.txt). Then run from the repository root:

```bash
python -B code/verify_features.py --archived-tables-only --out results_reproduced
python -B code/reproduce_analysis.py --archived-tables-only --out results_reproduced
python -B code/make_figures_r2.py --archived-assets-only --results results_reproduced --out figures_reproduced
```

These commands write to separate output directories and check the preserved tables. Figure 4 is rendered from the episode-result table; Figures 1–2 are recomposed and Figures 3 and 5–7 use preserved assets. This mode does not reconstruct the original time series.

Run `python -B code/test_analysis.py` for the isolated synthetic tests. Their results are separate from reproduction of the original study data. The [detailed reproduction guide](docs/REPRODUCTION_GUIDE.md) explains reports, numerical comparisons, and exit codes.

## Data and source availability

| What you have | What you can do |
|---|---|
| **Public repository** | Verify stored tables and figure assets using the analysis scripts, episode metadata, reconstructed table inputs, and reference results. |
| **Public repository + 48 original NPZ files** | Reconstruct features and analysis from 24 observation files and 24 score-trace files, then compare with the reference outputs. |
| **Public repository alone, new simulation** | Run the [reconstructed-configuration study](results_reconstructed/README.md) with the frozen plan and compare log hashes. This is a new experiment, not a reproduction of the original runs. |
| **Original study archive** | Regenerate the simulation with its study-patched source, applied configurations, and run inputs. These are external to this repository. |

The public simulator began as a **base source snapshot** with settings that differ from the study-time copy. It now carries the **fixed runtime** (수정 실행본) introduced by the fix-candidate work, not the preserved snapshot. The original NPZ files, applied per-episode configurations, study-patched source, and formatted manuscript DOCX/PDF are not bundled. The [data provenance](docs/DATA_PROVENANCE.md) describes the corresponding-author request arrangement; [source provenance](docs/SOURCE_PROVENANCE.md) explains the source differences.

Without archive flags, incomplete raw inputs produce an error. A complete set of 48 NPZ files selects raw reconstruction even when archive flags are supplied. Use the [workflow guide](REPRODUCIBILITY.md) to select the mode that matches your inputs.

## Explore the research materials

| Start here | What it helps you inspect |
|---|---|
| [Research guide](docs/README.md) | Documentation organized by reader goal |
| [Analysis code](code/README.md) · [Reference results](results/README.md) | Script inputs, output reports, and preserved CSV/JSON results |
| [Data guide](data/README.md) · [Figures 1–7](figures/FIGURE_MAP.md) | Episode registry, external-file layout, figure sources, and rendering modes |
| [Manuscript evidence](manuscript_verification/MANUSCRIPT_ARTIFACT_MAP.md) · [Bibliography](references/CITATION_MAPPING_TABLE.md) | Artifact mapping, document checks, and citation groups |
| [Scope and limitations](docs/KNOWN_LIMITATIONS.md) · [Verification archive](results_archived/README.md) | What the checks establish and which run each record describes |
| [File manifest](docs/FILE_MANIFEST.md) | Current public paths, sizes, and SHA-256 identities |

## AI assistance and responsibility

OpenAI Codex was the principal AI coding tool for the boiler simulator, the `ab4` physical model, control logic and test code, under author specification and review. Google Antigravity assisted with manuscript preparation, citation automation and companion-repository assembly. Anthropic Claude (Claude Code) reproduced and fixed the listed controller, sensor and analysis defects and wrote their regression tests, the post-hoc policy script and the rerun plan. For the reconstructed-configuration study it organised the settings and their sources, generated the load tapes and seeds by rule, wrote the runner and checks, ran the 24 episodes and the analysis, and updated the public pages; it also audited the public files for personal data. The [AI usage statement](docs/AI_USAGE_AUDIT.md) records each role and what remains unverified. The authors retain responsibility for the design, interpretation and scientific claims.

## Citation and reuse

Use [CITATION.cff](CITATION.cff) for software and manuscript attribution. Cite the frozen [v1.0.6-pub053-r2 research release](https://github.com/CAPTW/boilerlens/releases/tag/v1.0.6-pub053-r2) when referring to its results. No journal acceptance, publication date, or DOI is asserted here.

Repository source code is covered by the [MIT license](LICENSE). Data, figures, third-party libraries, and publisher assets have separate conditions in [Third-party notices and reuse](THIRD_PARTY_NOTICES.md). The external `iapws` dependency has its own license.
