"""Review 3, item 3: does the readiness check look at the inputs the runner will use,
and do valid input changes reach the engine configuration?

Runs against the code directory given by --code (for example a worktree of an
earlier commit) so the same script shows the behaviour before and after a fix.
Writes nothing into the repository; temporary files only.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import inspect
import json
import sys
import tempfile
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", type=Path, required=True)
    args = ap.parse_args()
    code = args.code.resolve()
    sys.path.insert(0, str(code))
    rerun_study = importlib.import_module("rerun_study")
    rerun_runner = importlib.import_module("rerun_runner")
    root = code.parent
    plan = rerun_study.load_plan(root / "rerun" / "rerun_plan.json")
    blocks = sorted({b["block"] for b in json.loads((root / "data" / "block_design.json").read_text())["blocks"]})
    out: dict = {}

    # 1) nonexistent files with a malformed hash: what does the validator of each setting say?
    exe = rerun_study.executable_check
    bogus_load = {b: {"path": "private_inputs/does_not_exist.csv", "sha256": "z" * 64,
                     "time_column": "t", "value_column": "u", "interpolation": "previous"} for b in blocks}
    bogus_patch = [{"path": "private_inputs/does_not_exist.py", "sha256": "z" * 64,
                   "target": "boiler_pdm_sim/sensors/noise.py"}]
    p2 = json.loads(json.dumps(plan))
    p2["settings"]["load_realization"].update(value=bogus_load, status="confirmed", source="README.md")
    p2["settings"]["study_engine_patches"].update(value=bogus_patch, status="confirmed", source="README.md")
    fails = exe(p2, root)["failures"]
    out["nonexistent_files_z64"] = {
        "load_realization_failures": [f for f in fails if f.startswith("setting load_realization")][:2],
        "study_engine_patches_failures": [f for f in fails if f.startswith("setting study_engine_patches")][:2],
    }

    # 2) do valid tape / stream / sensor-table inputs change the engine configuration?
    td = Path(tempfile.mkdtemp())
    tape = td / "load.csv"
    tape.write_text("t,u\n0,0.5\n30,0.62\n21600,0.6\n", encoding="utf-8")
    h = hashlib.sha256(tape.read_bytes()).hexdigest()
    ov = rerun_study.overlays(plan, root)["D1_normal"]
    kw = {"root_dir": td} if "root_dir" in inspect.signature(rerun_runner.build_engine_config).parameters else {}
    base_cfg, _ = rerun_runner.build_engine_config(plan, ov, **kw)
    p3 = json.loads(json.dumps(plan))
    p3["settings"]["load_realization"].update(status="confirmed", source="synthetic", value={"D1": {
        "path": str(tape), "sha256": h, "time_column": "t", "value_column": "u", "interpolation": "previous"}})
    p3["settings"]["exogenous_stream_ids"].update(status="confirmed", source="synthetic",
                                                  value={"D1": {"load": 77, "sensor": 22, "fault": 33}})
    table = {ch: {"tau_s": 0.4, "noise_std": 0.02, "dropout_p": 0.0, "range_min": 0.0, "range_max": 12.0}
             for ch in ("drum_level", "drum_pressure", "steam_flow", "feedwater_flow")}
    p3["settings"]["sensor_table"].update(status="confirmed", source="synthetic", value=table)
    new_cfg, prov = rerun_runner.build_engine_config(p3, ov, **kw)
    out["valid_inputs_change_config"] = {
        "config_sha256_changed": rerun_runner.sha256_obj(base_cfg) != rerun_runner.sha256_obj(new_cfg),
        "scenario_type": new_cfg.get("scenario", {}).get("type"),
        "sim_sensor_seed": new_cfg.get("sim", {}).get("sensor_seed"),
        "scenario_seed_used": (new_cfg.get("scenario", {}).get("seed")
                               if new_cfg.get("scenario", {}).get("type") != "tape" else "not used by a tape"),
        "feedwater_sensor": new_cfg.get("sensors", {}).get("feedwater_flow"),
    }
    print(json.dumps(out, indent=2, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
