"""Development check (3rd review, item 1): leak progression must not act on commands.

Builds the D1 tube-leak engine configuration with the rerun runner, shortens
it (horizon 16 s, onset 2 s, progression 4 s, k = 1e-6 kg/s/sqrt(bar)) and
runs three variants:

  progress_actuation  safety.fault_progress_actuation = True (original engine
                      default; the behaviour of the runner before this fix)
  runner              the runner's configuration (progress thresholds recorded
                      only; ProcessSafetyMonitor unchanged)
  process_limit       the runner's configuration with the pressure trip limit
                      lowered below the operating pressure, so that the
                      process protection itself must trip

and reports, at t = 6 s, the plant state, safety labels and commands.
Development check only; not a study result.

Usage: PYTHONPATH=simulator_source/src python -B code/dev_checks/repro_review3_protection.py [--json out.json]
"""
from __future__ import annotations

import argparse
import json
import sys
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "code"))
sys.path.insert(0, str(ROOT / "simulator_source" / "src"))

import rerun_runner  # noqa: E402
import rerun_study  # noqa: E402

LEAK = {"onset_s": 2.0, "progression_duration_s": 4.0, "leak_severity_k": 1e-6}


def leak_config() -> dict:
    plan = rerun_study.load_plan(ROOT / "rerun" / "rerun_plan.json")
    ovs = rerun_study.overlays(plan, ROOT)
    ep = next(e for e, o in ovs.items() if o["block"] == "D1" and o["episode_settings"]["condition"]["value"] == "tube_leak")
    cfg, _ = rerun_runner.build_engine_config(plan, ovs[ep], horizon_s=16.0, leak_override=LEAK)
    return cfg


def run(cfg: dict, t_report: float = 6.0) -> dict:
    from boiler_pdm_sim.simulator import Simulator

    rows = Simulator(seed=int(cfg["sim"]["seed"])).run(cfg)
    r = min(rows, key=lambda x: abs(float(x["time"]) - t_report))
    trip_rows = [float(x["time"]) for x in rows if x.get("label/safety_state") == "trip"]
    events = sorted({e for x in rows for e in x.get("label/event_log", []) if "trip" in e or "alarm" in e})
    return {
        "t": float(r["time"]),
        "drum_level_m": float(r["truth/drum_level"]),
        "drum_pressure_bar": float(r["truth/drum_pressure"]),
        "m_leak_kg_s": float(r.get("truth/m_leak", float("nan"))),
        "safety_state": r["label/safety_state"],
        "trip_faults": list(r["label/trip_faults"]),
        "fuel_cmd": float(r["meta/fuel_cmd"]),
        "fw_cmd": float(r["meta/fw_cmd"]),
        "steam_cmd": float(r["meta/steam_demand_cmd"]),
        "first_trip_s": trip_rows[0] if trip_rows else None,
        "fault_progress_trip_count_end": float(rows[-1].get("meta/fault_progress_trip_count", float("nan"))),
        "events": events,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    base = leak_config()
    old = deepcopy(base)
    old["safety"]["fault_progress_actuation"] = True
    lim = deepcopy(base)
    lim["safety"]["process"]["trip"]["pressure_H"] = 5.0
    lim["safety"]["process"]["alarm"]["pressure_H"] = 4.5
    out = {"label": "development check, not a study result", "leak_override": LEAK,
           "progress_actuation": run(old), "runner": run(base), "process_limit": run(lim)}
    txt = json.dumps(out, indent=2)
    print(txt)
    if args.json:
        args.json.write_text(txt + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
