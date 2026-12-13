"""Single entrypoint for the planned post-fix rerun (preparation only).

Stage: "재실험 전 수정 후보" (fix candidate before rerun).  This script does
not run the 24 study episodes.  It

  --check         reports whether every setting the rerun needs is confirmed
                  from preserved records, and lists what is assumed or missing;
  --emit-overlays writes one settings overlay per episode (24 JSON files) to
                  a separate output directory, each setting tagged with its
                  provenance ("confirmed", "documented", "assumed", "missing").

Exit status of --check is 0 only when no setting is "assumed" or "missing".
A reconstructed configuration is never an exact reproduction of the original
runs.  Usage:

  python -B code/rerun_study.py --plan rerun/rerun_plan.json --check
  python -B code/rerun_study.py --plan rerun/rerun_plan.json --emit-overlays --out rerun_overlays
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import zipfile
from pathlib import Path
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import load_csv, resolve_repo_root, sha256_file, write_json  # noqa: E402

STATUSES = ("confirmed", "documented", "assumed", "missing")

# Source aliases: a confirmed/documented source must name at least one
# document that exists in this repository (alias or repository path).
SOURCE_ALIASES = {
    "Supplement R2": "manuscript_verification/r2_text_archive/PUB053_Supplement_R2.txt",
    "Supplement S": "manuscript_verification/r2_text_archive/PUB053_Supplement_R2.txt",
    "Manuscript R2": "manuscript_verification/r2_text_archive/PUB053_Manuscript_R2.txt",
}


def load_plan(path: Path) -> dict[str, Any]:
    plan = json.loads(path.read_text(encoding="utf-8"))
    for name, item in plan["settings"].items():
        if item.get("status") not in STATUSES:
            raise ValueError(f"setting {name}: status must be one of {STATUSES}")
        if item["status"] in ("confirmed", "documented") and not item.get("source"):
            raise ValueError(f"setting {name}: a confirmed/documented value needs a source")
    return plan


def resolve_sources(source: str, root: Path) -> tuple[list[str], list[str]]:
    """Return (existing documents, unresolved parts) named by a source string."""
    found: list[str] = []
    unresolved: list[str] = []
    for part in [p.strip() for p in str(source).split(";") if p.strip()]:
        doc = None
        for alias, rel in SOURCE_ALIASES.items():
            if part.startswith(alias):
                doc = rel
                break
        if doc is None:
            token = part.split()[0]
            if "/" in token or token.endswith((".csv", ".py", ".json", ".md", ".txt", ".yaml")):
                doc = token
        if doc is not None and (root / doc).is_file():
            found.append(doc)
        else:
            unresolved.append(part)
    return found, unresolved


def _num(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def _validate_limits(v: Any) -> list[str]:
    keys = ("level_LLL", "level_LL", "level_H", "level_HH", "pressure_H")
    if not isinstance(v, dict):
        return ["must be an object with alarm and trip limits"]
    errs = []
    for grp in ("alarm", "trip"):
        g = v.get(grp)
        if not isinstance(g, dict):
            errs.append(f"{grp}: missing")
            continue
        for k in keys:
            if k in g and not _num(g[k]):
                errs.append(f"{grp}.{k}: not a finite number")
        if not any(k in g for k in keys):
            errs.append(f"{grp}: no pressure/level limit given")
        for k in ("level_LLL", "level_LL", "level_H", "level_HH"):
            if _num(g.get(k)) and not (0.0 <= float(g[k]) <= 1.5):
                errs.append(f"{grp}.{k}: outside the 0-1.5 m drum range")
    return errs


_HEX64 = re.compile(r"^[0-9a-f]{64}$")

# Machine-readable input formats that the runner can actually use
# (code/rerun_runner.py).  A value in any other form is not executable.
#   load_realization      {block: {"path", "sha256", "time_column", "value_column",
#                                  "interpolation": "previous" | "linear"}}
#                         CSV; time from 0 s to at least horizon_s, strictly
#                         increasing; values are steam-valve commands in [0, 1].
#   exogenous_stream_ids  {block: {"load": int, "sensor": int, "fault": int}}
#                         load -> scenario random stream (used only when no load
#                         tape is given), sensor -> sensor random stream
#                         (sim.sensor_seed); fault is recorded only (the leak law
#                         has no random draws).  Integer seeds of numpy
#                         default_rng; whether they equal the original
#                         generator states is not checked here.
#   sensor_table          {channel: {key: number}} for every control channel,
#                         keys from SENSOR_KEYS.  Keys left out are inherited
#                         from the public base config (BASE_CONFIG_REL); the
#                         merged node is what is checked (effective_sensor_config).
#   study_engine_patches  [{"path", "sha256", "target"}]: a recovered engine file
#                         and the file of simulator_source/src it corresponds to.
#                         It must be byte-identical to the candidate's target;
#                         differing files are reported, never copied in.
SENSOR_KEYS = {"tau_s": (0.0, None), "noise_std": (0.0, None), "drift_per_hour": (None, None), "bias": (None, None),
               "dropout_p": (0.0, 1.0), "sample_period_s": (1e-9, None), "dead_time_s": (0.0, None),
               "range_min": (None, None), "range_max": (None, None), "spike_p": (0.0, 1.0), "spike_std": (0.0, None),
               "block_dropout_p": (0.0, 1.0)}
CONTROL_CHANNELS = ("drum_level", "drum_pressure", "steam_flow", "feedwater_flow")
ENGINE_SRC = Path("simulator_source") / "src"
# Public base config that code/rerun_runner.py starts every engine config from.
# A sensor_table entry is merged into its sensors.<channel> node; readiness and
# the runner both check the merged (effective) node, not only the table.
BASE_CONFIG_REL = Path("simulator_source") / "configs" / "ab4_marine_aux.yaml"
BASE_CONFIG = Path(__file__).resolve().parents[1] / BASE_CONFIG_REL


def _is_hex64(v: Any) -> bool:
    return isinstance(v, str) and bool(_HEX64.match(v))


def _resolve(root: Path, rel: str) -> Path:
    p = Path(rel)
    return p if p.is_absolute() else root / p


def _int_seed(v: Any) -> int | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, int) and v >= 0:
        return v
    if isinstance(v, str) and v.strip().isdigit():
        return int(v.strip())
    return None


def _validate_streams(v: Any, blocks: list[str]) -> list[str]:
    if not isinstance(v, dict):
        return ["must map each block to its load/sensor/fault stream IDs"]
    errs = []
    for b in blocks:
        ids = v.get(b)
        if not isinstance(ids, dict):
            errs.append(f"{b}: missing")
            continue
        for k in ("load", "sensor", "fault"):
            if ids.get(k) is None or (isinstance(ids.get(k), str) and not ids[k].strip()):
                errs.append(f"{b}.{k}: missing or empty")
            elif _int_seed(ids[k]) is None:
                errs.append(f"{b}.{k}: {ids[k]!r} is not a non-negative integer seed the engine can use")
    return errs


def load_tape(entry: dict[str, Any], root: Path) -> tuple[list[float], list[float]]:
    """Read a load tape CSV (path, time_column, value_column); raises ValueError on format errors."""
    import csv

    path = _resolve(root, entry["path"])
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    tc, vc = entry.get("time_column"), entry.get("value_column")
    if not rows or tc not in rows[0] or vc not in rows[0]:
        raise ValueError(f"columns {tc!r}/{vc!r} not found")
    try:
        times = [float(r[tc]) for r in rows]
        vals = [float(r[vc]) for r in rows]
    except (TypeError, ValueError) as exc:
        raise ValueError(f"non-numeric cell ({exc})") from exc
    return times, vals


def validate_load_entry(entry: Any, root: Path, horizon_s: float | None) -> list[str]:
    if not isinstance(entry, dict):
        return ["needs path, sha256, time_column, value_column, interpolation"]
    errs = []
    for k in ("path", "time_column", "value_column"):
        if not (isinstance(entry.get(k), str) and entry[k].strip()):
            errs.append(f"{k} missing")
    if entry.get("interpolation") not in ("previous", "linear"):
        errs.append("interpolation must be 'previous' or 'linear'")
    if not _is_hex64(entry.get("sha256")):
        errs.append("sha256 is not 64 lower-case hex digits")
    if errs:
        return errs
    path = _resolve(root, entry["path"])
    if not path.is_file():
        return [f"{entry['path']}: not found"]
    if sha256_file(path) != entry["sha256"]:
        return [f"{entry['path']}: sha256 mismatch"]
    try:
        times, vals = load_tape(entry, root)
    except (OSError, ValueError) as exc:
        return [f"{entry['path']}: unreadable tape ({exc})"]
    if not all(math.isfinite(x) for x in times + vals):
        errs.append("non-finite time or value")
    elif any(b <= a for a, b in zip(times, times[1:])):
        errs.append("time column is not strictly increasing")
    else:
        if times[0] > 0.0:
            errs.append(f"tape starts at {times[0]} s, after 0 s")
        if horizon_s is not None and times[-1] < float(horizon_s):
            errs.append(f"tape ends at {times[-1]} s, before the planned horizon {horizon_s} s")
        if any(not (0.0 <= x <= 1.0) for x in vals):
            errs.append("values outside the 0-1 steam-valve command range")
    return errs


def _validate_load(v: Any, blocks: list[str], root: Path | None = None, horizon_s: float | None = None) -> list[str]:
    if not isinstance(v, dict):
        return ["must map each block to a load tape file with its sha256"]
    errs = []
    for b in blocks:
        for e in validate_load_entry(v.get(b), root or Path("."), horizon_s):
            errs.append(f"{b}: {e}")
    return errs


def validate_sensor_table(v: Any) -> list[str]:
    if not isinstance(v, dict):
        return ["not machine-readable: must map each control channel to numeric sensor parameters"]
    errs = []
    for ch in CONTROL_CHANNELS:
        item = v.get(ch)
        if not isinstance(item, dict) or not item:
            errs.append(f"{ch}: missing")
            continue
        for k, x in item.items():
            if k not in SENSOR_KEYS:
                errs.append(f"{ch}.{k}: unknown sensor parameter")
                continue
            if not _num(x):
                errs.append(f"{ch}.{k}: not a finite number")
                continue
            lo, hi = SENSOR_KEYS[k]
            if (lo is not None and float(x) < lo) or (hi is not None and float(x) > hi):
                errs.append(f"{ch}.{k}: {x} out of range")
        if _num(item.get("range_min")) and _num(item.get("range_max")) and float(item["range_min"]) >= float(item["range_max"]):
            errs.append(f"{ch}: range_min >= range_max")
    return errs


def base_sensor_nodes(path: Path = BASE_CONFIG) -> dict[str, dict[str, Any]]:
    """sensors section of the public base config (the runner's starting point)."""
    cfg = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    return dict(cfg.get("sensors") or {})


def check_sensor_nodes(nodes: dict[str, dict[str, Any]], origin: dict[tuple[str, str], str] | None = None) -> list[str]:
    """Check the effective sensor configuration of every control channel, i.e.
    after the plan's table has been merged into the base config.  ``origin``
    names where each value came from, for the messages."""
    origin = origin or {}
    errs: list[str] = []
    for ch in CONTROL_CHANNELS:
        node = nodes.get(ch)
        if not isinstance(node, dict) or not node:
            errs.append(f"{ch}: no effective sensor configuration")
            continue
        for k, lim in SENSOR_KEYS.items():
            if k not in node:
                continue
            x = node[k]
            if not _num(x):
                errs.append(f"{ch}.{k}: effective value {x!r} is not a finite number ({origin.get((ch, k), '?')})")
                continue
            lo, hi = lim
            if (lo is not None and float(x) < lo) or (hi is not None and float(x) > hi):
                errs.append(f"{ch}.{k}: effective value {x} out of range ({origin.get((ch, k), '?')})")
        if not _num(node.get("sample_period_s")):
            errs.append(f"{ch}: no effective sample_period_s")
        lo_v, hi_v = node.get("range_min"), node.get("range_max")
        if _num(lo_v) and _num(hi_v) and float(lo_v) >= float(hi_v):
            errs.append(f"{ch}: effective range_min {lo_v} ({origin.get((ch, 'range_min'), '?')}) >= "
                        f"range_max {hi_v} ({origin.get((ch, 'range_max'), '?')})")
    return errs


def effective_sensor_config(
    table: Any,
    *,
    table_status: str,
    sample_period_s: Any,
    sample_period_status: str,
    base_nodes: dict[str, dict[str, Any]] | None = None,
) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], list[str]]:
    """Merge the plan's sensor_table into the base config and check the result.

    Shared by executable_check (readiness) and code/rerun_runner.py, so that a
    plan passes readiness only if the configuration the engine will receive is
    valid.  Returns (nodes per control channel, provenance per value, errors).
    Provenance keeps the real origin of each value: table values carry the
    sensor_table status, a sample period taken from sensor_sample_period_s
    carries that setting's status, and values inherited unchanged from the
    base config are "base_config" (not known to equal the study
    configuration), never the table's status.
    """
    errs = validate_sensor_table(table)
    if errs:
        return {}, [], errs
    base_nodes = base_sensor_nodes() if base_nodes is None else base_nodes
    base_src = BASE_CONFIG_REL.as_posix()
    nodes: dict[str, dict[str, Any]] = {}
    prov: list[dict[str, Any]] = []
    origin: dict[tuple[str, str], str] = {}

    def record(ch: str, k: str, v: Any, status: str, source: str) -> None:
        nodes[ch][k] = v
        origin[(ch, k)] = source
        prov.append({"config_path": f"sensors.{ch}.{k}", "value": v, "status": status, "source": source})

    for ch in CONTROL_CHANNELS:
        base = dict(base_nodes.get(ch) or {}) if ch != "feedwater_flow" else {}
        nodes[ch] = {}
        given = {k: float(v) for k, v in table[ch].items()}
        for k, v in base.items():
            if k in given or (k == "sample_period_s" and _num(sample_period_s)):
                continue
            record(ch, k, v, "base_config", f"{base_src} sensors.{ch}.{k} (inherited; not in sensor_table)")
        for k, v in given.items():
            record(ch, k, v, table_status, "plan:sensor_table")
        if "sample_period_s" not in given and _num(sample_period_s):
            record(ch, "sample_period_s", float(sample_period_s), sample_period_status,
                   "plan:sensor_sample_period_s (not in sensor_table)")
        if "quality_flag_logic" not in nodes[ch]:
            record(ch, "quality_flag_logic", "good", "assumed",
                   "runner default 'good' (no value in sensor_table or base config)")
    return nodes, prov, check_sensor_nodes(nodes, origin)


