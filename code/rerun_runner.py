"""Execution path for the planned post-fix rerun: plan + overlay -> engine config -> run -> files.

Stage: "재실험 전 수정 후보" (fix candidate before rerun).  One entrypoint
turns the rerun plan (rerun/rerun_plan.json) and the per-episode overlay
(code/rerun_study.py) into the configuration that the simulator engine reads,
runs the normal and tube-leak branch of each requested block, and writes
observations, truth, events and commands to a separate output directory
together with a manifest of hashes.

Profiles
  dev    short development run.  Any horizon / leak timing override is
         written into the manifest as an override; the output is labelled a
         reconstructed-configuration development run.  Assumed settings are
         allowed and listed.
  study  the 24-episode, 21,600 s run.  Refused unless the executable
         readiness check of code/rerun_study.py passes.  (Not run in this PR.)

Alarms are not computed here and nothing in the engine reads them: detection
is applied afterwards by code/followup_analysis.py (record-only).  Leak
progression and future event times are inputs of the plant model only; the
controller and the monitor receive conditioned observations.

Usage (development run, 2 blocks, 900 s):
  python -B code/rerun_runner.py --profile dev --blocks D1,E1 --horizon-s 900 \
      --onset-s 300 --progression-s 600 --out rerun_outputs/dev/example
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from copy import deepcopy
from pathlib import Path
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import resolve_repo_root, sha256_file, write_json  # noqa: E402
import rerun_study  # noqa: E402

ROOT = resolve_repo_root()
sys.path.insert(0, str(ROOT / "simulator_source" / "src"))
BASE_CONFIG = ROOT / "simulator_source" / "configs" / "ab4_marine_aux.yaml"
CONTROL_CHANNELS = ("drum_level", "drum_pressure", "steam_flow", "feedwater_flow")
PRESERVED = ("results", "results_archived", "figures", "data", "results_posthoc_r2", "manuscript_verification")

# Sensor configuration for feedwater flow.  The public base config has no
# feedwater_flow sensor, so the simulator would pass plant truth through.  The
# runner therefore always configures it explicitly; the values mirror the
# steam-flow sensor of the base config and are an ASSUMPTION (Supplement
# Table S2 values are not machine-readable here).
ASSUMED_FEEDWATER_SENSOR = {
    "tau_s": 0.3, "noise_std": 0.01, "drift_per_hour": 0.0, "dropout_p": 0.0005,
    "range_min": 0.0, "range_max": 3.0, "quality_flag_logic": "good",
}


def _canon(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode("utf-8")


def sha256_obj(obj: Any) -> str:
    return hashlib.sha256(_canon(obj)).hexdigest()


def tree_sha256(paths: list[Path]) -> str:
    h = hashlib.sha256()
    for p in sorted(paths):
        h.update(str(p.relative_to(ROOT)).replace("\\", "/").encode())
        h.update(b"\0")
        h.update(hashlib.sha256(p.read_bytes()).hexdigest().encode())
    return h.hexdigest()


def code_identity() -> dict[str, Any]:
    def git(*args: str) -> str:
        try:
            return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True).stdout.strip()
        except Exception:  # noqa: BLE001
            return "unavailable"

    engine_files = list((ROOT / "simulator_source" / "src").rglob("*.py"))
    analysis_files = [p for p in (ROOT / "code").glob("*.py")]
    return {
        "git_commit": git("rev-parse", "HEAD"),
        "git_worktree_dirty": git("status", "--porcelain") not in ("", "unavailable"),
        "engine_source_sha256": tree_sha256(engine_files),
        "analysis_code_sha256": tree_sha256(analysis_files),
    }


def _value(plan: dict[str, Any], name: str) -> Any:
    return plan["settings"][name]["value"]


def build_engine_config(
    plan: dict[str, Any],
    overlay: dict[str, Any],
    *,
    horizon_s: float | None = None,
    leak_override: dict[str, float] | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Return (engine config, provenance list).

    Every value written into the engine config is listed in the provenance
    with its status: plan status (confirmed/documented/assumed), "base_config"
    for values inherited unchanged from the public base config (not known to
    equal the study configuration), or "dev_override".
    """
    cfg = yaml.safe_load(BASE_CONFIG.read_text(encoding="utf-8"))
    prov: list[dict[str, Any]] = []
    eps = overlay["episode_settings"]

    def put(path: str, value: Any, status: str, source: str) -> None:
        node = cfg
        keys = path.split(".")
        for k in keys[:-1]:
            node = node.setdefault(k, {})
        node[keys[-1]] = value
        prov.append({"config_path": path, "value": value, "status": status, "source": source})

    def from_plan(path: str, name: str, value: Any = None) -> None:
        item = plan["settings"][name]
        put(path, item["value"] if value is None else value, item["status"], f"plan:{name}")

    dt = float(_value(plan, "dt_s"))
    from_plan("sim.dt", "dt_s", dt)
    hz = float(_value(plan, "horizon_s"))
    if horizon_s is not None and abs(horizon_s - hz) > 1e-9:
        put("sim.horizon_s", float(horizon_s), "dev_override", f"--horizon-s (plan value {hz})")
    else:
        from_plan("sim.horizon_s", "horizon_s", hz)
    period = float(_value(plan, "controller_sensor_logger_period_s"))
    for key in ("controller_dt_s", "sensor_dt_s", "logger_dt_s"):
        from_plan(f"sim.timebase.{key}", "controller_sensor_logger_period_s", period)
    seed = int(eps["plant_seed"]["value"])
    put("sim.seed", seed, "confirmed", "data/episode_metadata.csv plant_seed (plant and sensor random stream)")
    # load realization: the study tape is missing; a seeded load-follow profile
    # around the base command is used and is the same for both branches
    put("scenario.type", "load_follow", "assumed", "load_realization missing; public load_follow profile")
    put("scenario.seed", seed, "assumed", "load stream ID missing; plant seed reused for both branches of the block")
    put("scenario.load_follow.base", float(eps["base_valve_command"]["value"]), "confirmed", "data/episode_metadata.csv base_regime")
    # sensors: every control channel gets an explicit configuration
    sens_period = float(_value(plan, "sensor_sample_period_s"))
    for ch in ("drum_pressure", "drum_level", "steam_flow"):
        from_plan(f"sensors.{ch}.sample_period_s", "sensor_sample_period_s", sens_period)
        prov.append({"config_path": f"sensors.{ch}.*", "value": "public base config noise/lag/dropout/range",
                     "status": "base_config", "source": "simulator_source/configs/ab4_marine_aux.yaml"})
    fw = dict(ASSUMED_FEEDWATER_SENSOR, sample_period_s=sens_period)
    put("sensors.feedwater_flow", fw, "assumed", "no feedwater_flow sensor in the base config; mirrors steam_flow")
    # control structure and gains (Supplement R2 S2.3)
    put("control.closed_loop_source", "obs", plan["settings"]["obs_feedback"]["status"], "plan:obs_feedback")
    hold = _value(plan, "obs_hold_policy")
    put("control.obs_conditioner", {"channels": list(CONTROL_CHANNELS), "max_hold_s": float(hold["max_hold_s"])},
        plan["settings"]["obs_hold_policy"]["status"], "plan:obs_hold_policy")
    put("control.strategy", "three_element", "documented", "Supplement R2 S2.3 (three-element cascade)")
    put("control.mode", str(_value(plan, "mode_after_hot_start")), plan["settings"]["mode_after_hot_start"]["status"], "plan:mode_after_hot_start")
    hot = float(_value(plan, "manual_hot_start_s"))
    put("control.mode_schedule", [{"start_s": 0.0, "mode": "manual", "duration_s": hot},
                                  {"start_s": hot, "mode": str(_value(plan, "mode_after_hot_start"))}],
        plan["settings"]["manual_hot_start_s"]["status"], "plan:manual_hot_start_s")
    mf = eps.get("manual_fuel_cmd", {})
    if mf.get("value") is None:
        raise ValueError(f"{overlay['episode']}: manual fuel command for this base command is not in the plan")
    put("control.manual_outputs.fuel_cmd", float(mf["value"]), mf["status"], "plan:manual_fuel_cmd_by_base_command")
    from_plan("control.manual_outputs.fw_cmd", "manual_feedwater_opening", float(_value(plan, "manual_feedwater_opening")))
    for name, key in (("level_pi", "drum_level_pid"), ("pressure_pi", "pressure_pid"), ("flow_pi", "feedwater_flow_pid")):
        v = _value(plan, name)
        for gain in ("kp", "ki", "antiwindup_gain"):
            from_plan(f"control.{key}.{gain}", name, float(v[gain]))
        from_plan(f"control.{key}.umin", name, float(v["limits"][0]))
        from_plan(f"control.{key}.umax", name, float(v["limits"][1]))
        put(f"control.{key}.kd", 0.0, "documented", f"plan:{name} (PI)")
    put("control.steam_flow_nominal_kg_s", 1.4, "documented", "Supplement R2 eq. (S5) F_max = 1.4 kg/s")
    put("control.level_trim_to_flow_gain", 0.5, "documented", "Supplement R2 eq. (S5) gain 0.5")
    acts = _value(plan, "actuators")
    for a in ("fuel", "feedwater", "steam"):
        from_plan(f"control.actuator.{a}.command_lag_s", "actuators", float(acts["lag_s"][a]))
        from_plan(f"control.actuator.{a}.rate_limit", "actuators", float(acts["rate_per_s"][a]))
        from_plan(f"control.actuator.{a}.deadband", "actuators", float(acts["deadband"][a]))
    bd = plan["settings"]["blowdown"]
    put("core_backend.blowdown", {"enabled": True, "period_s": 1800.0, "duration_s": 60.0, "flow_kg_s": 0.05}, bd["status"], "plan:blowdown")
    put("core_backend.T_fw_C", float(_value(plan, "feedwater_temperature_C")), plan["settings"]["feedwater_temperature_C"]["status"], "plan:feedwater_temperature_C")
    limits = _value(plan, "pressure_level_protection_limits")
    if limits is None:
        prov.append({"config_path": "safety.process.*", "value": "public base config limits", "status": "base_config",
                     "source": "pressure_level_protection_limits missing in plan"})
    else:
        put("safety.process", limits, plan["settings"]["pressure_level_protection_limits"]["status"], "plan:pressure_level_protection_limits")
    put("validation.schema_strict", True, "fix_candidate", "strict event schema in every rerun")
    # leak fault (plant model only)
    if eps["condition"]["value"] == "tube_leak":
        onset = float(eps["onset_s"]["value"])
        prog = float(eps["progression_duration_s"]["value"])
        k = float(eps["leak_severity_k"]["value"])
        status = "confirmed"
        src = "data/episode_metadata.csv"
        if leak_override:
            onset = float(leak_override.get("onset_s", onset))
            prog = float(leak_override.get("progression_duration_s", prog))
            k = float(leak_override.get("leak_severity_k", k))
            status, src = "dev_override", f"leak override {leak_override}"
        put("fault_instances", [{"name": "tube_leak", "type": "tube_leak", "onset_s": onset, "duration_s": prog,
                                 "k_leak_kg_s_per_sqrtbar": k, "severity": {"kind": "linear", "min": 0.0, "max": 1.0}}],
            status, src)
    else:
        put("fault_instances", [], "confirmed", "normal branch: no fault")
    for ch in CONTROL_CHANNELS:
        if not isinstance(cfg.get("sensors", {}).get(ch), dict):
            raise ValueError(f"control channel {ch} has no sensor configuration (truth passthrough refused)")
    return cfg, prov


