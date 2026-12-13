[Home](../README.md) · [Quick start](../REPRODUCIBILITY.md) · [Documentation](README.md)

# Simulator source provenance

Since the fix-candidate work (branch `claude/boilerlens-fix-candidate`, PR #1), the [simulator_source](../simulator_source/)
directory is a **fixed runtime (수정 실행본)**, not the unchanged preserved snapshot. It
contains **161 tracked files** (`git ls-files simulator_source`): the 156 files of the snapshot, of
which eleven runtime modules were modified, plus one new module and four new regression-test files.
The unchanged 156-file snapshot is the one
distributed with [v1.0.6-pub053-r2](https://github.com/CAPTW/boilerlens/releases/tag/v1.0.6-pub053-r2)
and at base commit `dfa7332`. Neither version is the exact study-time working tree that generated the
manuscript trajectories.

| Changed in the fix candidate | Purpose |
|---|---|
| `control/pid.py` | Invalid input or time step no longer corrupts PID state; exact discrete back-calculation |
| `control/three_element.py` | Manual-to-cascade transfer initialises the outer loop in flow-trim units; invalid commands are held |
| `sensors/sensor_model.py`, `sensors/drum_level_dp.py` | Missing level stays missing with bad quality; filters use elapsed time |
| `sensors/conditioner.py` (new), `pipeline/step_loop.py` | Observation feedback limited to four channels with a 10 s hold, then unavailable |
| `schema.py` | Registers the new observation-conditioning, transfer and actuator-hold event names, so strict event validation accepts them (additive) |
| `degradation/scheduler.py`, `simulator.py` | Optional switch `fault_progress_actuation`: when false, fault-progression thresholds are recorded only and process protection alone sets the safety state; default keeps the original behaviour |
| `pipeline/config_types.py` | Optional separate sensor random stream `sim.sensor_seed`; unset keeps the original behaviour |
| `scenarios/profile.py`, `scenarios/scenario.py` | Optional recorded load tape (`scenario.type: tape`) with no random draws |
| `tests/test_fix_candidate_*.py` (4 new) | Regression tests for the above |

Problems, reproductions, tests and the open question of impact on the original study are in the
[change and impact report](fix_candidate/CHANGE_IMPACT_REPORT_KO.md). Engine code exists only in
`simulator_source/`; it is not duplicated elsewhere.

## Engine used by the reconstructed-configuration study

The new 24-run study (`recon24_20261213`) ran this fixed runtime, not the preserved snapshot and not the
study-time source. Its frozen plan [plan.json](../rerun/reconstructed/plan.json) pins the engine tree
(95 files, `engine_tree_sha256` `9807c8e7…272b`), the base configuration, the six study and analysis code
files, the inputs, the package versions (Python 3.12.3) and the SHA-256 of each of the 24 merged engine
configurations; each run record repeats its configuration hash. The runner refuses to start when any of
these differ. The engine has not changed since that run.

## Public identity

| Reference | What it identifies |
|---|---|
| Local development base `4fea4646723f04db41583cb682bac8b62c44bc05` | The upstream base recorded during original packaging. |
| [v1.0.6 release](https://github.com/CAPTW/boilerlens/releases/tag/v1.0.6-pub053-r2) | The frozen companion version cited by the manuscript. |
| [Current file manifest](FILE_MANIFEST.json) | Paths, byte counts and SHA-256 hashes for this documentation checkout. |
| Branch [`data/recon24_20261213`](https://github.com/CAPTW/boilerlens/tree/data/recon24_20261213), commit `104753d` | The 72 raw log files of the reconstructed-configuration study, with `SHA256SUMS`. |

The upstream development history is private and is not included here. The local
base identifier alone is not a publicly retrievable upstream release. Use the
public companion commit and its file manifest to identify the distributed bytes.
Read the manifest from the same commit or tag as the files you are checking.

## Base settings and study settings

The original simulation archive,
`observable_baseline_study_20260915T215200Z_be142b32.zip`, contains the study-time
`source_copy/`, including pilot and study economizer-leak patches and their
applied configurations.

| Setting | Public base configuration (snapshot and fixed runtime) | Recorded study setup |
|---|---|---|
| Time step | `1.0 s` | `2.0 s` |
| Closed-loop source | `truth` | `obs` |
| Episode horizon | `3,600 s` | `21,600 s` |
| Study patches | Not applied to this snapshot | Preserved in the external study archive |

The public values are in [ab4_marine_aux.yaml](../simulator_source/configs/ab4_marine_aux.yaml).
The recorded study protection policy is
`process_protection_without_schedule_severity_oracle`. It is a study-time
configuration detail, not a claim that the public base YAML reproduces that setup.

Use the separate [R2 archive](DATA_PROVENANCE.md#study-and-archive-lineage) for
reanalysis of frozen observations. To regenerate the original simulation, obtain
the actual study-time source, settings and inputs. Do not apply a patch again to
a study copy that already includes it.

## Historical packaging comparison

The [original v1.0.6 packaging record](https://github.com/CAPTW/boilerlens/blob/v1.0.6-pub053-r2/docs/SOURCE_PROVENANCE.md)
reported the following comparison with the author's local upstream files:

| Files | Recorded relationship at initial packaging |
|---:|---|
| 146 | Matched the local base Git blobs. |
| 8 | Matched workstation files with line-ending differences from the base blobs. |
| 1 | Specification document matched the workstation copy. |
| 1 | License copied from the upstream root. |

These are historical packaging statements, not a fresh comparison with private
upstream history. Earlier workstation byte hashes can differ from normalized
public files. The current [machine-readable manifest](FILE_MANIFEST.json) and
[readable inventory](FILE_MANIFEST.md) are the byte-identity references; a second
independently maintained hash table is intentionally avoided.

## Snapshot exclusions and inherited documentation

The snapshot omits private Git history, environments, bulk research datasets,
external FMUs and upstream workspace/support files that are not part of the
selected source distribution.

The preserved upstream README and design documents describe that larger
development workspace. Some example commands refer to excluded scripts or
directories. In particular, the design document's `../blueprint.md` link points
to an excluded upstream file. Follow this companion's
[reproduction guide](REPRODUCTION_GUIDE.md) for commands supported by the public
layout; the upstream documents remain unchanged as source records.

Two tests in the retained non-slow simulator suite also refer to excluded
workspace/governance files. Their failures are disclosed in
[known limitations](KNOWN_LIMITATIONS.md#simulator-test-scope). This does not
change the identity or scope of the seven core modules' recorded test results.

## License and attribution

The snapshot retains its [upstream MIT license](../simulator_source/LICENSE).
External dependencies have separate terms described in
[third-party notices](../THIRD_PARTY_NOTICES.md). AI-assisted development roles
and the limits of the available session evidence are documented in
[AI usage](AI_USAGE_AUDIT.md).