def _validate_sensor_setting(plan: dict[str, Any]) -> list[str]:
    s = plan["settings"]
    sp = s.get("sensor_sample_period_s", {})
    _, _, errs = effective_sensor_config(s["sensor_table"].get("value"), table_status=s["sensor_table"].get("status", ""),
                                         sample_period_s=sp.get("value"), sample_period_status=sp.get("status", ""))
    return errs


def check_engine_patches(v: Any, root: Path) -> tuple[list[str], list[dict[str, Any]]]:
    """Verify recovered engine files and compare them with the candidate engine (never copy them in)."""
    if not (isinstance(v, list) and v):
        return ["must list the study engine files (path, sha256, target)"], []
    errs: list[str] = []
    rel: list[dict[str, Any]] = []
    for i, e in enumerate(v):
        if not (isinstance(e, dict) and isinstance(e.get("path"), str) and isinstance(e.get("target"), str)):
            errs.append(f"entry {i}: needs path and target")
            continue
        if not _is_hex64(e.get("sha256")):
            errs.append(f"entry {i}: sha256 is not 64 lower-case hex digits")
            continue
        p = _resolve(root, e["path"])
        if not p.is_file():
            errs.append(f"entry {i}: {e['path']} not found")
            continue
        got = sha256_file(p)
        if got != e["sha256"]:
            errs.append(f"entry {i}: {e['path']} sha256 mismatch")
            continue
        tgt = root / ENGINE_SRC / e["target"]
        if not tgt.is_file():
            errs.append(f"entry {i}: target {ENGINE_SRC / e['target']} not in the candidate engine")
            continue
        tsha = sha256_file(tgt)
        rel.append({"path": e["path"], "target": str(ENGINE_SRC / e["target"]), "sha256": got, "candidate_sha256": tsha,
                    "relation": "identical" if tsha == got else "differs"})
        if tsha != got:
            errs.append(f"entry {i}: recovered {e['path']} differs from candidate {ENGINE_SRC / e['target']}; "
                        "not applied automatically, review which version the study run should pin")
    return errs, rel


