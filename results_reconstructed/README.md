[Home](../README.md) · [Documentation](../docs/README.md)

# Reconstructed-configuration study (재구성 설정 신규 실험)

This folder holds a **new 24-run experiment** with the fixed BoilerLens engine and an explicitly
reconstructed configuration. It is **not** a restoration of the R2 experiment and **not** a
reproduction of the R2 results. Preserved R2 results stay unchanged in [results](../results/README.md).

| Item | Where |
|---|---|
| Plan, settings and their source classes | [rerun/reconstructed/plan.json](../rerun/reconstructed/plan.json) (frozen for this run), [plan_v2.json](../rerun/reconstructed/plan_v2.json) (for new runs), [SETTINGS_PROVENANCE.md](../rerun/reconstructed/SETTINGS_PROVENANCE.md) |
| Load tapes and seeds (fixed by rule, with hashes) | [rerun/reconstructed/inputs](../rerun/reconstructed/inputs/) |
| Development-block feasibility check | [rerun/reconstructed/feasibility](../rerun/reconstructed/feasibility/) |
| Run `recon24_20261213`: per-run records, merged engine configs, manifest | [recon24_20261213](recon24_20261213/) |
| Tables, figures and Korean summary | [recon24_20261213/analysis](recon24_20261213/analysis/), [SUMMARY_KO.md](recon24_20261213/analysis/SUMMARY_KO.md) |
| Raw logs (72 files) | branch [`data/recon24_20261213`](https://github.com/CAPTW/boilerlens/tree/data/recon24_20261213), see [Raw logs](#raw-logs) |

## What is and is not committed

Committed on `main`: `run_manifest.json`, `run_records.csv`, `registry.json`, one `*.record.json` and one
`*.engine_config.json` per run (the full merged configuration that was run), the analysis outputs, and
[LOG_CHECKSUMS.csv](recon24_20261213/LOG_CHECKSUMS.csv) with the size and SHA-256 of every raw log file.

## Raw logs

All 72 raw log files of the run are published, unchanged, on a separate branch so that they stay apart
from the R2 release and from `main`:

| Item | Value |
|---|---|
| Branch | [`data/recon24_20261213`](https://github.com/CAPTW/boilerlens/tree/data/recon24_20261213) |
| Fixed commit holding the 72 files | `104753d8c1ba3d5b30ece9a9b4204d53816c75a6` |
| Files | per run: `<run>.parquet` (time-series log), `<run>.provenance.json` (source of each value), `<run>.sensor_draws.npz` (sensor random-draw trace); 24 runs |
| Size | 173,271,044 bytes in total |
| Checksums | `SHA256SUMS` and `LOG_CHECKSUMS.csv` on the branch; the same values as [LOG_CHECKSUMS.csv](recon24_20261213/LOG_CHECKSUMS.csv) here |
| Personal data check | No personal data found, so the files are published as recorded, not as a redacted copy |
| Environment of the run | Python 3.12.3, numpy 1.26.4, scipy 1.13.1, pandas 2.2.2, pyarrow 16.1.0, iapws 1.5.5, PyYAML 6.0.1 |

Download and check, next to a clone of this repository:

```bash
git clone --depth 1 --single-branch --branch data/recon24_20261213 https://github.com/CAPTW/boilerlens.git recon24_logs
(cd recon24_logs && sha256sum -c SHA256SUMS)
```

A single file can also be fetched from
`https://raw.githubusercontent.com/CAPTW/boilerlens/104753d8c1ba3d5b30ece9a9b4204d53816c75a6/<file name>`.

## Reanalysing the raw logs

From the repository root, with the environment above:

```bash
python -B code/reconstructed_report.py --run-id recon24_20261213 --logs-dir ../recon24_logs --out reanalysis_recon24
python -B code/dev_checks/compare_reanalysis.py reanalysis_recon24
```

The analysis uses the run's own frozen plan ([plan.json](../rerun/reconstructed/plan.json)) and, before it
writes anything, checks that the plan hash, the 24 engine configuration hashes, the analysis code and
every log file (presence, size, SHA-256) agree with the run records. On any mismatch it stops with an
error and writes nothing. The second command compares the result with the published
[analysis](recon24_20261213/analysis/). The check made after publication is recorded in
[reanalysis_check](recon24_20261213/reanalysis_check/README.md): all tables matched.

## Running the study again

The plan `plan.json` is bound to this run and is not edited. Its code pin for
`code/reconstructed_study.py` no longer matches, because the pre-run checks in that file were extended
after the run (a full comparison of the 24 engine configurations with the frozen ones, and a refusal to
start when they differ). New runs therefore use
[plan_v2.json](../rerun/reconstructed/plan_v2.json): the same blocks, settings, inputs and analysis
rules, frozen again with the current code; only that code pin and the freeze time differ, and its
`revision` block says so. With the same environment ([requirements-lock.txt](../requirements-lock.txt),
Python 3.12.3) the runner refuses to start if any pin or any engine configuration differs. From the
repository root:

```bash
PYTHONPATH=simulator_source/src python -B code/reconstructed_study.py readiness
PYTHONPATH=simulator_source/src python -B code/reconstructed_study.py run --run-id <new-id> --jobs 4
PYTHONPATH=simulator_source/src python -B code/reconstructed_report.py --run-id <new-id>
```

Each run takes about 5 to 6 minutes on one CPU core. Then compare the log hashes with
`LOG_CHECKSUMS.csv`. Two separate feasibility runs of D1–D4 and the study run produced byte-identical
development logs on the machine used here; identity on other machines is not established. The study has
not been run again since; the engine has not changed.

## Labels used for results on this repository

- **Preserved R2 results**: frozen release `v1.0.6-pub053-r2`, from the original study trajectories.
- **Post-hoc policy analysis of existing records**: recomputed from the preserved R2 tables, no new simulation.
- **Reconstructed-configuration study** (this folder): new simulation with the fixed engine and reconstructed settings.
