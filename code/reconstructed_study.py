"""Reconstructed-configuration study: plan check, freeze, 24-run orchestration and run records.

Stage: 재구성 설정 실험 (reconstructed-configuration experiment).  A NEW
24-run experiment with the fixed BoilerLens engine and an explicitly
reconstructed configuration (rerun/reconstructed/plan.json).  It is not a
restoration of the R2 original runs and not a reproduction of their results:
the original applied configurations, stream IDs, load tapes and study engine
patches are not available (rerun/rerun_plan.json keeps them as "missing", and
its study readiness check is left unchanged and still fails).

Every setting in the plan carries one source class:
  preserved_record       preserved machine-readable record in this repository
  manuscript_supplement  R2 manuscript or supplement text
  public_base_adopted    public simulator base config, adopted as this experiment's setting
  new_choice             chosen for this experiment, with a written rationale

The engine configuration of every episode is built by the existing
code/rerun_runner.build_engine_config (same merge and checks as the post-fix
rerun path) and then completed here; every value written into it, and every
value inherited unchanged from the public base config, is listed in the
episode's provenance with its source class.

Commands
  readiness    check the plan, the 12 blocks / 24 runs, seeds, tapes, pins,
               that every episode configuration builds (no assumed or missing value)
               and, for a frozen plan, that the 24 configuration hashes built now equal
               the 24 stored at freeze time (changed, missing or extra entries fail)
  freeze       write the pins (engine, analysis code, base config, inputs,
               environment) into the plan; refused if any check fails
  feasibility  development blocks D1-D4 at the full horizon, separate
               directory, labelled feasibility (not part of the study)
  run          the 24-run study; requires a frozen plan whose pins and 24
               configuration hashes match; registers all 24 runs first; resumes an
               existing run ID only when its registry matches the frozen hashes

Plans
  rerun/reconstructed/plan.json     frozen plan bound to run recon24_20261213 (kept
                                    unchanged; used to re-analyse that run)
  rerun/reconstructed/plan_v2.json  same scientific settings, frozen again for the
                                    current check code; default for new runs
  _worker      internal: one episode in a subprocess

No horizon or leak-timing override exists in this script.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import csv
import hashlib
import inspect
import json
import math
import platform
import subprocess
import sys
import time
import traceback
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import load_csv, resolve_repo_root, sha256_file, write_json  # noqa: E402
import reconstructed_inputs  # noqa: E402
import rerun_runner  # noqa: E402
import rerun_study  # noqa: E402

ROOT = resolve_repo_root()
PLAN_REL = Path("rerun") / "reconstructed" / "plan.json"          # bound to run recon24_20261213
CURRENT_PLAN_REL = Path("rerun") / "reconstructed" / "plan_v2.json"  # same settings, pins for the current check code
SOURCE_CLASSES = ("preserved_record", "manuscript_supplement", "public_base_adopted", "new_choice")
NEEDS_RATIONALE = ("public_base_adopted", "new_choice")
NEEDS_SOURCE_DOC = ("preserved_record", "manuscript_supplement", "public_base_adopted")
# provenance statuses written by code/rerun_runner.py and code/rerun_study.py -> source class
STATUS_MAP = {
    "confirmed": "preserved_record",
    "documented": "manuscript_supplement",
    "base_config": "public_base_adopted",
}
ALLOWED_PROV = SOURCE_CLASSES + ("not_used",)
EXPECTED_BLOCKS = [(f"D{i}", "development") for i in range(1, 5)] + [(f"E{i}", "evaluation") for i in range(1, 9)]
EXPECTED_EPISODES = 24
D4_PLANT_SEED = 3104
STUDY_OUT = Path("results_reconstructed")
FEAS_OUT = Path("rerun_outputs") / "reconstructed_feasibility"
END_CLASSES = ("normal_end", "protection_trip", "domain_exit", "execution_failure", "numeric_failure", "not_run")
ANALYSED_CLASSES = ("normal_end", "protection_trip", "domain_exit")
PINNED_CODE = ("code/_common.py", "code/followup_analysis.py", "code/reconstructed_inputs.py", "code/reconstructed_study.py",
               "code/rerun_runner.py", "code/rerun_study.py")
ENV_PACKAGES = ("numpy", "scipy", "pandas", "pyarrow", "iapws", "PyYAML")
# columns the analysis (code/followup_analysis.py, code/_common.py) and this script read
REQUIRED_COLUMNS = (
    "time", "label/safety_state", "truth/state_feasible", "truth/drum_level", "truth/drum_pressure",
    "truth/steam_flow", "truth/m_leak", "meta/fw_cmd", "meta/load_cmd",
    *(f"meta/obs_held_{c}" for c in rerun_runner.CONTROL_CHANNELS),
    *(f"meta/obs_available_{c}" for c in rerun_runner.CONTROL_CHANNELS),
)
FINITE_TRUTH = ("truth/drum_level", "truth/drum_pressure", "truth/steam_flow", "truth/m_leak")
UNIT_RANGES = {  # loose physical plausibility of logged truth inside the exposure interval
    "truth/drum_pressure": (0.0, 60.0),   # bar
    "truth/drum_level": (-1.0, 3.0),      # m
    "truth/steam_flow": (-0.5, 10.0),     # kg/s
    "truth/m_leak": (-1e-9, 5.0),         # kg/s
}


# ---------------------------------------------------------------- plan

def load_plan(path: Path) -> dict[str, Any]:
    plan = json.loads(Path(path).read_text(encoding="utf-8"))
    errs = plan_errors(plan, ROOT)
    if errs:
        raise ValueError("plan not usable: " + "; ".join(errs))
    return plan


def plan_errors(plan: dict[str, Any], root: Path) -> list[str]:
    errs: list[str] = []
    for name, item in plan.get("settings", {}).items():
        cls = item.get("status")
        if cls not in SOURCE_CLASSES:
            errs.append(f"{name}: source class {cls!r} not one of {SOURCE_CLASSES}")
            continue
        if not str(item.get("source", "")).strip():
            errs.append(f"{name}: no source")
        if cls in NEEDS_RATIONALE and not str(item.get("rationale", "")).strip():
            errs.append(f"{name}: {cls} needs a rationale")
        if cls in NEEDS_SOURCE_DOC:
            found, _ = rerun_study.resolve_sources(item.get("source", ""), root)
            if not found:
                errs.append(f"{name}: source {item.get('source')!r} names no document in this repository")
        if item.get("value") is None:
            errs.append(f"{name}: no value")
    for col in plan.get("not_used_as_inputs", []):
        if col in plan.get("settings", {}):
            errs.append(f"{col}: listed as not used as an input but present as a setting")
    return errs


def compat_plan(plan: dict[str, Any]) -> dict[str, Any]:
    """The plan in the shape code/rerun_runner.build_engine_config reads (statuses are carried through)."""
    p = deepcopy(plan)
    s = p["settings"]
    s["protection"] = {"value": "see protection_actions", "status": s["protection_actions"]["status"],
                       "source": s["protection_actions"]["source"]}
    return p


def metadata_rows(root: Path) -> list[dict[str, str]]:
    return load_csv(root / "data" / "episode_metadata.csv")


# ---------------------------------------------------------------- selection

def select_blocks(plan: dict[str, Any], requested: str | None, *, mode: str) -> list[str]:
    """Blocks of a run.  study: exactly the 12 plan blocks; feasibility: exactly D1-D4.
    Any partial, duplicate, unknown or extra selection is refused (no implicit default subset)."""
    plan_blocks = [b["block"] for b in plan["blocks"]]
    full = plan_blocks if mode == "study" else [b for b in plan_blocks if b.startswith("D")]
    if requested is None or requested.strip().lower() == "all":
        return list(full)
    req = [b.strip() for b in requested.split(",") if b.strip()]
    if len(req) != len(set(req)):
        raise ValueError(f"duplicate blocks in selection {req}")
    unknown = sorted(set(req) - set(full))
    if unknown:
        raise ValueError(f"blocks not part of the {mode} selection: {unknown}")
    missing = sorted(set(full) - set(req))
    if missing:
        raise ValueError(f"partial {mode} selection refused; missing blocks {missing}")
    return [b for b in full]


def episode_overlays(plan: dict[str, Any], root: Path) -> dict[str, dict[str, Any]]:
    return rerun_study.overlays(compat_plan(plan), root)


# ---------------------------------------------------------------- configuration

def _leaves(obj: Any, prefix: str = "") -> Iterable[tuple[str, Any]]:
    if isinstance(obj, dict) and obj:
        for k, v in obj.items():
            yield from _leaves(v, f"{prefix}.{k}" if prefix else str(k))
    else:
        yield prefix, obj


def _covered(path: str, prov_paths: set[str]) -> bool:
    parts = path.split(".")
    return any(".".join(parts[:i]) in prov_paths for i in range(1, len(parts) + 1))


def build_full_config(plan: dict[str, Any], overlay: dict[str, Any], root: Path = ROOT) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Engine config of one episode and its provenance (every value with its source class)."""
    cp = compat_plan(plan)
    cfg, prov = rerun_runner.build_engine_config(cp, overlay, horizon_s=None, leak_override=None, root_dir=root)
    s = plan["settings"]
    eps = overlay["episode_settings"]

    def put(path: str, value: Any, status: str, source: str) -> None:
        node = cfg
        keys = path.split(".")
        for k in keys[:-1]:
            node = node.setdefault(k, {})
        node[keys[-1]] = value
        prov[:] = [p for p in prov if p["config_path"] != path]
        prov.append({"config_path": path, "value": value, "status": status, "source": source})

    base_cmd = float(eps["base_valve_command"]["value"])
    put("control.manual_outputs.steam_demand", base_cmd, s["manual_steam_command"]["status"], "plan:manual_steam_command")
    for ch, keys in s["sensor_unstated_parameters"]["value"].items():
        for k, v in keys.items():
            put(f"sensors.{ch}.{k}", v, s["sensor_unstated_parameters"]["status"], "plan:sensor_unstated_parameters")
    sp = s["setpoints"]["value"]
    put("control.drum_level_pid.setpoint_level_m", float(sp["level_m"]), s["setpoints"]["status"], "plan:setpoints")
    put("control.pressure_pid.setpoint_pressure_bar", float(sp["pressure_bar"]), s["setpoints"]["status"], "plan:setpoints")
    geo = s["geometry_nominal"]["value"]
    put("boiler.geometry.drum_radius_m", float(geo["drum_radius_m"]), s["geometry_nominal"]["status"], "plan:geometry_nominal")
    put("boiler.geometry.drum_length_m", float(geo["drum_length_m"]), s["geometry_nominal"]["status"], "plan:geometry_nominal")
    put("boiler.nominal.pressure_bar", float(geo["pressure_bar"]), s["geometry_nominal"]["status"], "plan:geometry_nominal")
    put("boiler.nominal.steam_flow_kg_s", float(geo["steam_flow_kg_s"]), s["geometry_nominal"]["status"], "plan:geometry_nominal")
    act = s["protection_actions"]["value"]
    for k, v in act["alarm_caps"].items():
        put(f"safety.alarm.{k}", float(v), s["protection_actions"]["status"], "plan:protection_actions")
    for k, v in act["trip_commands"].items():
        put(f"safety.trip.{k}", float(v), s["protection_actions"]["status"], "plan:protection_actions")
    put("safety.lockout_on_trip", bool(act["lockout_on_trip"]), s["protection_actions"]["status"], "plan:protection_actions")
    put("safety.enabled", bool(s["protection_enabled"]["value"]), s["protection_enabled"]["status"], "plan:protection_enabled")
    put("safety.fault_progress_actuation", bool(s["fault_progress_actuation"]["value"]),
        s["fault_progress_actuation"]["status"], "plan:fault_progress_actuation")
    # status mapping to the four source classes
    out: list[dict[str, Any]] = []
    for p in prov:
        st = p["status"]
        if st in STATUS_MAP:
            p = dict(p, status=STATUS_MAP[st], runner_status=st)
        elif st == "fix_candidate" and p["config_path"] == "validation.schema_strict":
            p = dict(p, status="new_choice", runner_status=st,
                     rationale="strict event-schema validation of the fixed engine is kept on in every run of this experiment")
        elif st not in ALLOWED_PROV:
            raise ValueError(f"{overlay['episode']}: {p['config_path']} has status {st!r}; "
                             f"only {ALLOWED_PROV} are allowed in the reconstructed study")
        out.append(p)
    # values inherited unchanged from the public base config
    paths = {p["config_path"] for p in out}
    base_src = s["public_base_config"]["value"]["path"]
    tape = cfg.get("scenario", {}).get("type") == "tape"
    for path, v in _leaves(cfg):
        if _covered(path, paths):
            continue
        if tape and (path == "scenario.seed" or path.startswith("scenario.load_follow")):
            out.append({"config_path": path, "value": v, "status": "not_used",
                        "source": f"{base_src} {path} (scenario.type is tape; the load-follow generator is not called)"})
        else:
            out.append({"config_path": path, "value": v, "status": "public_base_adopted",
                        "source": f"{base_src} {path} (inherited unchanged)"})
    bad = [p for p in out if p["status"] not in ALLOWED_PROV]
    if bad:
        raise ValueError(f"{overlay['episode']}: provenance statuses not allowed: {bad[:3]}")
    return cfg, out


