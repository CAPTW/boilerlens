[Home](../README.md) · [Quick start](../REPRODUCIBILITY.md) · [Documentation](README.md)

# Known limitations

This page states the limits of the public companion and its recorded evidence.
Use the [reproduction guide](REPRODUCTION_GUIDE.md) for commands and detailed
report interpretation.

## Public data coverage

The public clone contains no original NPZ files. The 48 observation/trace
archives, per-episode applied configurations and study-patched source tree are
external inputs. Public-only checks can verify preserved tables and synthetic
fixtures; they cannot refit or independently regenerate the original trajectories.
See [data provenance](DATA_PROVENANCE.md).

The included simulator began as the public base snapshot distributed with v1.0.6 and now carries
the fixes described in the [change and impact report](fix_candidate/CHANGE_IMPACT_REPORT_KO.md). It is
not the study-time source tree that generated the R2 trajectories, and its public base configuration
uses different time-step and feedback settings from the study. See
[source provenance](SOURCE_PROVENANCE.md).

## Numerical and figure checks

- Use the pinned Python 3.12.3 environment, including `iapws==1.5.5`, for the
  documented IF97 calculations. The runtime reports backend availability and
  version; it does not enforce version equality by itself.
- An explicit `--allow-approx-density` run is diagnostic. It can produce different
  scores, thresholds and numerical comparisons.
- Figure generation can succeed with the approximate backend. Read the backend
  and override fields; successful plotting does not establish IF97 equivalence.
- Archive figure mode regenerates Figure 4 from CSV, recomposes Figures 1–2 and
  copies Figures 3 and 5–7. It does not regenerate the missing raw curves.
- CSV comparison success is based on numerical, key and display-format rules.
  It does not imply byte identity. Image metadata and rendering can also differ
  across plotting environments.