def _validate_patches(v: Any, root: Path | None = None) -> list[str]:
    return check_engine_patches(v, root or Path("."))[0]


def check_original_file(entry: dict[str, Any], root: Path) -> list[str]:
    """A required original archive must exist, be a readable non-empty ZIP with
    the listed members, and match the sha256 recorded in the plan."""
    path = Path(entry["path"])
    path = path if path.is_absolute() else root / path
    errs: list[str] = []
    if not path.is_file():
        return [f"{entry['path']}: not found"]
    if path.stat().st_size == 0:
        return [f"{entry['path']}: empty file"]
    if not zipfile.is_zipfile(path):
        return [f"{entry['path']}: not a ZIP archive"]
    try:
        with zipfile.ZipFile(path) as zf:
            names = set(zf.namelist())
            bad = zf.testzip()
    except (zipfile.BadZipFile, OSError) as exc:
        return [f"{entry['path']}: unreadable ({exc})"]
    if not names:
        errs.append(f"{entry['path']}: archive has no members")
    if bad is not None:
        errs.append(f"{entry['path']}: corrupt member {bad}")
    members = entry.get("required_members") or []
    if not members:
        errs.append(f"{entry['path']}: plan lists no required members to check")
    for m in members:
        if not any(n == m or n.startswith(m) or ("/" + m) in n for n in names):
            errs.append(f"{entry['path']}: member {m} missing")
    want = entry.get("sha256")
    if not (isinstance(want, str) and len(want) == 64):
        errs.append(f"{entry['path']}: sha256 not recorded in the plan")
    elif sha256_file(path) != want:
        errs.append(f"{entry['path']}: sha256 mismatch")
    return errs


