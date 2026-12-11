"""Reproduce defects A-E of the public simulator snapshot (development check only).

Usage:
    python -B code/dev_checks/repro_defects_a_to_f.py --src simulator_source/src [--json OUT]

Run it once against the baseline source (commit dfa7332) and once against the
fix-candidate source.  It prints the raw behaviour; it does not assert, so the
same script documents both the failure and the corrected behaviour.  Defect F
(event-definition fallback in code/reproduce_analysis.py) is exercised by
code/test_analysis.py instead, because it needs no simulator.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path


def _finite_or_str(x):
    return x if isinstance(x, (int, float)) and math.isfinite(x) else str(x)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--json")
    args = ap.parse_args()
    sys.path.insert(0, str(Path(args.src).resolve()))
    import numpy as np
    from boiler_pdm_sim.control.pid import PID
    from boiler_pdm_sim.sensors.sensor_model import SensorModel

    out: dict = {}

    # A: non-finite error into the PID (kp=0.7, ki=0.02, dt=2 s)
    pid = PID(kp=0.7, ki=0.02, kd=0.0, umin=0.0, umax=1.0)
    seq = []
    for e in (0.1, float("nan"), 0.1, 0.1):
        u = pid.update(e, 2.0)
        seq.append(_finite_or_str(u))
    out["A_outputs"] = seq
    out["A_integrator"] = _finite_or_str(pid._i)
    pid2 = PID(kp=0.7, ki=0.02, kd=0.0, umin=0.0, umax=1.0)
    pid2.update(0.1, 2.0)
    u_bad_dt = pid2.update(0.1, float("nan"))
    out["A_bad_dt_output"] = _finite_or_str(u_bad_dt)
    out["A_bad_dt_integrator"] = _finite_or_str(pid2._i)

    # B: drum-level dropout with the study-style DP configuration
    level_cfg = {
        "sample_period_s": 1.0, "tau_s": 0.6, "noise_std": 0.0, "dropout_p": 1.0,
        "range_min": 0.0, "range_max": 1.5, "quality_flag_logic": "good",
        "nominal_pressure_bar": 7.0, "reference_leg_height_m": 1.5,
        "reference_leg_temp_C": 60.0, "radar": {"enabled": False},
    }
    sm = SensorModel({"drum_level": level_cfg}, np.random.default_rng(0))
    obs = sm.observe(0.0, {"drum_level": 0.85, "drum_pressure": 7.0})
    out["B_obs_drum_level"] = _finite_or_str(obs.get("drum_level"))
    out["B_quality"] = sm.last_quality_flags().get("drum_level")

    # C: back-calculation anti-windup at dt = 2 s (fresh PID each time)
    c_out = {}
    for err in (1.0, 2.0, 4.0):
        p = PID(kp=0.7, ki=0.02, kd=0.0, umin=0.0, umax=1.0)
        c_out[str(err)] = round(p.update(err, 2.0), 6)
    out["C_first_step_output_vs_error"] = c_out

    # E: first-order sensor lag driven by configured period instead of elapsed time
    cfg_e = {"x": {"sample_period_s": 1.0, "tau_s": 1.0}}
    sm_e = SensorModel(cfg_e, np.random.default_rng(0))
    sm_e.observe(0.0, {"x": 0.0})
    y = sm_e.observe(2.0, {"x": 1.0})["x"]
    out["E_step_response_after_2s"] = round(float(y), 6)
    out["E_expected_exact_2s"] = round(1.0 - math.exp(-2.0), 6)
    out["E_expected_if_1s"] = round(1.0 - math.exp(-1.0), 6)

    # E (unsampled channel passes truth through unchanged)
    sm_t = SensorModel({"drum_level": {"sample_period_s": 1.0}}, np.random.default_rng(0))
    o_t = sm_t.observe(0.0, {"drum_level": 0.85, "level_true_internal": 0.83})
    out["truth_passthrough_channels"] = sorted(k for k in o_t if k != "drum_level")

    print(json.dumps(out, indent=2))
    if args.json:
        Path(args.json).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
