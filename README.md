# recon24_20261213 per-run files

This branch (`data/recon24_20261213`) holds only the per-run files of the
**reconstructed-configuration 24-run study `recon24_20261213`** (재구성 설정 실험) of
[BoilerLens](https://github.com/CAPTW/boilerlens). The study is a new experiment with the fixed
engine and an explicitly reconstructed configuration. It is not a restoration of the R2 experiment
and not a reproduction of its results, and it is kept apart from the `v1.0.x-pub053-r2` releases.
The code, plan, run records and result tables are on `main`, under `results_reconstructed/` and
`rerun/reconstructed/`.

| Files | Count | Content |
|---|---|---|
| `<episode>.parquet` | 24 | run time series (truth, conditioned observations, commands, labels) |
| `<episode>.provenance.json` | 24 | source class of every configuration value |
| `<episode>.sensor_draws.npz` | 24 | sensor random-draw trace (arrays `t`, `n`, `d`) |
| `LOG_CHECKSUMS.csv` | 1 | file, bytes, SHA-256; identical to `results_reconstructed/recon24_20261213/LOG_CHECKSUMS.csv` on `main` |
| `SHA256SUMS` | 1 | the same 72 SHA-256 values in `sha256sum -c` format |

72 files, 173,271,044 bytes. Episodes: D1–D4 (development) and E1–E8 (evaluation), each
`<block>_normal` and `<block>_tube_leak`.

These are the files written by the run itself (frozen plan `rerun/reconstructed/plan.json`, plan
SHA-256 `0837294b86ff6b11c3796e7713c771329644cfdf78bd1d6b120f8c9c4b5d4efd`). They are published
unchanged. Before publication the JSON content, the Parquet metadata and text columns, and the NPZ
member names and arrays were checked for contact details, user accounts, local paths and private
links; none were found, so no redacted copy exists.

## Download and verify

```
git clone --depth 1 --single-branch --branch data/recon24_20261213 https://github.com/CAPTW/boilerlens.git recon24_logs
cd recon24_logs && sha256sum -c SHA256SUMS
```

Single files: `https://raw.githubusercontent.com/CAPTW/boilerlens/<commit>/<file>`, where `<commit>` is
`104753d8c1ba3d5b30ece9a9b4204d53816c75a6` (the commit that added the 72 files; a fixed address) or
`data/recon24_20261213`.

## Re-analyse

In a clone of `main` with Python 3.12.3 and `requirements-lock.txt`:

```
python -B code/reconstructed_report.py --run-id recon24_20261213 --logs-dir ../recon24_logs --out reanalysis_recon24
```

The script checks the plan, run manifest, registry, records, the 24 engine-configuration hashes and
every file's size and SHA-256 before it writes anything, and stops on any mismatch.