def document_check(plan: dict[str, Any]) -> dict[str, Any]:
    """List settings by provenance status (a document list, not an execution check)."""
    by_status: dict[str, list[str]] = {s: [] for s in STATUSES}
    for name, item in plan["settings"].items():
        by_status[item["status"]].append(name)
    return {"settings_by_status": by_status,
            "all_confirmed_or_documented": not by_status["assumed"] and not by_status["missing"]}


def executable_check(plan: dict[str, Any], root: Path) -> dict[str, Any]:
    """Can the study profile be executed as a rerun of the PUB053 design?

    Every condition must hold: no assumed/missing setting; every
    confirmed/documented source resolves to a document in the repository;
    required values present and of the right form/range; every original
    archive present, non-empty, readable, with its members and recorded hash;
    plan and preserved metadata consistent.
    """
    failures: list[str] = []
    doc = document_check(plan)
    for st in ("assumed", "missing"):
        for name in doc["settings_by_status"][st]:
            failures.append(f"setting {name}: status {st}")
    for name, item in plan["settings"].items():
        if item["status"] in ("confirmed", "documented"):
            found, unresolved = resolve_sources(item.get("source", ""), root)
            if not found:
                failures.append(f"setting {name}: source does not name a document in this repository ({item.get('source')!r})")
            if item.get("value") is None:
                failures.append(f"setting {name}: value is null")
    meta = load_csv(root / "data" / "episode_metadata.csv")
    blocks = sorted({m["block"] for m in meta})
    s = plan["settings"]
    hz = s.get("horizon_s", {}).get("value")
    hz = float(hz) if _num(hz) else None
    validators = {
        "dt_s": lambda v: [] if _num(v) and float(v) > 0 else ["must be a positive number"],
        "horizon_s": lambda v: [] if _num(v) and float(v) > 0 else ["must be a positive number"],
        "sensor_sample_period_s": lambda v: [] if _num(v) and float(v) > 0 else ["must be a positive number"],
        "pressure_level_protection_limits": _validate_limits,
        "exogenous_stream_ids": lambda v: _validate_streams(v, blocks),
        "load_realization": lambda v: _validate_load(v, blocks, root, hz),
        "sensor_table": lambda v: _validate_sensor_setting(plan),
        "study_engine_patches": lambda v: _validate_patches(v, root),
    }
    for name, fn in validators.items():
        if name not in s:
            failures.append(f"setting {name}: absent from plan")
            continue
        for e in fn(s[name].get("value")):
            failures.append(f"setting {name}: {e}")
    for m in meta:
        if _num(s.get("dt_s", {}).get("value")) and abs(float(m["dt_s"]) - float(s["dt_s"]["value"])) > 1e-9:
            failures.append(f"metadata {m['episode']}: dt_s {m['dt_s']} differs from plan")
        if _num(s.get("horizon_s", {}).get("value")) and abs(float(m["duration_s"]) - float(s["horizon_s"]["value"])) > 1e-9:
            failures.append(f"metadata {m['episode']}: duration_s {m['duration_s']} differs from plan")
    try:
        design = json.loads((root / "data" / "block_design.json").read_text(encoding="utf-8"))
        by_block = {b["block"]: b for b in design.get("blocks", [])}
        for m in meta:
            b = by_block.get(m["block"])
            if b is None:
                failures.append(f"block_design.json: block {m['block']} missing")
                continue
            if int(b["plant_seed"]) != int(m["plant_seed"]):
                failures.append(f"block {m['block']}: plant_seed differs between metadata and block_design.json")
            if m["condition"] == "tube_leak":
                for mk, bk in (("onset_s", "leak_onset_s"), ("progression_duration_s", "progression_duration_s"), ("leak_severity_k", "leak_severity_k")):
                    if abs(float(m[mk]) - float(b[bk])) > 1e-9:
                        failures.append(f"block {m['block']}: {mk} differs between metadata and block_design.json")
    except (OSError, ValueError, KeyError) as exc:
        failures.append(f"block_design.json unreadable or inconsistent: {exc}")
    for entry in plan.get("required_original_files", []):
        failures += check_original_file(entry, root)
    return {"passed": not failures, "failures": failures}


