[![BoilerLens — See what control can conceal. Research companion for feedwater-demand residuals and early tube-leak warning.](docs/assets/boilerlens-banner.svg)](https://captw.github.io/boilerlens/)

# BoilerLens

**Early tube-leak warning in closed-loop boilers.**

[Project page](https://captw.github.io/boilerlens/) · [Research guide](docs/README.md) · [Reproduce](REPRODUCIBILITY.md) · [Figures](figures/FIGURE_MAP.md) · [Citation](CITATION.cff)

BoilerLens is the research companion for:

> **Feedwater-Demand Residuals for Early Tube-Leak Warning in a Closed-Loop Auxiliary-Boiler Simulation**

Closed-loop control can compensate for a developing leak and conceal its effect on the regulated state. This study asks whether feedwater-demand residuals provide earlier warning than the specified pressure-and-level detector. It compares state-only, flow-only, demand-only, and combined detection in a marine auxiliary-boiler simulation.

## Study at a glance

| Study element | Scope |
|---|---|
| Simulation episodes | **24 deterministic episodes**, each **6 h** long |
| Paired design | **12 normal–leak pairs**: 4 development blocks and 8 evaluation blocks |
| Warning methods | **4 methods**, with fitted references and thresholds based on development-normal data |
| Analysis version | **R2**, a reanalysis of stored outputs; no new trajectories were generated |

Sources: [block design](data/block_design.json), [data provenance](docs/DATA_PROVENANCE.md), and [analysis definitions](code/_common.py).

**Preserved result:** demand-only and combined detection both have a **59.0 min median strict lead** across the seven observed functional events in eight evaluation leak episodes. E5 has no observed primary functional event within the six-hour horizon. Strict lead ends at the start of the defined functional-event interval; it is not time to rupture or trip. Flow-only detection alarms earlier than demand-only in E5 and E6. See the [full comparison and event definition](https://captw.github.io/boilerlens/#findings), [source summary](results/summary.csv), and [episode results](results/episode_results.csv).

These findings apply to this deterministic simulation study. They do not establish field performance. The manuscript's frozen research version is [v1.0.6-pub053-r2](https://github.com/CAPTW/boilerlens/releases/tag/v1.0.6-pub053-r2); maintained documentation on the default branch does not change that tag.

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
| **Original study archive** | Regenerate the simulation with its study-patched source, applied configurations, and run inputs. These are external to this repository. |

The public simulator is a **base source snapshot**, with settings that differ from the study-time copy. The original NPZ files, applied per-episode configurations, study-patched source, and formatted manuscript DOCX/PDF are not bundled. The [data provenance](docs/DATA_PROVENANCE.md) describes the corresponding-author request arrangement; [source provenance](docs/SOURCE_PROVENANCE.md) explains the source differences.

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

OpenAI Codex was the principal AI coding tool for the boiler simulator and `ab4` physical model under author specification and review. Google Antigravity assisted with manuscript preparation, citation automation, and companion-repository assembly. The [AI usage statement](docs/AI_USAGE_AUDIT.md) records these roles and distinguishes them from unverified private session details. The authors retain responsibility for the work and its scientific claims.

## Citation and reuse

Use [CITATION.cff](CITATION.cff) for software and manuscript attribution. Cite the frozen [v1.0.6-pub053-r2 research release](https://github.com/CAPTW/boilerlens/releases/tag/v1.0.6-pub053-r2) when referring to its results. No journal acceptance, publication date, or DOI is asserted here.

Repository source code is covered by the [MIT license](LICENSE). Data, figures, third-party libraries, and publisher assets have separate conditions in [Third-party notices and reuse](THIRD_PARTY_NOTICES.md). The external `iapws` dependency has its own license.
