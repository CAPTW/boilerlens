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
BASE_CONFIG = rerun_study.BASE_CONFIG  # same file readiness merges sensor_table into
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


def engine_files_identity() -> list[dict[str, str]]:
    """Per-file sha256 of the engine source that this run imports (version pin in the manifest)."""
    src = ROOT / "simulator_source" / "src"
    return [{"path": str(p.relative_to(ROOT)).replace("\\", "/"), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
            for p in sorted(src.rglob("*.py"))]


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
    root_dir: Path | None = None,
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
    put("sim.seed", seed, "confirmed", "data/episode_metadata.csv plant_seed (plant randomization stream)")
    block = overlay["block"]
    root = Path(root_dir) if root_dir is not None else ROOT
    # exogenous random streams: used when the plan gives machine-readable seeds
    streams_item = plan["settings"].get("exogenous_stream_ids", {})
    streams = streams_item.get("value")
    ids = streams.get(block) if isinstance(streams, dict) else None
    stream_errs = rerun_study._validate_streams({block: ids}, [block]) if ids is not None else ["not given"]
    if ids is not None and stream_errs:
        raise ValueError(f"{block}: exogenous_stream_ids not usable: {stream_errs}")
    # load realization: a recorded tape when the plan provides one, otherwise
    # a seeded load-follow profile around the base command (assumed)
    load_item = plan["settings"].get("load_realization", {})
    tape_entry = load_item.get("value").get(block) if isinstance(load_item.get("value"), dict) else None
    if tape_entry is not None:
        hz_run = float(horizon_s) if horizon_s is not None else float(_value(plan, "horizon_s"))
        errs = rerun_study.validate_load_entry(tape_entry, root, hz_run)
        if errs:
            raise ValueError(f"{block}: load tape not usable: {errs}")
        times, vals = rerun_study.load_tape(tape_entry, root)
        put("scenario.type", "tape", load_item["status"], "plan:load_realization")
        put("scenario.tape", {"time_s": times, "value": vals, "interpolation": tape_entry["interpolation"]},
            load_item["status"], f"plan:load_realization {tape_entry['path']} sha256={tape_entry['sha256']}")
        if ids is not None:
            prov.append({"config_path": "scenario.seed", "value": ids["load"], "status": "not_used",
                         "source": "load tape given; the load stream ID is recorded only"})
    else:
        put("scenario.type", "load_follow", "assumed", "load_realization missing; public load_follow profile")
        put("scenario.load_follow.base", float(eps["base_valve_command"]["value"]), "confirmed", "data/episode_metadata.csv base_regime")
        if ids is not None:
            put("scenario.seed", rerun_study._int_seed(ids["load"]), streams_item["status"], "plan:exogenous_stream_ids load")
        else:
            put("scenario.seed", seed, "assumed", "load stream ID missing; plant seed reused for both branches of the block")
    if ids is not None:
        put("sim.sensor_seed", rerun_study._int_seed(ids["sensor"]), streams_item["status"], "plan:exogenous_stream_ids sensor")
        prov.append({"config_path": "(fault stream)", "value": ids["fault"], "status": "not_used",
                     "source": "the tube-leak law has no random draws; fault stream ID recorded only"})
    else:
        prov.append({"config_path": "sim.sensor_seed", "value": None, "status": "assumed",
                     "source": "sensor stream ID missing; sensors share the plant seed stream"})
    # sensors: every control channel gets an explicit configuration
    table_item = plan["settings"].get("sensor_table", {})
    table = table_item.get("value")
    if isinstance(table, dict):
        # same merge and check as readiness (rerun_study.executable_check)
        sp_item = plan["settings"].get("sensor_sample_period_s", {})
        nodes, sprov, errs = rerun_study.effective_sensor_config(
            table, table_status=table_item["status"], sample_period_s=sp_item.get("value"),
            sample_period_status=sp_item.get("status", ""), base_nodes=dict(cfg.get("sensors") or {}))
        if errs:
            raise ValueError(f"sensor_table not usable (effective sensor configuration): {errs}")
        cfg.setdefault("sensors", {})
        for ch in CONTROL_CHANNELS:
            cfg["sensors"][ch] = nodes[ch]
        prov.extend(sprov)
    else:
        sens_period = float(_value(plan, "sensor_sample_period_s"))
        for ch in ("drum_pressure", "drum_level", "steam_flow"):
            from_plan(f"sensors.{ch}.sample_period_s", "sensor_sample_period_s", sens_period)
            prov.append({"config_path": f"sensors.{ch}.*", "value": "public base config noise/lag/dropout/range",
                         "status": "base_config", "source": "sensor_table not machine-readable; simulator_source/configs/ab4_marine_aux.yaml"})
        fw = dict(ASSUMED_FEEDWATER_SENSOR, sample_period_s=sens_period)
        put("sensors.feedwater_flow", fw, "assumed", "no feedwater_flow sensor in the base config; mirrors steam_flow")
        errs = rerun_study.check_sensor_nodes(cfg["sensors"])
        if errs:
            raise ValueError(f"effective sensor configuration not usable: {errs}")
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
    # The fault progression alarm/trip thresholds (progress 0.7 / 1.0 by
    # default) are an oracle of the leak schedule; they are recorded but never
    # act on actuator commands.  ProcessSafetyMonitor (level/pressure limits,
    # low feedwater flow, controller saturation timeout, sensor bad-quality
    # alarm) is unchanged and stays in force.
    put("safety.fault_progress_actuation", False, "documented",
        "plan:protection (no oracle severity actuation; progress thresholds recorded only; "
        "existing process, controller-state and sensor-state protection unchanged)")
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


class _DigestRNG:
    """Wraps the sensor random generator and hashes every draw (exogenous-input audit)."""

    def __init__(self, rng: Any) -> None:
        self._rng = rng
        self._h = hashlib.sha256()
        self.n_draws = 0

    def _rec(self, name: str, out: Any) -> Any:
        import numpy as np

        self._h.update(name.encode())
        self._h.update(np.asarray(out, dtype=float).tobytes())
        self.n_draws += 1
        return out

    def random(self, *a: Any, **k: Any) -> Any:
        return self._rec("random", self._rng.random(*a, **k))

    def normal(self, *a: Any, **k: Any) -> Any:
        return self._rec("normal", self._rng.normal(*a, **k))

    def uniform(self, *a: Any, **k: Any) -> Any:
        return self._rec("uniform", self._rng.uniform(*a, **k))

    def integers(self, *a: Any, **k: Any) -> Any:
        return self._rec("integers", self._rng.integers(*a, **k))

    def hexdigest(self) -> str:
        return self._h.hexdigest()


def run_engine(cfg: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Run the simulator and audit the sensor random stream (draw count and hash of every draw)."""
    import boiler_pdm_sim.simulator as simmod

    base = simmod.SensorModel
    holder: dict[str, _DigestRNG] = {}

    class AuditedSensorModel(base):  # type: ignore[misc, valid-type]
        def __init__(self, sensor_cfg: Any, rng: Any) -> None:
            holder["rng"] = _DigestRNG(rng)
            super().__init__(sensor_cfg, holder["rng"])

    simmod.SensorModel = AuditedSensorModel
    try:
        rows = simmod.Simulator(seed=int(cfg["sim"]["seed"])).run(cfg)
    finally:
        simmod.SensorModel = base
    d = holder["rng"]
    return rows, {"sensor_draws": d.n_draws, "sensor_draws_sha256": d.hexdigest()}


EXOGENOUS_COLUMNS = ("meta/load_cmd", "truth/T_fw_C", "truth/blowdown_flow", "meta/q_bd")


LOG_PREFIXES = ("time", "truth/", "obs/", "meta/", "label/")


def rows_to_table(rows: list[dict[str, Any]]):
    import pandas as pd

    df = pd.DataFrame(rows)
    keep = [c for c in df.columns if c == "time" or c.startswith(LOG_PREFIXES[1:])]
    return df[keep]


def run_block(plan: dict[str, Any], overlays: dict[str, dict[str, Any]], block: str, out_dir: Path, *,
              horizon_s: float | None, leak_override: dict[str, float] | None,
              root_dir: Path | None = None) -> list[dict[str, Any]]:
    eps = [ep for ep, ov in overlays.items() if ov["block"] == block]
    if sorted(o["episode_settings"]["condition"]["value"] for o in (overlays[e] for e in eps)) != ["normal", "tube_leak"]:
        raise ValueError(f"block {block}: expected one normal and one tube_leak episode, got {eps}")
    records = []
    loads: dict[str, Any] = {}
    for ep in sorted(eps):
        ov = overlays[ep]
        cfg, prov = build_engine_config(plan, ov, horizon_s=horizon_s, root_dir=root_dir,
                                        leak_override=leak_override if ov["episode_settings"]["condition"]["value"] == "tube_leak" else None)
        rows, audit = run_engine(cfg)
        table = rows_to_table(rows)
        path = out_dir / f"{ep}.parquet"
        table.to_parquet(path, index=False)
        write_json(out_dir / f"{ep}.engine_config.json", cfg)
        write_json(out_dir / f"{ep}.provenance.json", prov)
        loads[ep] = {"time": table["time"].to_numpy(),
                     **{c: table[c].to_numpy() for c in EXOGENOUS_COLUMNS if c in table.columns},
                     "sensor_draws_sha256": audit["sensor_draws_sha256"], "sensor_draws": audit["sensor_draws"]}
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
            "sensor_random_draws": audit["sensor_draws"], "sensor_random_draws_sha256": audit["sensor_draws_sha256"],
        })
    check = compare_exogenous(*(loads[e] for e in sorted(eps)))
    for r in records:
        r["exogenous_inputs_in_pair"] = check
        r["exogenous_load_identical_in_pair"] = check["load_identical"]
    if not check["identical"]:
        raise RuntimeError(f"block {block}: exogenous inputs differ between the normal and leak branch: {check}")
    return records


def compare_exogenous(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    """Same physical-time exogenous inputs in a pair: row times, load command, feedwater temperature and
    blowdown where logged, and the complete sequence of sensor random draws (hash and count)."""
    import numpy as np

    out: dict[str, Any] = {"time_grid_identical": len(a["time"]) == len(b["time"]) and bool(np.array_equal(a["time"], b["time"]))}
    cols = [c for c in EXOGENOUS_COLUMNS if c in a and c in b]
    for c in cols:
        out[f"{c}_identical"] = out["time_grid_identical"] and bool(np.array_equal(a[c], b[c]))
    out["load_identical"] = out.get("meta/load_cmd_identical", False)
    out["sensor_random_draws_identical"] = (a["sensor_draws"] == b["sensor_draws"]
                                            and a["sensor_draws_sha256"] == b["sensor_draws_sha256"])
    out["columns_compared"] = cols
    out["identical"] = bool(out["time_grid_identical"] and out["load_identical"] and out["sensor_random_draws_identical"]
                            and all(out[f"{c}_identical"] for c in cols))
    return out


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
        perrs, prel = rerun_study.check_engine_patches(plan["settings"]["study_engine_patches"]["value"], ROOT)
        if perrs or not prel or any(r["relation"] != "identical" for r in prel):
            raise SystemExit(f"study profile refused: study engine files not pinned to the candidate engine: {perrs}")
    engine_pin = engine_files_identity()
    leak_override = {k: v for k, v in (("onset_s", args.onset_s), ("progression_duration_s", args.progression_s),
                                       ("leak_severity_k", args.leak_k)) if v is not None} or None
    out.mkdir(parents=True, exist_ok=True)
    overlays = rerun_study.overlays(plan, ROOT)
    blocks = [b.strip() for b in args.blocks.split(",") if b.strip()]
    episodes: list[dict[str, Any]] = []
    for block in blocks:
        episodes += run_block(plan, overlays, block, out, horizon_s=args.horizon_s, leak_override=leak_override,
                              root_dir=ROOT)
    manifest = {
        "label": ("reconstructed-configuration development run; not a reproduction of the original runs"
                  if args.profile == "dev" else "reconstructed-configuration study run"),
        "profile": args.profile,
        "alarms": "not computed during the run; apply code/followup_analysis.py afterwards (record-only)",
        "code": code_identity(),
        "plan_file": str(plan_path.relative_to(ROOT)) if plan_path.is_relative_to(ROOT) else str(plan_path),
        "plan_sha256": sha256_file(plan_path),
        "readiness_executable_passed": rep["rerun_ready"],
        "engine_files": engine_pin,
        "overrides": {"horizon_s": args.horizon_s, "leak": leak_override},
        "episodes": episodes,
    }
    write_json(out / "run_manifest.json", manifest)
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("episodes", "engine_files")}, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