LOG_PREFIXES = ("time", "truth/", "obs/", "meta/", "label/")


def rows_to_table(rows: list[dict[str, Any]]):
    import pandas as pd

    df = pd.DataFrame(rows)
    keep = [c for c in df.columns if c == "time" or c.startswith(LOG_PREFIXES[1:])]
    return df[keep]


def run_block(plan: dict[str, Any], overlays: dict[str, dict[str, Any]], block: str, out_dir: Path, *,
              horizon_s: float | None, leak_override: dict[str, float] | None) -> list[dict[str, Any]]:
    from boiler_pdm_sim.simulator import Simulator

    eps = [ep for ep, ov in overlays.items() if ov["block"] == block]
    if sorted(o["episode_settings"]["condition"]["value"] for o in (overlays[e] for e in eps)) != ["normal", "tube_leak"]:
        raise ValueError(f"block {block}: expected one normal and one tube_leak episode, got {eps}")
    records = []
    loads: dict[str, Any] = {}
    for ep in sorted(eps):
        ov = overlays[ep]
        cfg, prov = build_engine_config(plan, ov, horizon_s=horizon_s,
                                        leak_override=leak_override if ov["episode_settings"]["condition"]["value"] == "tube_leak" else None)
        rows = Simulator(seed=int(cfg["sim"]["seed"])).run(cfg)
        table = rows_to_table(rows)
        path = out_dir / f"{ep}.parquet"
        table.to_parquet(path, index=False)
        write_json(out_dir / f"{ep}.engine_config.json", cfg)
        write_json(out_dir / f"{ep}.provenance.json", prov)
        loads[ep] = table["meta/load_cmd"].to_numpy()
        records.append({
            "episode": ep, "block": block, "split": ov["episode_settings"]["split"]["value"],
            "condition": ov["episode_settings"]["condition"]["value"],
            "onset_s": next((p["value"][0]["onset_s"] for p in prov if p["config_path"] == "fault_instances" and p["value"]), None),
            "progression_duration_s": next((p["value"][0]["duration_s"] for p in prov if p["config_path"] == "fault_instances" and p["value"]), None),
            "leak_severity_k": next((p["value"][0]["k_leak_kg_s_per_sqrtbar"] for p in prov if p["config_path"] == "fault_instances" and p["value"]), None),
            "horizon_s": float(cfg["sim"]["horizon_s"]), "n_rows": int(len(table)),
            "log_file": path.name, "log_sha256": sha256_file(path),
            "engine_config_sha256": sha256_obj(cfg), "overlay_sha256": sha256_obj(ov),
            "status_counts": {s: sum(1 for p in prov if p["status"] == s) for s in sorted({p["status"] for p in prov})},
        })
    a, b = (loads[e] for e in sorted(eps))
    same = len(a) == len(b) and bool((a == b).all())
    for r in records:
        r["exogenous_load_identical_in_pair"] = same
    if not same:
        raise RuntimeError(f"block {block}: load command differs between the normal and leak branch")
    return records


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--plan", type=Path, default=Path("rerun/rerun_plan.json"))
    ap.add_argument("--profile", choices=("dev", "study"), default="dev")
    ap.add_argument("--blocks", default="D1,E1")
    ap.add_argument("--horizon-s", type=float)
    ap.add_argument("--onset-s", type=float)
    ap.add_argument("--progression-s", type=float)
    ap.add_argument("--leak-k", type=float)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    plan_path = args.plan if args.plan.is_absolute() else ROOT / args.plan
    plan = rerun_study.load_plan(plan_path)
    out = (args.out if args.out.is_absolute() else ROOT / args.out).resolve()
    if not str(out).startswith(str((ROOT / "rerun_outputs").resolve())):
        raise SystemExit("outputs must go under rerun_outputs/")
    if any(str(out).startswith(str((ROOT / p).resolve())) for p in PRESERVED):
        raise SystemExit("refusing to write into preserved directories")
    rep = rerun_study.readiness(plan, ROOT)
    if args.profile == "study":
        if not rep["rerun_ready"]:
            print(json.dumps(rep["executable_check"], indent=2, ensure_ascii=False))
            raise SystemExit("study profile refused: executable readiness check failed")
        if any(v is not None for v in (args.horizon_s, args.onset_s, args.progression_s, args.leak_k)):
            raise SystemExit("study profile takes no overrides")
    leak_override = {k: v for k, v in (("onset_s", args.onset_s), ("progression_duration_s", args.progression_s),
                                       ("leak_severity_k", args.leak_k)) if v is not None} or None
    out.mkdir(parents=True, exist_ok=True)
    overlays = rerun_study.overlays(plan, ROOT)
    blocks = [b.strip() for b in args.blocks.split(",") if b.strip()]
    episodes: list[dict[str, Any]] = []
    for block in blocks:
        episodes += run_block(plan, overlays, block, out, horizon_s=args.horizon_s, leak_override=leak_override)
    manifest = {
        "label": ("reconstructed-configuration development run; not a reproduction of the original runs"
                  if args.profile == "dev" else "reconstructed-configuration study run"),
        "profile": args.profile,
        "alarms": "not computed during the run; apply code/followup_analysis.py afterwards (record-only)",
        "code": code_identity(),
        "plan_file": str(plan_path.relative_to(ROOT)) if plan_path.is_relative_to(ROOT) else str(plan_path),
        "plan_sha256": sha256_file(plan_path),
        "readiness_executable_passed": rep["rerun_ready"],
        "overrides": {"horizon_s": args.horizon_s, "leak": leak_override},
        "episodes": episodes,
    }
    write_json(out / "run_manifest.json", manifest)
    print(json.dumps({k: v for k, v in manifest.items() if k != "episodes"}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
