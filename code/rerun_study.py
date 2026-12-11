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
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import load_csv, resolve_repo_root, sha256_file, write_json  # noqa: E402

STATUSES = ("confirmed", "documented", "assumed", "missing")


def load_plan(path: Path) -> dict[str, Any]:
    plan = json.loads(path.read_text(encoding="utf-8"))
    for name, item in plan["settings"].items():
        if item.get("status") not in STATUSES:
            raise ValueError(f"setting {name}: status must be one of {STATUSES}")
        if item["status"] in ("confirmed", "documented") and not item.get("source"):
            raise ValueError(f"setting {name}: a confirmed/documented value needs a source")
    return plan


def readiness(plan: dict[str, Any], root: Path) -> dict[str, Any]:
    by_status: dict[str, list[str]] = {s: [] for s in STATUSES}
    for name, item in plan["settings"].items():
        by_status[item["status"]].append(name)
    missing_files = [f for f in plan.get("required_original_files", []) if not (root / f["path"]).exists()]
    meta = load_csv(root / "data" / "episode_metadata.csv")
    ready = not by_status["assumed"] and not by_status["missing"] and not missing_files
    return {
        "stage": "재실험 전 수정 후보 (fix candidate before rerun)",
        "rerun_ready": ready,
        "readiness_label": "완료" if ready else "미완료",
        "n_episodes_in_metadata": len(meta),
        "settings_by_status": by_status,
        "missing_original_files": missing_files,
        "metadata_sha256": sha256_file(root / "data" / "episode_metadata.csv"),
        "note": "Settings marked assumed or missing must be resolved from the original applied configurations "
        "before the rerun can be called a rerun of the PUB053 design; otherwise it is a reconstructed-configuration run.",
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
