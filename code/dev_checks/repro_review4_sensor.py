"""Development check (4th review, item 2): the sensor configuration after merging.

Gives a complete synthetic plan (code/test_rerun_plan.py:_synthetic_root) a
sensor_table whose drum_pressure entry is only {"range_min": 30.0}.  The
public base config has drum_pressure range_max 20.0, so the merged sensor
would have range 30-20 bar.  For the code tree given by --code it reports:

  readiness   executable_check() pass/fail and its sensor_table messages
  runner      build_engine_config(): accepted or refused; if accepted, the
              drum_pressure node handed to the engine and the provenance
              status of each of its values
  engine      if accepted, a 20 s engine run: observed drum pressure and its
              quality flag

Synthetic plan and short engine run only; not a study result.

Usage: python -B code/dev_checks/repro_review4_sensor.py --code <repo>/code [--json out.json]
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", type=Path, required=True, help="code/ directory of the tree to test")
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    code = args.code.resolve()
    sys.path.insert(0, str(code))
    sys.path.insert(0, str(code.parent / "simulator_source" / "src"))
    rerun_study = importlib.import_module("rerun_study")
    rerun_runner = importlib.import_module("rerun_runner")
    sys.path.insert(0, str(HERE))
    from test_rerun_plan import SENSOR_TABLE, _synthetic_root  # synthetic generator (this tree)

    out: dict = {"code": str(code)}
    table = json.loads(json.dumps(SENSOR_TABLE))
    table["drum_pressure"] = {"range_min": 30.0}
    with tempfile.TemporaryDirectory() as td:
        root, plan = _synthetic_root(Path(td))
        plan["settings"]["sensor_table"]["value"] = table
        exe = rerun_study.executable_check(plan, root)
        out["readiness"] = {"passed": exe["passed"],
                            "sensor_table_failures": [f for f in exe["failures"] if "sensor_table" in f]}
    with tempfile.TemporaryDirectory() as td:
        plan = rerun_study.load_plan(code.parent / "rerun" / "rerun_plan.json")
        ov = rerun_study.overlays(plan, code.parent)["D1_normal"]
        tape = Path(td) / "load.csv"
        tape.write_text("t,u\n0,0.50\n21600,0.50\n", encoding="utf-8")
        plan["settings"]["load_realization"] = {"status": "confirmed", "source": "synthetic", "value": {
            "D1": {"path": "load.csv", "sha256": hashlib.sha256(tape.read_bytes()).hexdigest(), "time_column": "t",
                   "value_column": "u", "interpolation": "previous"}}}
        plan["settings"]["sensor_table"] = {"status": "confirmed", "source": "synthetic", "value": table}
        try:
            cfg, prov = rerun_runner.build_engine_config(plan, ov, horizon_s=20.0, root_dir=Path(td))
        except ValueError as exc:
            out["runner"] = {"accepted": False, "error": str(exc)}
        else:
            node = cfg["sensors"]["drum_pressure"]
            out["runner"] = {"accepted": True,
                             "drum_pressure_node": {k: node.get(k) for k in ("range_min", "range_max", "tau_s", "noise_std", "sample_period_s")},
                             "provenance": [{k: p[k] for k in ("config_path", "status", "source")} for p in prov
                                            if p["config_path"].startswith("sensors.drum_pressure")]}
            rows, _ = rerun_runner.run_engine(cfg)
            last = rows[-1]
            q = [k for k in last if "quality" in k and "drum_pressure" in k]
            out["engine"] = {"time_s": last.get("time"), "obs/drum_pressure": last.get("obs/drum_pressure"),
                             "truth/drum_pressure": last.get("truth/drum_pressure"),
                             **{k: last.get(k) for k in q}}
    text = json.dumps(out, indent=1, default=str)
    if args.json:
        args.json.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
