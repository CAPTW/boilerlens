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
import sys
import zipfile
from pathlib import Path
from typing import Any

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
            if not (isinstance(ids.get(k), str) and ids[k].strip()):
                errs.append(f"{b}.{k}: missing or empty")
    return errs


def _validate_load(v: Any, blocks: list[str]) -> list[str]:
    if not isinstance(v, dict):
        return ["must map each block to a load tape file with its sha256"]
    errs = []
    for b in blocks:
        item = v.get(b)
        if not (isinstance(item, dict) and isinstance(item.get("path"), str) and isinstance(item.get("sha256"), str)
                and len(item["sha256"]) == 64):
            errs.append(f"{b}: needs path and sha256")
    return errs


def _validate_patches(v: Any) -> list[str]:
    if not (isinstance(v, list) and v):
        return ["must list the study engine files (path, sha256)"]
    return [f"entry {i}: needs path and 64-hex sha256" for i, e in enumerate(v)
            if not (isinstance(e, dict) and isinstance(e.get("path"), str) and isinstance(e.get("sha256"), str) and len(e["sha256"]) == 64)]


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
    validators = {
        "dt_s": lambda v: [] if _num(v) and float(v) > 0 else ["must be a positive number"],
        "horizon_s": lambda v: [] if _num(v) and float(v) > 0 else ["must be a positive number"],
        "sensor_sample_period_s": lambda v: [] if _num(v) and float(v) > 0 else ["must be a positive number"],
        "pressure_level_protection_limits": _validate_limits,
        "exogenous_stream_ids": lambda v: _validate_streams(v, blocks),
        "load_realization": lambda v: _validate_load(v, blocks),
        "study_engine_patches": _validate_patches,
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
