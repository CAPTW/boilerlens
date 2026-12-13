[Run README](../../README.md)

# Reanalysis of the downloaded raw logs (2026-12-13)

A check that the published raw logs of run `recon24_20261213` give the published analysis. It
reanalyses recorded logs; it does not run the simulator again.

| Step | What was done | Result |
|---|---|---|
| Download | The 72 raw log files were fetched again into a new, empty directory from `https://raw.githubusercontent.com/CAPTW/boilerlens/104753d8c1ba3d5b30ece9a9b4204d53816c75a6/<file>`, and separately by cloning the branch `data/recon24_20261213`. | 72 files, 173,271,044 bytes in each copy |
| Checksums | `sha256sum -c SHA256SUMS` in the downloaded directory; the downloaded `LOG_CHECKSUMS.csv` compared with [../LOG_CHECKSUMS.csv](../LOG_CHECKSUMS.csv). | 72 OK, 0 failed; the two `LOG_CHECKSUMS.csv` are identical |
| Input check | `code/reconstructed_report.py` with the run's own frozen plan [plan.json](../../../rerun/reconstructed/plan.json) (`plan_sha256` 0837294b…4efd), before writing anything: plan hash against the manifest and registry, engine configuration hashes of all 24 runs across manifest, registry, frozen plan, run records and a rebuild from the plan, analysis code hashes against the plan pins, and every log's presence, size and SHA-256. | Passed |
| Reanalysis | `python -B code/reconstructed_report.py --run-id recon24_20261213 --logs-dir <download> --out <new dir>` | Wrote 16 analysis files |
| Comparison | `python -B code/dev_checks/compare_reanalysis.py <new dir>` against [../analysis](../analysis/); output in [compare_output.txt](compare_output.txt). | 14 files byte-identical; the 2 SVG figures identical apart from their creation date and the ids matplotlib generates for clip paths |

Environment: Python 3.12.3, numpy 1.26.4, scipy 1.13.1, pandas 2.2.2, pyarrow 16.1.0, iapws 1.5.5,
PyYAML 6.0.1 (the versions pinned in the plan).

Values compared through those tables include the thresholds (S 3.398, F 2.345, D 2.810, C 2.786),
first-alarm times and delays per block, the not-detected and protection-trip statuses (command
residual: 3 not detected, 4 ended by a trip first), the lead times, the alarms in normal runs
(evaluation: command and combined in 2 of 8 runs, 45.33 h; development: none) and the leak-to-steam
flow ratio at the alarm. No value differed.

`SUMMARY_KO.md` was regenerated on the same day with wording changes only (the "faster than C" column
label, the paired F−C difference stated next to the medians, and the command-residual explanation
marked as untested). Its numbers come from the same tables and did not change. The comparison above
was made with that wording, so `SUMMARY_KO.md` is byte-identical too.