def config_for_storage(cfg: dict[str, Any], plan: dict[str, Any], block: str) -> dict[str, Any]:
    """Engine config with the tape arrays replaced by a reference to the pinned tape file."""
    c = deepcopy(cfg)
    if c.get("scenario", {}).get("type") == "tape":
        e = plan["settings"]["load_realization"]["value"][block]
        c["scenario"]["tape"] = {"path": e["path"], "sha256": e["sha256"], "time_column": e["time_column"],
                                 "value_column": e["value_column"], "interpolation": e["interpolation"],
                                 "n_points": len(cfg["scenario"]["tape"]["time_s"])}
    return c


# ---------------------------------------------------------------- pins

def environment_identity() -> dict[str, Any]:
    from importlib import metadata

    vers = {}
    for name in ENV_PACKAGES:
        try:
            vers[name] = metadata.version(name)
        except Exception:  # noqa: BLE001
            vers[name] = None
    return {"python": platform.python_version(), "packages": vers}


def locked_versions(root: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    lock = root / "requirements-lock.txt"
    if lock.is_file():
        for line in lock.read_text(encoding="utf-8").splitlines():
            line = line.split("#")[0].strip()
            if "==" in line:
                k, v = line.split("==", 1)
                out[k.strip().lower()] = v.strip()
    return out


def current_pins(plan: dict[str, Any], root: Path) -> dict[str, Any]:
    engine_files = sorted((root / "simulator_source" / "src").rglob("*.py"))
    h = hashlib.sha256()
    for p in engine_files:
        h.update(str(p.relative_to(root)).replace("\\", "/").encode())
        h.update(b"\0")
        h.update(hashlib.sha256(p.read_bytes()).hexdigest().encode())
    gen = plan["settings"]["load_generator"]["value"]
    return {
        "engine_tree_sha256": h.hexdigest(),
        "engine_n_files": len(engine_files),
        "code_sha256": {rel: sha256_file(root / rel) for rel in PINNED_CODE},
        "base_config_sha256": sha256_file(root / plan["settings"]["public_base_config"]["value"]["path"]),
        "inputs_sha256": {
            **{b: e["sha256"] for b, e in sorted(plan["settings"]["load_realization"]["value"].items())},
            "seeds_and_tapes.csv": sha256_file(root / gen["tape_dir"] / "seeds_and_tapes.csv"),
            "data/episode_metadata.csv": sha256_file(root / "data" / "episode_metadata.csv"),
        },
        "environment": environment_identity(),
    }


def pin_differences(frozen: dict[str, Any], now: dict[str, Any]) -> list[str]:
    diffs: list[str] = []
    for k in ("engine_tree_sha256", "base_config_sha256"):
        if frozen.get(k) != now.get(k):
            diffs.append(f"{k} differs from the frozen pin")
    for group in ("code_sha256", "inputs_sha256"):
        for k in sorted(set(frozen.get(group, {})) | set(now.get(group, {}))):
            if frozen.get(group, {}).get(k) != now.get(group, {}).get(k):
                diffs.append(f"{group}.{k} differs from the frozen pin")
    if frozen.get("environment") != now.get("environment"):
        diffs.append(f"environment differs from the frozen pin: {frozen.get('environment')} vs {now.get('environment')}")
    return diffs


def episode_config_differences(frozen: Any, now: dict[str, str]) -> list[str]:
    """Compare the 24 engine-configuration hashes built now with the ones stored when the plan was frozen.

    Reports a changed value, an episode that was frozen but is not built now, and an episode that is built
    now but was not frozen.  An empty list means the two tables are identical.
    """
    if not isinstance(frozen, dict) or not frozen:
        return ["the frozen plan holds no episode_config_sha256 table"]
    diffs: list[str] = []
    for ep in sorted(set(frozen) - set(now)):
        diffs.append(f"episode_config_sha256.{ep}: in the frozen table but not built now")
    for ep in sorted(set(now) - set(frozen)):
        diffs.append(f"episode_config_sha256.{ep}: built now but not in the frozen table")
    for ep in sorted(set(frozen) & set(now)):
        if frozen[ep] != now[ep]:
            diffs.append(f"episode_config_sha256.{ep} differs from the frozen pin")
    if len(frozen) != EXPECTED_EPISODES:
        diffs.append(f"the frozen table holds {len(frozen)} episodes, expected {EXPECTED_EPISODES}")
    return diffs


# ---------------------------------------------------------------- readiness

def readiness(plan: dict[str, Any], root: Path = ROOT, *, require_frozen: bool = False) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []

    def check(name: str, errs: list[str], **extra: Any) -> None:
        checks.append({"check": name, "passed": not errs, "errors": errs, **extra})

    check("plan_source_classes", plan_errors(plan, root))
    meta = metadata_rows(root)
    # blocks
    errs = []
    got = [(b["block"], b["split"]) for b in plan.get("blocks", [])]
    if got != EXPECTED_BLOCKS:
        errs.append(f"plan blocks {got} differ from the 12 expected blocks {EXPECTED_BLOCKS}")
    if len({b for b, _ in got}) != len(got):
        errs.append("duplicate blocks in the plan")
    by_block: dict[str, list[dict[str, str]]] = {}
    for m in meta:
        by_block.setdefault(m["block"], []).append(m)
    for b, split in EXPECTED_BLOCKS:
        rows = by_block.get(b, [])
        if sorted(r["condition"] for r in rows) != ["normal", "tube_leak"]:
            errs.append(f"{b}: metadata must hold one normal and one tube_leak episode, got {[r['condition'] for r in rows]}")
        if any(r["split"] != split for r in rows):
            errs.append(f"{b}: metadata split differs from {split}")
    if len(meta) != EXPECTED_EPISODES:
        errs.append(f"metadata has {len(meta)} episodes, expected {EXPECTED_EPISODES}")
    d4 = {int(r["plant_seed"]) for r in by_block.get("D4", [])}
    if d4 != {D4_PLANT_SEED}:
        errs.append(f"D4 plant seed {d4} differs from the recorded replacement {D4_PLANT_SEED}")
    for r in meta:
        if float(r["duration_s"]) != float(plan["settings"]["horizon_s"]["value"]) or float(r["dt_s"]) != float(plan["settings"]["dt_s"]["value"]):
            errs.append(f"{r['episode']}: metadata duration/dt differ from the plan")
    bd_path = root / "data" / "block_design.json"
    if bd_path.is_file():
        bd = {x["block"]: x for x in json.loads(bd_path.read_text(encoding="utf-8"))["blocks"]}
        for b, _ in EXPECTED_BLOCKS:
            leak = next((r for r in by_block.get(b, []) if r["condition"] == "tube_leak"), None)
            x = bd.get(b)
            if x is None or leak is None:
                errs.append(f"{b}: missing in data/block_design.json or metadata")
                continue
            pairs = (("plant_seed", "plant_seed"), ("leak_onset_s", "onset_s"), ("progression_duration_s", "progression_duration_s"),
                     ("leak_severity_k", "leak_severity_k"), ("base_load", "base_regime"))
            for kx, km in pairs:
                if abs(float(x[kx]) - float(leak[km])) > 1e-9:
                    errs.append(f"{b}: block_design {kx} {x[kx]} differs from metadata {km} {leak[km]}")
    check("blocks_12_runs_24", errs)
    # seeds and tapes
    errs = []
    gen = plan["settings"]["load_generator"]["value"]
    streams = plan["settings"]["exogenous_stream_ids"]["value"] or {}
    blocks = [b for b, _ in EXPECTED_BLOCKS]
    rule = reconstructed_inputs.seed_table(blocks, gen["seed_tag"])
    if streams != rule:
        errs.append("exogenous_stream_ids differ from the seed rule")
    errs += rerun_study._validate_streams(streams, blocks)
    tapes = plan["settings"]["load_realization"]["value"] or {}
    hz = float(plan["settings"]["horizon_s"]["value"])
    for b in blocks:
        e = tapes.get(b)
        if e is None:
            errs.append(f"{b}: no load tape")
            continue
        errs += [f"{b}: {x}" for x in rerun_study.validate_load_entry(e, root, hz)]
        if e.get("interpolation") != "previous":
            errs.append(f"{b}: tape interpolation must be 'previous'")
    if not errs:
        regen = reconstructed_inputs.build_inputs(plan, root)
        for b in blocks:
            if b not in regen["tapes"]:
                errs.append(f"{b}: no tape regenerated (block not in the plan's block list)")
            elif (root / tapes[b]["path"]).read_bytes() != regen["tapes"][b]:
                errs.append(f"{b}: tape file is not byte-identical to the regenerated tape")
    check("seeds_and_tapes", errs)
    # analysis rules match the analysis code
    errs = []
    import _common
    import followup_analysis

    ap_defaults = {a.dest: a.default for a in _analysis_parser()._actions}
    want = {"start_s": plan["settings"]["monitoring_start_s"]["value"], "window_s": plan["settings"]["window_s"]["value"],
            "persist_s": plan["settings"]["persistence_s"]["value"], "renotify_s": plan["settings"]["renotify_s"]["value"]}
    for k, v in want.items():
        if float(ap_defaults.get(k, math.nan)) != float(v):
            errs.append(f"analysis default {k}={ap_defaults.get(k)} differs from the plan {v}")
    ewma = float(plan["settings"]["state_detector_ewma_s"]["value"])
    if f"/ {ewma}" not in inspect.getsource(_common._compute_causal_b0_ewma):
        errs.append(f"state EWMA time constant {ewma} s not found in code/_common.py _compute_causal_b0_ewma")
    if followup_analysis.EVENT_DWELL_S != 120.0 or followup_analysis.EVENT_LEVEL_CUTOFF_M != 0.75:
        errs.append("functional-event rule of the analysis differs from the plan's degradation_event")
    check("analysis_rules", errs)
    # every episode configuration builds, with only allowed source classes
    errs = []
    cfg_sha: dict[str, str] = {}
    counts: dict[str, dict[str, int]] = {}
    try:
        ovs = episode_overlays(plan, root)
    except Exception as exc:  # noqa: BLE001
        ovs = {}
        errs.append(f"overlays: {exc}")
    for ep in sorted(ovs):
        try:
            cfg, prov = build_full_config(plan, ovs[ep], root)
        except Exception as exc:  # noqa: BLE001
            errs.append(f"{ep}: {exc}")
            continue
        cfg_sha[ep] = rerun_runner.sha256_obj(cfg)
        c: dict[str, int] = {}
        for p in prov:
            c[p["status"]] = c.get(p["status"], 0) + 1
        counts[ep] = c
        if cfg["sim"]["horizon_s"] != hz or cfg["sim"]["dt"] != float(plan["settings"]["dt_s"]["value"]):
            errs.append(f"{ep}: horizon/dt of the built config differ from the plan")
        if cfg["safety"].get("fault_progress_actuation") is not False:
            errs.append(f"{ep}: fault_progress_actuation is not false")
        for ch in rerun_runner.CONTROL_CHANNELS:
            if float(cfg["sensors"][ch]["sample_period_s"]) != float(plan["settings"]["sensor_sample_period_s"]["value"]):
                errs.append(f"{ep}: {ch} sample period differs from the plan")
        if ovs[ep]["episode_settings"]["condition"]["value"] == "tube_leak":
            f = cfg["fault_instances"][0]
            m = next(r for r in meta if r["episode"] == ep)
            if (f["onset_s"], f["duration_s"], f["k_leak_kg_s_per_sqrtbar"]) != (float(m["onset_s"]), float(m["progression_duration_s"]), float(m["leak_severity_k"])):
                errs.append(f"{ep}: leak timing differs from the preserved record")
    if len(cfg_sha) != EXPECTED_EPISODES:
        errs.append(f"{len(cfg_sha)} episode configurations built, expected {EXPECTED_EPISODES}")
    check("episode_configs", errs, provenance_counts=counts)
    # pins
    pins = plan.get("pins")
    errs = []
    if pins:
        errs = pin_differences(pins, current_pins(plan, root))
    elif require_frozen:
        errs = ["plan is not frozen (no pins)"]
    lock = locked_versions(root)
    env = environment_identity()["packages"]
    env_notes = [f"{k} {v} (lock {lock.get(k.lower())})" for k, v in env.items() if lock.get(k.lower()) not in (None, v)]
    check("pins", errs, frozen=bool(pins), environment_vs_lock=env_notes or "matches requirements-lock.txt")
    # the 24 engine configurations built now against the ones stored at freeze time
    if pins:
        check("frozen_episode_configs", episode_config_differences(pins.get("episode_config_sha256"), cfg_sha))
    else:
        check("frozen_episode_configs", ["plan is not frozen (no pins)"] if require_frozen else [],
              note="plan not frozen; nothing to compare")
    return {"ready": all(c["passed"] for c in checks), "frozen": bool(pins), "checks": checks,
            "episode_config_sha256": cfg_sha}


def _analysis_parser() -> argparse.ArgumentParser:
    import followup_analysis

    src = inspect.getsource(followup_analysis.main)
    ap = argparse.ArgumentParser()
    for name in ("start-s", "window-s", "persist-s", "renotify-s"):
        marker = f'ap.add_argument("--{name}", type=float, default='
        i = src.index(marker) + len(marker)
        ap.add_argument(f"--{name}", type=float, default=float(src[i:src.index(")", i)]))
    return ap


# ---------------------------------------------------------------- one episode

def classify_log(path: Path, horizon_s: float, start_s: float) -> dict[str, Any]:
    """End status of one finished run, from its log."""
    import numpy as np
    import followup_analysis

    log = followup_analysis.load_run_log(path)
    missing = [c for c in REQUIRED_COLUMNS if c not in log]
    t = np.asarray(log["time"], dtype=float)
    rec: dict[str, Any] = {"n_rows": int(t.size), "last_time_s": float(t[-1]) if t.size else None,
                           "missing_columns": missing}
    if missing or t.size == 0:
        return dict(rec, end_class="execution_failure", end_cause=f"log lacks required columns {missing}")
    if not np.all(np.isfinite(t)) or (t.size > 1 and not np.all(np.diff(t) > 0)):
        return dict(rec, end_class="numeric_failure", end_cause="time axis not finite or not strictly increasing")
    b = followup_analysis.exposure_bounds(log, start_s)
    rec.update({k: b[k] for k in ("exposure_end_s", "exposure_end_reason", "n_rows_kept", "trip_s", "domain_exit_s",
                                   "trip_source", "domain_exit_source")})
    keep = b["n_rows_kept"]
    bad = [c for c in FINITE_TRUTH if not np.all(np.isfinite(np.asarray(log[c], dtype=float)[:keep]))]
    if bad:
        return dict(rec, end_class="numeric_failure", end_cause=f"non-finite plant truth inside the exposure interval: {bad}")
    out_of_range = []
    for c, (lo, hi) in UNIT_RANGES.items():
        x = np.asarray(log[c], dtype=float)[:keep]
        if x.size and (x.min() < lo or x.max() > hi):
            out_of_range.append(f"{c} [{x.min():.4g}, {x.max():.4g}] outside [{lo}, {hi}]")
    rec["unit_range_flags"] = out_of_range
    if b["exposure_end_reason"] == "protection_trip":
        return dict(rec, end_class="protection_trip", end_cause=f"process protection trip at {b['trip_s']} s ({b['trip_source']})")
    if b["exposure_end_reason"] == "domain_exit":
        return dict(rec, end_class="domain_exit", end_cause=f"state left the feasible domain at {b['domain_exit_s']} s ({b['domain_exit_source']})")
    if abs(float(t[-1]) - horizon_s) > 1e-6:
        return dict(rec, end_class="execution_failure", end_cause=f"run ended at {t[-1]} s before the horizon {horizon_s} s without trip or domain exit")
    return dict(rec, end_class="normal_end", end_cause=f"reached the horizon {horizon_s} s")


def run_engine_audited(cfg: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    """Run the engine and record the sensor random stream per observation call
    (time, cumulative draw count, running digest), so that the draws of a pair
    can be compared inside the common exposure interval, not only as a whole."""
    import numpy as np
    import boiler_pdm_sim.simulator as simmod

    base = simmod.SensorModel
    holder: dict[str, Any] = {"t": [], "n": [], "d": []}

    class AuditedSensorModel(base):  # type: ignore[misc, valid-type]
        def __init__(self, sensor_cfg: Any, rng: Any) -> None:
            holder["rng"] = rerun_runner._DigestRNG(rng)
            super().__init__(sensor_cfg, holder["rng"])

        def observe(self, t: float, *a: Any, **k: Any) -> Any:
            out = super().observe(t, *a, **k)
            r = holder["rng"]
            holder["t"].append(float(t))
            holder["n"].append(r.n_draws)
            holder["d"].append(r._h.copy().hexdigest()[:16])
            return out

    simmod.SensorModel = AuditedSensorModel
    try:
        rows = simmod.Simulator(seed=int(cfg["sim"]["seed"])).run(cfg)
    finally:
        simmod.SensorModel = base
    r = holder["rng"]
    trace = {"t": np.asarray(holder["t"]), "n": np.asarray(holder["n"], dtype=np.int64),
             "d": np.asarray(holder["d"], dtype="S16")}
    return rows, {"sensor_draws": r.n_draws, "sensor_draws_sha256": r.hexdigest()}, trace


def compare_draw_traces(a: dict[str, Any], b: dict[str, Any], limit_s: float) -> dict[str, Any]:
    """Sensor random draws of a pair, compared call by call for observation times before limit_s."""
    import numpy as np

    ma, mb = a["t"] < limit_s - 1e-9, b["t"] < limit_s - 1e-9
    ta, tb = a["t"][ma], b["t"][mb]
    same_t = len(ta) == len(tb) and bool(np.array_equal(ta, tb))
    out: dict[str, Any] = {"limit_s": limit_s, "calls_compared": int(min(len(ta), len(tb))), "call_times_identical": same_t}
    if not same_t:
        out["identical_before_limit"] = False
        return out
    eq = (a["n"][ma] == b["n"][mb]) & (a["d"][ma] == b["d"][mb])
    out["identical_before_limit"] = bool(eq.all())
    if not eq.all():
        out["first_divergence_t_s"] = float(ta[int(np.argmin(eq))])
    fa = len(a["t"]) == len(b["t"]) and bool(np.array_equal(a["n"], b["n"]) and np.array_equal(a["d"], b["d"]))
    out["identical_whole_run"] = fa
    if not fa and out["identical_before_limit"]:
        full_t = a["t"] if len(a["t"]) <= len(b["t"]) else b["t"]
        n = min(len(a["t"]), len(b["t"]))
        neq = ~((a["n"][:n] == b["n"][:n]) & (a["d"][:n] == b["d"][:n]))
        out["first_divergence_t_s"] = float(full_t[int(np.argmax(neq))]) if neq.any() else None
    return out


def worker(plan_path: Path, episode: str, out_dir: Path, expected_cfg_sha: str) -> int:
    """Run one episode; always leaves <episode>.record.json (also on failure)."""
    rec_path = out_dir / f"{episode}.record.json"
    started = datetime.now(timezone.utc).isoformat()
    rec: dict[str, Any] = {"episode": episode, "started_utc": started}
    try:
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        ov = episode_overlays(plan, ROOT)[episode]
        cfg, prov = build_full_config(plan, ov, ROOT)
        sha = rerun_runner.sha256_obj(cfg)
        rec["engine_config_sha256"] = sha
        if sha != expected_cfg_sha:
            raise RuntimeError(f"engine config sha {sha} differs from the registered {expected_cfg_sha}")
        write_json(out_dir / f"{episode}.engine_config.json", config_for_storage(cfg, plan, ov["block"]))
        write_json(out_dir / f"{episode}.provenance.json", prov)
        t0 = time.time()
        rows, audit, trace = run_engine_audited(cfg)
        rec["wall_s"] = round(time.time() - t0, 1)
        import numpy as np

        draws_path = out_dir / f"{episode}.sensor_draws.npz"
        with draws_path.open("wb") as fh:
            np.savez_compressed(fh, **trace)
        rec.update(sensor_draw_trace_file=draws_path.name, sensor_draw_trace_sha256=sha256_file(draws_path))
        table = rerun_runner.rows_to_table(rows)
        log_path = out_dir / f"{episode}.parquet"
        table.to_parquet(log_path, index=False)
        rec.update(log_file=log_path.name, log_sha256=sha256_file(log_path), sensor_random_draws=audit["sensor_draws"],
                   sensor_random_draws_sha256=audit["sensor_draws_sha256"])
        rec.update(classify_log(log_path, float(plan["settings"]["horizon_s"]["value"]),
                                float(plan["settings"]["monitoring_start_s"]["value"])))
    except Exception as exc:  # noqa: BLE001
        rec.update(end_class="execution_failure", end_cause=f"{type(exc).__name__}: {exc}",
                   traceback_tail=traceback.format_exc()[-2000:])
        if "n_rows" not in rec:
            rec.update(n_rows=0, last_time_s=None)
    rec["finished_utc"] = datetime.now(timezone.utc).isoformat()
    write_json(rec_path, rec)
    return 0


# ---------------------------------------------------------------- orchestration

def _hashes(out_dir: Path, ep: str) -> dict[str, str]:
    return {f.name: sha256_file(f) for f in sorted(out_dir.glob(f"{ep}.*")) if f.suffix in (".parquet", ".json") and not f.name.endswith(".record.json")}


def run_all(plan_path: Path, out_dir: Path, blocks: list[str], *, label: str, jobs: int, rep: dict[str, Any],
            require_frozen: bool = False) -> dict[str, Any]:
    import numpy as np
    import followup_analysis

    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    out_dir.mkdir(parents=True, exist_ok=True)
    ovs = episode_overlays(plan, ROOT)
    episodes = sorted(ep for ep, ov in ovs.items() if ov["block"] in blocks)
    reg_path = out_dir / "registry.json"
    plan_sha = sha256_file(plan_path)
    pins = plan.get("pins")
    if require_frozen and not pins:
        raise SystemExit("run refused: the plan is not frozen")
    if pins:
        # never register or start an engine run whose configuration differs from the frozen one
        frozen_cfg = pins.get("episode_config_sha256")
        built = {ep: sha for ep, sha in rep.get("episode_config_sha256", {}).items()}
        diffs = episode_config_differences(frozen_cfg, built)
        if diffs:
            raise SystemExit("run refused: engine configurations differ from the frozen plan: " + "; ".join(diffs[:6]))
    if reg_path.is_file():
        reg = json.loads(reg_path.read_text(encoding="utf-8"))
        if reg["plan_sha256"] != plan_sha:
            raise SystemExit("resume refused: the plan differs from the one this run ID was registered with")
        if sorted(reg["episodes"]) != episodes:
            raise SystemExit("resume refused: the episode set differs from the registry")
        if pins:
            bad = [ep for ep in episodes if reg["episodes"][ep].get("engine_config_sha256") != pins["episode_config_sha256"].get(ep)]
            if bad:
                raise SystemExit(f"resume refused: registered configurations differ from the frozen plan for {bad[:6]}")
    else:
        reg = {"label": label, "plan_file": str(plan_path.relative_to(ROOT)), "plan_sha256": plan_sha,
               "registered_utc": datetime.now(timezone.utc).isoformat(),
               "code": rerun_runner.code_identity(),
               "episodes": {ep: {"block": ovs[ep]["block"], "split": ovs[ep]["episode_settings"]["split"]["value"],
                                 "condition": ovs[ep]["episode_settings"]["condition"]["value"],
                                 "engine_config_sha256": rep["episode_config_sha256"][ep], "state": "registered"}
                            for ep in episodes}}
        write_json(reg_path, reg)
    todo = []
    for ep in episodes:
        r = out_dir / f"{ep}.record.json"
        if r.is_file():
            rec = json.loads(r.read_text(encoding="utf-8"))
            ok = rec.get("end_class") in END_CLASSES and (
                rec.get("log_file") is None or sha256_file(out_dir / rec["log_file"]) == rec.get("log_sha256"))
            if ok:
                continue
        todo.append(ep)
    print(f"{len(episodes)} registered, {len(episodes) - len(todo)} already recorded, {len(todo)} to run", flush=True)

    def one(ep: str) -> str:
        cmd = [sys.executable, "-B", str(Path(__file__).resolve()), "_worker", "--plan", str(plan_path),
               "--episode", ep, "--out", str(out_dir), "--config-sha", reg["episodes"][ep]["engine_config_sha256"]]
        p = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT))
        r = out_dir / f"{ep}.record.json"
        if not r.is_file():
            write_json(r, {"episode": ep, "end_class": "execution_failure", "n_rows": 0, "last_time_s": None,
                           "end_cause": f"worker process exited with code {p.returncode} and wrote no record",
                           "stderr_tail": p.stderr[-2000:]})
        return ep

    with cf.ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        for ep in pool.map(one, todo):
            rec = json.loads((out_dir / f"{ep}.record.json").read_text(encoding="utf-8"))
            print(f"{ep}: {rec['end_class']} ({rec.get('end_cause')}) rows={rec.get('n_rows')}", flush=True)
    # records, pair checks, manifest
    records = {}
    for ep in episodes:
        r = out_dir / f"{ep}.record.json"
        records[ep] = json.loads(r.read_text(encoding="utf-8")) if r.is_file() else {"episode": ep, "end_class": "not_run"}
        records[ep]["output_sha256"] = _hashes(out_dir, ep)
        reg["episodes"][ep]["state"] = records[ep]["end_class"]
    write_json(reg_path, reg)
    pairs = {}
    for b in blocks:
        eps_b = sorted(ep for ep in episodes if ovs[ep]["block"] == b)
        if all(records[e].get("log_file") for e in eps_b):
            data = []
            for e in eps_b:
                lg = followup_analysis.load_run_log(out_dir / records[e]["log_file"])
                data.append({"time": np.asarray(lg["time"]),
                             **{c: np.asarray(lg[c]) for c in rerun_runner.EXOGENOUS_COLUMNS if c in lg},
                             "sensor_draws": records[e]["sensor_random_draws"],
                             "sensor_draws_sha256": records[e]["sensor_random_draws_sha256"]})
            res = rerun_runner.compare_exogenous(*data)
            limit = min(float(records[e].get("exposure_end_s") or records[e]["last_time_s"]) for e in eps_b)
            if records[eps_b[0]].get("end_class") == "normal_end" and records[eps_b[1]].get("end_class") == "normal_end":
                limit = float(plan["settings"]["horizon_s"]["value"]) + 1.0
            if all(records[e].get("sensor_draw_trace_file") for e in eps_b):
                tr = [dict(np.load(out_dir / records[e]["sensor_draw_trace_file"])) for e in eps_b]
                res["sensor_draws_common_interval"] = compare_draw_traces(tr[0], tr[1], limit)
                ok = res["sensor_draws_common_interval"]["identical_before_limit"]
            else:
                ok = False
            res["identical_whole_run"] = res["identical"]
            res["identical"] = bool(res["time_grid_identical"] and res["load_identical"] and ok
                                    and all(res[f"{c}_identical"] for c in res["columns_compared"]))
            res["rule"] = ("load tape and time grid compared over the whole run; sensor random draws compared call by call "
                           "inside the common exposure interval (before the earlier trip/domain exit of the pair)")
            pairs[b] = res
        else:
            pairs[b] = {"identical": None, "note": "not compared: a branch has no log"}
    meta = {m["episode"]: m for m in metadata_rows(ROOT)}
    manifest = {
        "label": label,
        "run_id": out_dir.name,
        "plan_file": reg["plan_file"], "plan_sha256": plan_sha,
        "readiness": {"ready": rep["ready"], "frozen": rep["frozen"]},
        "alarms": "not computed during the run; apply code/followup_analysis.py afterwards (record-only)",
        "code": rerun_runner.code_identity(),
        "environment": environment_identity(),
        "end_class_counts": {c: sum(1 for r in records.values() if r.get("end_class") == c) for c in END_CLASSES},
        "pair_exogenous_check": pairs,
        "records": records,
        "episodes": [
            {"episode": ep, "log_file": records[ep]["log_file"], "block": ovs[ep]["block"],
             "split": ovs[ep]["episode_settings"]["split"]["value"],
             "condition": ovs[ep]["episode_settings"]["condition"]["value"],
             "onset_s": float(meta[ep]["onset_s"]) if meta[ep]["onset_s"] else None,
             "end_class": records[ep]["end_class"], "log_sha256": records[ep].get("log_sha256")}
            for ep in episodes if records[ep].get("end_class") in ANALYSED_CLASSES],
        "not_analysed": [{"episode": ep, "end_class": records[ep]["end_class"], "end_cause": records[ep].get("end_cause")}
                         for ep in episodes if records[ep].get("end_class") not in ANALYSED_CLASSES],
    }
    write_json(out_dir / "run_manifest.json", manifest)
    _write_records_csv(out_dir / "run_records.csv", records, ovs)
    return manifest