def readiness(plan: dict[str, Any], root: Path) -> dict[str, Any]:
    doc = document_check(plan)
    exe = executable_check(plan, root)
    missing_files = [f["path"] for f in plan.get("required_original_files", [])
                     if not (Path(f["path"]) if Path(f["path"]).is_absolute() else root / f["path"]).is_file()]
    return {
        "stage": "재실험 전 수정 후보 (fix candidate before rerun)",
        "rerun_ready": exe["passed"],
        "readiness_label": "완료" if exe["passed"] else "미완료",
        "n_episodes_in_metadata": len(load_csv(root / "data" / "episode_metadata.csv")),
        "document_check": doc,
        "executable_check": exe,
        "settings_by_status": doc["settings_by_status"],
        "missing_original_files": missing_files,
        "original_materials_status": plan.get("original_materials_status", "not recorded"),
        "metadata_sha256": sha256_file(root / "data" / "episode_metadata.csv"),
        "reproduction_class": (
            "rerun of the PUB053 design from recovered original configuration" if exe["passed"]
            else "not executable as a PUB053 rerun; any run is a reconstructed-configuration new experiment"
        ),
        "note": "Passing the executable check means the inputs are complete and consistent; it does not by itself make "
        "the run an exact reproduction of the original outputs.",
    }