Without an archive opt-in, missing raw inputs produce an error before
reconstruction and plotting, after backend metadata has been collected.
Archive flags do not force archive mode when all 48 raw files are present. See the
[mode and exit-code table](REPRODUCTION_GUIDE.md#4-read-the-reports-and-exit-codes).

## Synthetic-test scope

The companion tests in `code/test_analysis.py` (eight in the frozen release, nine since the fix-candidate work) use isolated synthetic fixtures. With `iapws` available,
the forced-fallback test expects 132 array comparisons to pass and 12 to fail.
When it is unavailable, that IF97 comparison branch is skipped. A passing
synthetic suite alone does not prove reproduction of the external study data.

## Simulator-test scope

These are historical results retained with the v1.0.6 release:

| Test selection | Recorded outcome |
|---|---|
| Seven core physics/property/protocol modules, with `iapws==1.5.5` | 88 passed |
| Non-slow suite: `pytest -m "not slow"` | 151 passed, two skipped, one deselected, two failed |
| Seven non-`iapws` contract/smoke modules | 45 passed, one skipped |

The two non-slow failures are
`test_governance_policy_enforces_classification_and_retention` and
`test_workspace_compatibility_paths_exist`. They require excluded upstream
workspace/governance files. The two skipped items are external-FMU tests; the
deselected item is the slow 24 h gate. These results do not establish that the
entire simulator suite passes or that the slow gate was rerun.

Evidence: [fresh-clone log](execution_logs/fresh_clone_reproduction_log.json)
and [non-slow integration log](execution_logs/pytest_ab4_integration_log.txt).

## Fix-candidate branch (재실험 전 수정 후보)

The fix-candidate runtime changes controller and sensor behaviour. Its regression tests show that the
listed defects are fixed in the public code; they do not show how the original study results would
change, because the study source, applied configurations and NPZ files are not available here. The
[change and impact report](fix_candidate/CHANGE_IMPACT_REPORT_KO.md) gives the evidence and the open
items. Paths that were checked but left unchanged:

- **Auto three-element mode:** with the public configuration the feedwater command saturates at 1.0.
  The study used manual start then cascade, so this mode was not changed.
- **Truth channels in sensor output:** unconfigured truth channels (for example `obs/m_leak`) still pass
  through the sensor model for logging. The controller and the monitor receive only the four conditioned
  observation channels, each row records whether that channel's sensor is configured
  (`meta/obs_sensor_configured_*`), and the rerun runner refuses a control channel without a sensor
  configuration. Unless the plan gives a machine-readable sensor table, the feedwater-flow sensor used by
  the runner is an assumption (the public base config has none).
- **Invalid-input transfer policy:** when the level input is unavailable at a manual-to-cascade
  transfer, the transfer is deferred, the valve is held at its position and the level and flow PI
  states are preserved until valid inputs return. During normal cascade operation an expired level input
  is different: the outer level PI holds its last output and the inner flow PI keeps updating while the
  steam-flow and feedwater-flow inputs are valid. Both are explicit control behaviours of the fix
  candidate, not a certified safe-stop policy.
- **Fault-progress protection:** the engine default still lets the fault-progress alarm and trip
  (progress 0.7 and 1.0, an oracle of the leak schedule) act on the commands. The rerun runner turns
  this off (`safety.fault_progress_actuation: false`): in rerun logs the progress thresholds are recorded
  only and do not act on actuator commands. The existing process protection and the controller- and
  sensor-state protection of `ProcessSafetyMonitor` (level and pressure limits, low feedwater flow,
  controller saturation timeout, sensor bad-quality alarm) stay in force; the protection logic is unchanged.
- **Exogenous inputs:** integer stream IDs are used as numpy seeds; whether they reproduce the original
  generator states cannot be checked without the study source. A recovered study engine file that
  differs from the candidate engine is reported, never copied in.
- **Feedwater temperature:** the ab4 backend uses the configured temperature for rated calibration but
  60 °C in the dynamics unless a boundary input is given. The study value is 60 °C; other values are
  unverified.
- **Blowdown:** the physics uses absolute time (first 60 s of each 1,800 s). When a raw file has no
  blowdown channel, analysis reconstructs the schedule from t = 0 and labels that source.
- **Uncompensated DP installation, fouling and incomplete combustion:** not on the leak-experiment path;
  unverified.

An exact rerun of the original R2 study with the fixed engine is still not possible, because the
study-time source, applied configurations and NPZ files are not available; see the
[rerun guide](../rerun/RERUN_GUIDE_KO.md). Results with the fixed engine are published instead as a new
experiment with reconstructed settings, the full 24-run study described below.

## Manuscript and citation evidence

Formatted manuscript files and the journal template are not distributed here.
Static reports identify their DOCX/PDF inputs by SHA-256. Historical Word COM
logs record citation editing operations but do not contain an input hash or
execution timestamp sufficient to bind those operations to the latest DOCX.

Do not treat a reused dynamic log as a new Word COM execution. The
[manuscript verification report](../manuscript_verification/LATEST_MANUSCRIPT_VERIFICATION_REPORT.md)
separates the evidence. Local Microsoft Word checks require Word and Windows;
static or LibreOffice checks do not substitute for a fresh Word COM run.

## Installation and inherited source examples

The supported companion setup is `python -m pip install -r requirements-lock.txt`
in an isolated Python 3.12.3 environment. Editable installation of the repository
root is not a supported workflow: the current flat layout contains multiple
top-level packages. Optional manuscript tools can be installed directly as
described in [third-party notices](../THIRD_PARTY_NOTICES.md).

Preserved upstream documents may refer to files excluded from this snapshot.
The current companion guide, rather than those historical workspace examples,
defines the supported reproduction procedure.

## Reconstructed-configuration study

The [reconstructed-configuration study](../results_reconstructed/README.md) is a new experiment with
the fixed engine. Settings missing from the public materials were filled from the public base
configuration or chosen anew, and each is labelled in
[SETTINGS_PROVENANCE.md](../rerun/reconstructed/SETTINGS_PROVENANCE.md). The load tapes and random
draws are new. Its results therefore cannot be compared one to one with the preserved R2 values,
and differences cannot be assigned to a single cause. With four development and eight evaluation
blocks, medians and counts are uncertain and no statistical test was made. In this run the feedwater
command was at 0.95 or above for 9 to 20% of the monitored time even in normal runs, which limits the
command-residual signal; this is a possible explanation that was not tested separately, and whether
the reconstructed feedwater settings match the original study is not established. All 72 per-run raw
log files are published on the branch
[`data/recon24_20261213`](https://github.com/CAPTW/boilerlens/tree/data/recon24_20261213) with their
SHA-256 values; a fresh download reanalysed with the run's frozen plan gave the published tables
(see the [results README](../results_reconstructed/README.md#raw-logs)). The leaks were well developed
when alarms were confirmed (leak flow 24 to 49% of steam flow), so the study makes no claim about
small or early-stage leaks. No alarm in the eight evaluation normal runs is not a false-alarm rate of
zero.

## Evidence and publication status

The v1.0.6 tag remains the manuscript's frozen cited version. Later documentation
maintenance on `main` does not modify the tag. The reconstructed-configuration study is new
simulation evidence under its own run ID; it does not change the R2 evidence.
Private development-session details in the [AI disclosure](AI_USAGE_AUDIT.md)
are author-reported history; the underlying private session database is not
published here. This repository does not establish journal acceptance or a
publication DOI.