def _write_records_csv(path: Path, records: dict[str, dict[str, Any]], ovs: dict[str, dict[str, Any]]) -> None:
    cols = ["episode", "block", "split", "condition", "end_class", "end_cause", "last_time_s", "n_rows", "n_rows_kept",
            "exposure_end_s", "exposure_end_reason", "trip_s", "domain_exit_s", "wall_s", "log_sha256", "engine_config_sha256"]
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        for ep, r in sorted(records.items()):
            row = {c: r.get(c) for c in cols}
            row.update(episode=ep, block=ovs[ep]["block"], split=ovs[ep]["episode_settings"]["split"]["value"],
                       condition=ovs[ep]["episode_settings"]["condition"]["value"])
            w.writerow({k: ("NA" if v is None else v) for k, v in row.items()})


def in_preserved_dir(path: Path, root: Path = ROOT) -> bool:
    """True when path is a preserved directory or lies inside one (whole path components, not a name prefix)."""
    p = path.resolve()
    for pres in rerun_runner.PRESERVED:
        d = (root / pres).resolve()
        if p == d or d in p.parents:
            return True
    return False


def freeze(plan_path: Path) -> dict[str, Any]:
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    if plan.get("pins"):
        raise SystemExit("plan already frozen")
    rep = readiness(plan, ROOT)
    if not rep["ready"]:
        raise SystemExit("freeze refused: " + json.dumps([c for c in rep["checks"] if not c["passed"]], ensure_ascii=False)[:3000])
    plan["pins"] = dict(current_pins(plan, ROOT), frozen_utc=datetime.now(timezone.utc).isoformat(),
                        episode_config_sha256=rep["episode_config_sha256"])
    plan_path.write_text(json.dumps(plan, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return plan["pins"]


def feasibility_report(out_dir: Path, plan: dict[str, Any]) -> dict[str, Any]:
    """Long-horizon feasibility checks on a finished feasibility run (development blocks only)."""
    import numpy as np
    import followup_analysis

    man = json.loads((out_dir / "run_manifest.json").read_text(encoding="utf-8"))
    start = float(plan["settings"]["monitoring_start_s"]["value"])
    hz = float(plan["settings"]["horizon_s"]["value"])
    dt = float(plan["settings"]["dt_s"]["value"])
    checks: list[dict[str, Any]] = []

    def check(name: str, errs: list[str], **extra: Any) -> None:
        checks.append({"check": name, "passed": not errs, "errors": errs, **extra})

    recs = man["records"]
    errs = [f"{ep}: {r['end_class']} ({r.get('end_cause')})" for ep, r in recs.items() if r["end_class"] not in ANALYSED_CLASSES]
    check("all_runs_finished_with_a_log", errs, end_class_counts=man["end_class_counts"])
    errs, per_ep = [], {}
    logs = {}
    for e in man["episodes"]:
        ep = e["episode"]
        path = out_dir / e["log_file"]
        if sha256_file(path) != e["log_sha256"]:
            errs.append(f"{ep}: log hash differs from the manifest")
        logs[ep] = followup_analysis.load_run_log(path)
    check("logs_linked_to_manifest", errs)
    errs = []
    for ep, lg in logs.items():
        r = recs[ep]
        t = np.asarray(lg["time"], dtype=float)
        if len(t) != int(round(hz / dt)) + 1 or not np.allclose(np.diff(t), dt) or t[0] != 0.0 or t[-1] != hz:
            errs.append(f"{ep}: time axis is not 0..{hz} s every {dt} s")
        if r.get("missing_columns"):
            errs.append(f"{ep}: missing columns {r['missing_columns']}")
        if r.get("unit_range_flags"):
            errs.append(f"{ep}: values outside plausible unit ranges {r['unit_range_flags']}")
        state = np.asarray(lg["label/safety_state"]).astype(str)
        early = t <= start
        if (state[early] == "trip").any() or (np.asarray(lg["truth/state_feasible"], dtype=float)[early] <= 0).any():
            errs.append(f"{ep}: trip or domain exit before the monitoring start {start} s")
        if r.get("trip_source", "unavailable") == "unavailable" or r.get("domain_exit_source", "unavailable") == "unavailable":
            errs.append(f"{ep}: trip or domain-exit source unavailable")
        keep = int(r["n_rows_kept"])
        mon = (t >= start) & (np.arange(len(t)) < keep)
        av = {}
        for ch in rerun_runner.CONTROL_CHANNELS:
            a = np.asarray(lg[f"meta/obs_available_{ch}"]).astype(bool)
            h = np.asarray(lg[f"meta/obs_held_{ch}"], dtype=float)
            av[ch] = round(float(a[mon].mean()), 6) if mon.any() else None
            if mon.any() and not np.all(np.isfinite(h[mon & a])):
                errs.append(f"{ep}: non-finite conditioned observation of {ch} marked available")
            if mon.any() and a[mon].mean() < 0.9:
                errs.append(f"{ep}: {ch} available in only {a[mon].mean():.3f} of monitoring rows")
        per_ep[ep] = {"end_class": r["end_class"], "exposure_end_s": r.get("exposure_end_s"),
                      "monitoring_rows_inside_interval": int(mon.sum()), "availability_fraction_after_start": av}
    check("time_axis_units_channels_and_conditioned_observations", errs, per_episode=per_ep)
    errs = []
    dev_normals = [ep for ep in logs if ep.endswith("_normal")]
    rows = {ep: per_ep[ep]["monitoring_rows_inside_interval"] for ep in dev_normals}
    if len(dev_normals) != 4:
        errs.append(f"{len(dev_normals)} development normal runs with a log, expected 4")
    fit = None
    try:
        res = followup_analysis.analyse(out_dir, start_s=start, window_s=float(plan["settings"]["window_s"]["value"]),
                                        persist_s=float(plan["settings"]["persistence_s"]["value"]),
                                        cooldown_s=float(plan["settings"]["renotify_s"]["value"]))
        fit = {"fit_sample_n": res["definitions"]["fit_sample_n"], "state_fit_sample_n": res["definitions"]["state_fit_sample_n"]}
        th = res["definitions"]["thresholds"]
        bad = [k for k, v in th.items() if isinstance(v, (int, float)) and not math.isfinite(float(v))]
        if bad:
            errs.append(f"non-finite thresholds {bad}")
    except followup_analysis.InsufficientDevelopmentData as exc:
        errs.append(f"insufficient development normal data: {exc}")
    check("development_normal_data_sufficient", errs, monitoring_rows=rows, fit=fit,
          note="only the fit sizes and threshold validity are checked here; development detection results are not used to change any setting")
    errs = [f"{b}: {v}" for b, v in man["pair_exogenous_check"].items() if not v.get("identical")]
    check("pair_exogenous_inputs", errs, pairs={b: {k: v.get(k) for k in ("identical", "identical_whole_run", "sensor_draws_common_interval")}
                                               for b, v in man["pair_exogenous_check"].items()})
    rep = {"run_id": man["run_id"], "label": man["label"], "plan_sha256": man["plan_sha256"],
           "passed": all(c["passed"] for c in checks), "checks": checks}
    write_json(out_dir / "feasibility_report.json", rep)
    return rep


CLASS_KO = {"preserved_record": "보존 기록", "manuscript_supplement": "원고·보충자료",
            "public_base_adopted": "공개 기본 설정 채택", "new_choice": "이번 실험의 새 선택"}


def _short(v: Any, n: int = 90) -> str:
    if isinstance(v, dict) and set(v) == set(EXPECTED_BLOCK_NAMES()):
        return f"블록별 값 12개 (plan.json 참조)"
    t = json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v
    return t if len(t) <= n else t[: n - 1] + "…"


def EXPECTED_BLOCK_NAMES() -> list[str]:  # noqa: N802
    return [b for b, _ in EXPECTED_BLOCKS]


def provenance_tables(plan: dict[str, Any], out_dir: Path) -> None:
    """Settings provenance table (CSV and Markdown) generated from the plan."""
    rows = []
    for name, item in plan["settings"].items():
        rows.append({"setting": name, "source_class": item["status"], "value": _short(item["value"], 400),
                     "source": item.get("source", ""), "rationale": item.get("rationale", ""), "note": item.get("note", "")})
    with (out_dir / "SETTINGS_PROVENANCE.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    counts = {c: sum(1 for r in rows if r["source_class"] == c) for c in SOURCE_CLASSES}
    lines = ["# 재구성 설정 실험의 설정 출처표", "",
             "이 표는 `rerun/reconstructed/plan.json`에서 자동으로 만든 것입니다 (`python -B code/reconstructed_study.py table`).",
             "이 실험은 수정된 BoilerLens 엔진과 명시적으로 재구성한 설정으로 새로 실행한 24개 운전입니다. "
             "R2 원실험의 복원이나 원결과의 재현이 아닙니다.", "",
             "| 출처 등급 | 뜻 | 설정 수 |", "|---|---|---|"]
    for c in SOURCE_CLASSES:
        lines.append(f"| {CLASS_KO[c]} (`{c}`) | {plan['source_classes'][c]} | {counts[c]} |")
    lines += ["", "실행마다 엔진 설정의 모든 값과 출처 등급은 실행 디렉터리의 `<episode>.provenance.json`에 있습니다. "
              "계획에 이름이 없는 엔진 값은 공개 기본 설정에서 그대로 상속되며 `public_base_adopted`로 기록됩니다.",
              "메타데이터의 기능 사건·정지·영역 이탈 시각(" + ", ".join(f"`{c}`" for c in plan["not_used_as_inputs"]) +
              ")은 입력으로 쓰지 않습니다.", "",
              "| 설정 | 출처 등급 | 값 | 출처 | 근거·비고 |", "|---|---|---|---|---|"]
    for r in rows:
        why = " ".join(x for x in (r["rationale"], r["note"]) if x)
        cell = lambda x: str(x).replace("|", "\\|").replace("\n", " ")  # noqa: E731
        lines.append(f"| `{r['setting']}` | {CLASS_KO[r['source_class']]} | {cell(_short(plan['settings'][r['setting']]['value']))} "
                     f"| {cell(r['source'])} | {cell(why)} |")
    (out_dir / "SETTINGS_PROVENANCE.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("readiness", "freeze", "table", "check-feasibility"):
        p = sub.add_parser(name)
        p.add_argument("--plan", type=Path, default=PLAN_REL if name == "table" else CURRENT_PLAN_REL)
    for name in ("feasibility", "run"):
        p = sub.add_parser(name)
        p.add_argument("--plan", type=Path, default=CURRENT_PLAN_REL)
        p.add_argument("--blocks", default=None, help="must name the full set (or 'all'); partial selections are refused")
        p.add_argument("--run-id", required=True)
        p.add_argument("--jobs", type=int, default=4)
    sub.choices["check-feasibility"].add_argument("--run-id", required=True)
    p = sub.add_parser("_worker")
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument("--episode", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--config-sha", required=True)
    a = ap.parse_args(argv)
    plan_path = (a.plan if a.plan.is_absolute() else ROOT / a.plan).resolve()
    if a.cmd == "_worker":
        return worker(plan_path, a.episode, a.out, a.config_sha)
    if a.cmd == "freeze":
        print(json.dumps(freeze(plan_path), indent=1, ensure_ascii=False)[:2000])
        return 0
    plan = load_plan(plan_path)
    if a.cmd == "table":
        provenance_tables(plan, plan_path.parent)
        return 0
    if a.cmd == "check-feasibility":
        rep = feasibility_report(ROOT / FEAS_OUT / a.run_id, plan)
        print(json.dumps({"passed": rep["passed"], "checks": [{k: c[k] for k in ("check", "passed", "errors")} for c in rep["checks"]]},
                         indent=1, ensure_ascii=False))
        return 0 if rep["passed"] else 1
    if a.cmd == "readiness":
        rep = readiness(plan, ROOT)
        print(json.dumps({k: v for k, v in rep.items() if k != "episode_config_sha256"}, indent=1, ensure_ascii=False))
        return 0 if rep["ready"] else 1
    if not all(ch.isalnum() or ch in "-_" for ch in a.run_id):
        raise SystemExit("run ID: letters, digits, '-' and '_' only")
    if a.cmd == "run":
        rep = readiness(plan, ROOT, require_frozen=True)
        if not rep["ready"]:
            print(json.dumps([c for c in rep["checks"] if not c["passed"]], indent=1, ensure_ascii=False)[:4000])
            raise SystemExit("study run refused: readiness failed or the plan is not frozen")
        blocks = select_blocks(plan, a.blocks, mode="study")
        out = ROOT / STUDY_OUT / a.run_id
        label = ("reconstructed-configuration study run (new 24-run experiment with the fixed engine; "
                 "not a restoration or reproduction of the R2 original runs)")
    else:
        rep = readiness(plan, ROOT)
        failed = [c["check"] for c in rep["checks"] if not c["passed"] and c["check"] not in ("pins", "frozen_episode_configs")]
        if failed:
            raise SystemExit(f"feasibility refused: readiness checks failed {failed}")
        blocks = select_blocks(plan, a.blocks, mode="feasibility")
        out = ROOT / FEAS_OUT / a.run_id
        label = "feasibility check on development blocks only (reconstructed configuration; not part of the study)"
    if in_preserved_dir(out):
        raise SystemExit("refusing to write into preserved directories")
    man = run_all(plan_path, out, blocks, label=label, jobs=a.jobs, rep=rep, require_frozen=(a.cmd == "run"))
    print(json.dumps({"run_id": man["run_id"], "end_class_counts": man["end_class_counts"],
                      "pairs_identical": {b: v.get("identical") for b, v in man["pair_exogenous_check"].items()}}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
