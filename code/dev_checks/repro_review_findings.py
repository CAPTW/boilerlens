"""Reproduce the independent-review findings on a given simulator source tree.

Development check (not a study run).  Usage, from the repository root:

  PYTHONPATH=<tree>/simulator_source/src python -B code/dev_checks/repro_review_findings.py \
      --label <name> --out <json>

The same script is run on candidate 60c7b15 (the reviewed head) and on the
current head; it only uses public entry points and adapts to the
ObservationConditioner signature of each tree.
"""
from __future__ import annotations

import argparse
import inspect
import json
import math
from copy import deepcopy
from pathlib import Path

import numpy as np
import yaml

from boiler_pdm_sim.control.loops import BoilerControl
from boiler_pdm_sim.sensors.conditioner import ObservationConditioner
from boiler_pdm_sim.sensors.sensor_model import SensorModel
from boiler_pdm_sim.simulator import Simulator

CFG_PATH = Path(__file__).resolve().parents[2] / "simulator_source" / "configs" / "ab4_marine_aux.yaml"


def public_cfg() -> dict:
    return yaml.safe_load(CFG_PATH.read_text(encoding="utf-8"))


def _f(x):
    x = float(x)
    return x if math.isfinite(x) else None


def stale_hold() -> dict:
    """DP level sensor sample period 4 s, call period 2 s; every real sample after 4 s dropped."""
    cfg = public_cfg()
    lvl = deepcopy(cfg["sensors"]["drum_level"])
    lvl.update(sample_period_s=4.0, noise_std=0.0, drift_per_hour=0.0, dropout_p=0.0, tau_s=0.0)
    sm = SensorModel({"drum_level": lvl}, np.random.default_rng(1))
    cond = ObservationConditioner(channels=("drum_level",), max_hold_s=10.0)
    takes_info = "sample_info" in inspect.signature(cond.condition).parameters
    out = []
    for k in range(0, 17):
        t = 2.0 * k
        params = {"sensors": {"drum_level": {"dropout_p": 1.0}}} if t >= 4.0 else None
        truth = {"drum_level": 0.85, "drum_pressure": 7.0, "feedwater_flow": 1.3, "steam_flow": 1.3}
        obs = sm.observe(t, truth, params)
        q = sm.last_quality_flags()
        if takes_info:
            cond.condition(t, obs, q, sm.last_sample_info())
        else:
            cond.condition(t, obs, q)
        out.append({"t": t, "obs": _f(obs["drum_level"]), "quality": q.get("drum_level"), "status": cond.status["drum_level"]})
    at32 = next(r for r in out if r["t"] == 32.0)
    first_unavail = next((r["t"] for r in out if r["status"] == "unavailable"), None)
    return {"available_at_32s": at32["status"] != "unavailable", "first_unavailable_t": first_unavail, "trace": out}


def _transfer_ctl(level_pid_override=None):
    cfg = public_cfg()["control"]
    cfg["mode"] = "cascade"
    cfg["mode_schedule"] = [{"start_s": 0.0, "mode": "manual", "duration_s": 60.0}, {"start_s": 60.0, "mode": "cascade"}]
    return BoilerControl(cfg), cfg


def transfer_case(fw_flow: float) -> dict:
    ctl, cfg = _transfer_ctl()
    y = {"drum_level": 0.85, "drum_pressure": 7.0, "steam_flow": 1.3, "feedwater_flow": fw_flow}
    for t in range(0, 60, 2):
        ctl.step(float(t), y, 2.0, 0.55)
    coord = ctl._coordinator
    before = coord.feedwater_actuator.position
    cmd = ctl.step(60.0, y, 2.0, 0.55)
    evs = list(ctl.pop_events())
    flow = coord.flow_pid
    return {
        "fw_flow": fw_flow,
        "valve_before": before,
        "fw_cmd_after": float(cmd["fw_cmd"]),
        "flow_pid_out_after": float(flow._out),
        "level_pid_out_after": float(coord.level_pid._out),
        "events": evs,
    }


def transfer_nan_level() -> dict:
    ctl, cfg = _transfer_ctl()
    y = {"drum_level": 0.83, "drum_pressure": 7.0, "steam_flow": 1.3, "feedwater_flow": 1.3}
    for t in range(0, 60, 2):
        ctl.step(float(t), y, 2.0, 0.55)
    coord = ctl._coordinator
    i_before = float(coord.level_pid._i)
    y_nan = dict(y, drum_level=float("nan"))
    cmd60 = ctl.step(60.0, y_nan, 2.0, 0.55)
    ev60 = list(ctl.pop_events())
    i_after = float(coord.level_pid._i)
    cmd62 = ctl.step(62.0, y_nan, 2.0, 0.55)
    cmd64 = ctl.step(64.0, y, 2.0, 0.55)
    ev64 = list(ctl.pop_events())
    return {
        "level_integral_before": i_before,
        "level_integral_after_nan_transfer": i_after,
        "fw_cmd": [float(cmd60["fw_cmd"]), float(cmd62["fw_cmd"]), float(cmd64["fw_cmd"])],
        "events_60": ev60,
        "events_64": ev64,
    }


def strict_schema_run() -> dict:
    cfg = public_cfg()
    cfg["sim"].update(dt=2.0, horizon_s=20.0, seed=7)
    cfg["sim"].setdefault("timebase", {}).update(controller_dt_s=2.0, sensor_dt_s=2.0, logger_dt_s=2.0)
    cfg["control"].update(closed_loop_source="obs", mode="cascade",
                          mode_schedule=[{"start_s": 0.0, "mode": "manual", "duration_s": 6.0}, {"start_s": 6.0, "mode": "cascade"}])
    cfg["validation"] = {"schema_strict": True}
    try:
        rows = Simulator(seed=7).run(cfg)
        return {"ok": True, "rows": len(rows)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:300]}


def obs_logging_run() -> dict:
    cfg = public_cfg()
    cfg["sim"].update(dt=2.0, horizon_s=20.0, seed=7)
    cfg["sim"].setdefault("timebase", {}).update(controller_dt_s=2.0, sensor_dt_s=2.0, logger_dt_s=2.0)
    cfg["control"].update(closed_loop_source="obs")
    rows = Simulator(seed=7).run(cfg)
    keys = sorted(k for k in rows[0] if k.startswith("meta/obs_held_") or k.startswith("meta/obs_available_"))
    return {"conditioned_columns_logged": keys}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    res = {
        "label": a.label,
        "stale_hold": stale_hold(),
        "transfer_fw_1p1": transfer_case(1.1),
        "transfer_fw_2p0": transfer_case(2.0),
        "transfer_nan_level": transfer_nan_level(),
        "strict_schema_20s": strict_schema_run(),
        "obs_logging": obs_logging_run(),
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    short = {k: v for k, v in res.items() if k != "stale_hold"}
    short["stale_hold"] = {k: v for k, v in res["stale_hold"].items() if k != "trace"}
    print(json.dumps(short, indent=1, ensure_ascii=False)[:4000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
