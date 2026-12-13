[Home](../README.md) · [Documentation](../docs/README.md)

# Reconstructed-configuration study (재구성 설정 신규 실험)

This folder holds a **new 24-run experiment** with the fixed BoilerLens engine and an explicitly
reconstructed configuration. It is **not** a restoration of the R2 experiment and **not** a
reproduction of the R2 results. Preserved R2 results stay unchanged in [results](../results/README.md).

| Item | Where |
|---|---|
| Plan, settings and their source classes | [rerun/reconstructed/plan.json](../rerun/reconstructed/plan.json), [SETTINGS_PROVENANCE.md](../rerun/reconstructed/SETTINGS_PROVENANCE.md) |
| Load tapes and seeds (fixed by rule, with hashes) | [rerun/reconstructed/inputs](../rerun/reconstructed/inputs/) |
| Development-block feasibility check | [rerun/reconstructed/feasibility](../rerun/reconstructed/feasibility/) |
| Run `recon24_20261213`: per-run records, merged engine configs, manifest | [recon24_20261213](recon24_20261213/) |
| Tables, figures and Korean summary | [recon24_20261213/analysis](recon24_20261213/analysis/), [SUMMARY_KO.md](recon24_20261213/analysis/SUMMARY_KO.md) |

## What is and is not committed

Committed: `run_manifest.json`, `run_records.csv`, `registry.json`, one `*.record.json` and one
`*.engine_config.json` per run (the full merged configuration that was run), and the analysis outputs.

Not committed, because of size (about 160 MB in total): the per-run time-series logs (`*.parquet`), the
per-value provenance files (`*.provenance.json`) and the sensor random-draw traces
(`*.sensor_draws.npz`). Their SHA-256 and sizes are in
[LOG_CHECKSUMS.csv](recon24_20261213/LOG_CHECKSUMS.csv) and in `run_manifest.json`. No download link
is provided for them.

## Regenerating the logs

The plan is frozen: its `pins` record the engine and code hashes, input hashes, the base configuration
hash and the package versions. With the same environment
([requirements-lock.txt](../requirements-lock.txt), Python 3.12) the runner refuses to start if any pin
differs. From the repository root:

```bash
PYTHONPATH=simulator_source/src python -B code/reconstructed_study.py readiness
PYTHONPATH=simulator_source/src python -B code/reconstructed_study.py run --run-id <new-id> --jobs 4
PYTHONPATH=simulator_source/src python -B code/reconstructed_report.py --run-id <new-id>
```

Each run takes about 5 to 6 minutes on one CPU core. Then compare the log hashes with
`LOG_CHECKSUMS.csv`. Two separate feasibility runs of D1–D4 and the study run produced byte-identical
development logs on the machine used here; identity on other machines is not established.

## Labels used for results on this repository

- **Preserved R2 results**: frozen release `v1.0.6-pub053-r2`, from the original study trajectories.
- **Post-hoc policy analysis of existing records**: recomputed from the preserved R2 tables, no new simulation.
- **Reconstructed-configuration study** (this folder): new simulation with the fixed engine and reconstructed settings.
