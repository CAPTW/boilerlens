# BoilerLens research guide

**A guide to the study, its evidence, and its reproduction workflows.**

[Project page](https://captw.github.io/boilerlens/) · [Repository home](../README.md) · [Quick start](../REPRODUCIBILITY.md) · [Citation](../CITATION.cff)

Start with the [project page](https://captw.github.io/boilerlens/) for the research question and the preserved findings. Use the guides below to follow a result to its source or run a check with the inputs you have.

## Understand the study

| Guide | What you will find |
|---|---|
| [Data provenance](DATA_PROVENANCE.md) | The paired study design, R2 archive lineage, public materials, and external inputs |
| [Reference results](../results/README.md) | Episode alarms, timing summaries, component comparisons, and table checks |
| [Figures 1–7](../figures/FIGURE_MAP.md) | Manuscript graphics, source assets, and the generation mode for each figure |
| [Scope and limitations](KNOWN_LIMITATIONS.md) | The boundaries of the simulation, public-data checks, and recorded test evidence |

## Reproduce or verify a result

| Guide | What you will find |
|---|---|
| [Quick start](../REPRODUCIBILITY.md) | Python 3.12.3 setup and a workflow matched to your available inputs |
| [Detailed reproduction guide](REPRODUCTION_GUIDE.md) | Commands, output reports, numerical comparisons, dependencies, and exit codes |
| [Analysis code](../code/README.md) | Each script's purpose, required inputs, and outputs |
| [Data guide](../data/README.md) | Episode metadata, reconstructed inputs, and the expected locations of the 48 external NPZ files |
| [Simulator source provenance](SOURCE_PROVENANCE.md) | The fixed runtime, the base snapshot it began from, the engine used by the new study, and the external source and settings needed to regenerate the original simulation |

Public-only runs check preserved tables and assets. Reconstruction from stored trajectories needs all 48 NPZ files; simulation regeneration also needs the original study source, settings, and run inputs. The quick start explains how to choose between these levels.

## Engine fixes, new study and rerun preparation

These materials came from the fix-candidate work (branch `claude/boilerlens-fix-candidate`, PR #1) and are kept apart from the preserved R2 results.

| Guide | What you will find |
|---|---|
| [Change and impact report (Korean)](fix_candidate/CHANGE_IMPACT_REPORT_KO.md) | Defects A–F: problem, reproduction, fix, tests, and the unconfirmed effect on the original study |
| [Post-hoc policy analysis](../results_posthoc_r2/README.md) | Three alarm-combination policies recomputed from the preserved tables |
| [Rerun guide (Korean)](../rerun/RERUN_GUIDE_KO.md) · [Rerun plan](../rerun/rerun_plan.json) | Fixed settings with their provenance, readiness check, analysis definitions and missing inputs |
| [Reconstructed-configuration study](../results_reconstructed/README.md) · [Settings and sources](../rerun/reconstructed/SETTINGS_PROVENANCE.md) | New 24-run experiment with the fixed engine: plan, source class of every setting, run records, tables, figures and Korean summary; its 72 raw logs are on the branch [`data/recon24_20261213`](https://github.com/CAPTW/boilerlens/tree/data/recon24_20261213) |
| [Privacy audit (Korean)](privacy/PRIVACY_AUDIT_KO.md) · [History clean-up plan (Korean)](privacy/HISTORY_REWRITE_PLAN_KO.md) | What was checked in public files and history, what was removed, and what is still pending |
| [Literature and claim table (Korean)](../references/KO_MANUSCRIPT_LITERATURE_TABLE.md) | Candidate references for the Korean manuscript, checked locations and the claims they support |

## Inspect the manuscript evidence

| Guide | What you will find |
|---|---|
| [Manuscript artifact map](../manuscript_verification/MANUSCRIPT_ARTIFACT_MAP.md) | Tools, tables, figures, and related document artifacts |
| [Current manuscript verification](../manuscript_verification/LATEST_MANUSCRIPT_VERIFICATION_REPORT.md) | Checks bound to identified manuscript files and their evidential limits |
| [Citation editing report](../manuscript_verification/CITATION_EDITING_TEST_REPORT.md) | Preserved citation-editing tests and their scope |
| [Citation mapping](../references/CITATION_MAPPING_TABLE.md) | Bibliography entries and their in-text citation groups |
| [Verification archive](../results_archived/README.md) | Separate R2, current-manuscript, and prior-draft records |
| [AI assistance and responsibility](AI_USAGE_AUDIT.md) | Recorded tool roles, author review, and limits of the available session evidence |

## Identify, cite, and reuse the files

| Resource | Purpose |
|---|---|
| [File manifest](FILE_MANIFEST.md) · [JSON inventory](FILE_MANIFEST.json) | Current paths, byte counts, and SHA-256 identities |
| [Citation metadata](../CITATION.cff) | Separate software and manuscript attribution |
| [MIT license](../LICENSE) · [Third-party notices](../THIRD_PARTY_NOTICES.md) | Source-code terms and separate conditions for data, figures, and dependencies |
| [Frozen research release](https://github.com/CAPTW/boilerlens/releases/tag/v1.0.6-pub053-r2) | The manuscript's cited research version, `v1.0.6-pub053-r2` |

The default branch carries maintained documentation. Its updates leave the frozen research tag unchanged. Preserved execution records describe their own runs and inputs.