def overlays(plan: dict[str, Any], root: Path) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for m in load_csv(root / "data" / "episode_metadata.csv"):
        ep = m["episode"]
        per_ep = {
            "plant_seed": {"value": int(m["plant_seed"]), "status": "confirmed", "source": "data/episode_metadata.csv"},
            "base_valve_command": {"value": float(m["base_regime"]), "status": "confirmed", "source": "data/episode_metadata.csv"},
            "condition": {"value": m["condition"], "status": "confirmed", "source": "data/episode_metadata.csv"},
            "split": {"value": m["split"], "status": "confirmed", "source": "data/episode_metadata.csv"},
        }
        if m["condition"] == "tube_leak":
            for key in ("onset_s", "progression_duration_s", "leak_severity_k"):
                per_ep[key] = {"value": float(m[key]), "status": "confirmed", "source": "data/episode_metadata.csv"}
        manual_fuel = plan["settings"].get("manual_fuel_cmd_by_base_command", {})
        if manual_fuel:
            per_ep["manual_fuel_cmd"] = {
                "value": manual_fuel["value"].get(f"{float(m['base_regime']):.2f}"),
                "status": manual_fuel["status"], "source": manual_fuel.get("source", ""),
            }
        per_ep["exogenous_streams"] = dict(plan["settings"]["exogenous_stream_ids"], note="shared by the normal and tube_leak branch of a block")
        out[ep] = {"episode": ep, "block": m["block"], "episode_settings": per_ep,
                   "common_settings": plan["settings"], "label": "reconstructed overlay; not an exact reproduction"}
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--plan", type=Path, default=Path("rerun/rerun_plan.json"))
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--emit-overlays", action="store_true")
    ap.add_argument("--out", type=Path, default=Path("rerun_overlays"))
    args = ap.parse_args()
    root = resolve_repo_root()
    plan_path = args.plan if args.plan.is_absolute() else root / args.plan
    plan = load_plan(plan_path)
    rep = readiness(plan, root)
    if args.emit_overlays:
        out = args.out if args.out.is_absolute() else root / args.out
        if out.resolve() in {(root / "results").resolve(), (root / "results_archived").resolve(), (root / "data").resolve()}:
            raise SystemExit("refusing to write into preserved directories")
        out.mkdir(parents=True, exist_ok=True)
        for ep, ov in overlays(plan, root).items():
            write_json(out / f"{ep}.overlay.json", ov)
        write_json(out / "readiness.json", rep)
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return 0 if rep["rerun_ready"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
