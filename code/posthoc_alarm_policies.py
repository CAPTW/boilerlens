"""Post-hoc alarm-policy analysis of the preserved R2 tables (no new simulation).

Label: "기존 기록의 사후 정책 분석" / post-hoc analysis of preserved R2 records.
Inputs are read only from the preserved tables; nothing in results/ is modified.

Inputs
  results/episode_results.csv           first post-onset alarms per episode and detector
  results/component_crossing_timing.csv component crossings and shared-threshold confirmations
  results/summary.csv                   selected thresholds per detector
  results/normal_persistence.csv        normal-episode peak scores
  data/episode_metadata.csv             onset, progression duration, k, base command, split
  data/reconstructed_inputs/ewls_fit_table4_reconstructed.json   sigma_F, sigma_D, b0, b1

Policies compared (first alarm only; repeat alarms / cooldown of the OR
policies are not defined here and are not evaluated):
  P1  existing combined detector C: common threshold on max(zF, zD), then 600 s persistence
  P2  common threshold on each component, each confirms 600 s persistence, then OR
  P3  each component with its own threshold, each confirms 600 s persistence, then OR
For P2/P3 the first alarm is the earliest branch confirmation.  Note that
"max(zF/thetaF, zD/thetaD) > 1 for 600 s" is a different rule from P3.

Usage:
  python -B code/posthoc_alarm_policies.py --out results_posthoc_r2
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import load_csv, resolve_repo_root, write_csv, write_json  # noqa: E402

METHOD_SHORT = {"B0_state": "S", "Flow_only": "F", "Command_only": "D", "B1_combined": "C"}
POLICIES = ("P1_combined_max_then_persist", "P2_common_theta_branch_persist_or", "P3_own_theta_branch_persist_or")


def _f(x: str | None) -> float | None:
    if x is None or str(x).strip() == "":
        return None
    return float(x)


def _min_present(*vals: float | None) -> float | None:
    present = [v for v in vals if v is not None]
    return min(present) if present else None


def _median(vals: list[float]) -> float | None:
    return statistics.median(vals) if vals else None


def load_inputs(root: Path) -> dict[str, Any]:
    meta = {m["episode"]: m for m in load_csv(root / "data" / "episode_metadata.csv")}
    ep_rows = load_csv(root / "results" / "episode_results.csv")
    comp = {int(r["block"]): r for r in load_csv(root / "results" / "component_crossing_timing.csv")}
    summary = {r["method"]: r for r in load_csv(root / "results" / "summary.csv")}
    persistence = load_csv(root / "results" / "normal_persistence.csv")
    fit = json.loads((root / "data" / "reconstructed_inputs" / "ewls_fit_table4_reconstructed.json").read_text(encoding="utf-8"))
    params = {p["parameter"]: float(p["full_precision_value"]) for p in fit["parameters"] if isinstance(p.get("full_precision_value"), (int, float))}
    first = {(r["episode"], r["method"]): _f(r["first_post_onset_alarm_s"]) for r in ep_rows}
    normal_alarms = {(r["episode"], r["method"]): int(r["normal_alarms"]) for r in ep_rows if r["normal_alarms"] != ""}
    events = {r["episode"]: (_f(r["event_start_s"]), _f(r["event_confirm_s"])) for r in ep_rows}
    return {"meta": meta, "first": first, "comp": comp, "summary": summary, "persistence": persistence,
            "params": params, "normal_alarms": normal_alarms, "events": events}


def leak_progress(t: float | None, onset: float, progression: float) -> float | None:
    """Configured severity s(t): linear 0 -> 1 from onset over the progression duration."""
    if t is None:
        return None
    return min(1.0, max(0.0, (t - onset) / progression))


def analyse(root: Path) -> dict[str, list[dict[str, Any]] | dict[str, Any]]:
    d = load_inputs(root)
    meta, first, comp = d["meta"], d["first"], d["comp"]
    th = {m: float(d["summary"][m]["threshold"]) for m in METHOD_SHORT}
    theta_common = th["B1_combined"]

    blocks: list[dict[str, Any]] = []
    for i in range(1, 9):
        ep = f"E{i}_tube_leak"
        m = meta[ep]
        onset = float(m["onset_s"])
        prog = float(m["progression_duration_s"])
        c = comp[i]
        if abs(float(c["onset"]) - onset) > 1e-6 or abs(float(c["theta"]) - theta_common) > 1e-12:
            raise ValueError(f"E{i}: component table onset/threshold disagree with metadata/summary")
        alarm = {METHOD_SHORT[k]: first[(ep, k)] for k in METHOD_SHORT}
        p1 = alarm["C"]
        p2 = _min_present(_f(c["flow_first_standalone_sharedtheta_confirm"]), _f(c["demand_first_standalone_sharedtheta_confirm"]))
        p3 = _min_present(alarm["F"], alarm["D"])
        ev_start, ev_conf = d["events"][ep]
        row: dict[str, Any] = {
            "block": f"E{i}", "base_valve_command": float(m["base_regime"]), "onset_s": onset,
            "progression_duration_s": prog, "leak_severity_k": float(m["leak_severity_k"]),
            "event_start_s": ev_start, "event_confirm_s": ev_conf,
        }
        for k, v in alarm.items():
            row[f"{k}_first_alarm_s"] = v
            row[f"{k}_delay_min"] = None if v is None else (v - onset) / 60.0
        for name, v in zip(POLICIES, (p1, p2, p3)):
            row[f"{name}_first_alarm_s"] = v
            row[f"{name}_delay_min"] = None if v is None else (v - onset) / 60.0
            row[f"{name}_s_at_alarm"] = leak_progress(v, onset, prog)
        row["P2_minus_P1_s"] = None if (p1 is None or p2 is None) else p2 - p1
        row["P3_minus_P1_s"] = None if (p1 is None or p3 is None) else p3 - p1
        row["F_minus_C_s"] = None if (alarm["F"] is None or p1 is None) else alarm["F"] - p1
        row["D_minus_C_s"] = None if (alarm["D"] is None or p1 is None) else alarm["D"] - p1
        row["S_minus_C_s"] = None if (alarm["S"] is None or p1 is None) else alarm["S"] - p1
        row["P3_branch"] = None if p3 is None else ("F" if p3 == alarm["F"] and (alarm["D"] is None or alarm["F"] < alarm["D"]) else "D")
        row["actual_leak_flow_at_alarm_kg_s"] = "missing: raw trajectories not available"
        row["steam_flow_at_alarm_kg_s"] = "missing: raw trajectories not available"
        blocks.append(row)

    def summ(rows: list[dict[str, Any]], label: str) -> list[dict[str, Any]]:
        out = []
        cols = [f"{k}_delay_min" for k in ("S", "F", "D", "C")] + [f"{p}_delay_min" for p in POLICIES]
        for col in cols:
            vals = [r[col] for r in rows if r[col] is not None]
            out.append({"group": label, "detector_or_policy": col.replace("_delay_min", ""), "n_blocks": len(rows),
                        "n_alarmed": len(vals), "delay_median_min": _median(vals),
                        "delay_min_min": min(vals) if vals else None, "delay_max_min": max(vals) if vals else None})
        return out

    summary = summ(blocks, "E1-E8")
    groups: list[dict[str, Any]] = []
    for cmd in sorted({r["base_valve_command"] for r in blocks}, reverse=True):
        rows = [r for r in blocks if r["base_valve_command"] == cmd]
        for s in summ(rows, f"base_valve_command={cmd:g}"):
            s["blocks"] = " ".join(r["block"] for r in rows)
            s["progression_duration_median_s"] = _median([r["progression_duration_s"] for r in rows])
            s["k_median"] = _median([r["leak_severity_k"] for r in rows])
            groups.append(s)

    # normal-episode alarm counts by split and exposure
    normals: list[dict[str, Any]] = []
    for split in ("development", "evaluation"):
        eps = [e for e, m in meta.items() if m["condition"] == "normal" and m["split"] == split]
        exposure_s = sum(float(meta[e]["duration_s"]) - float(meta[e]["analysis_start_s"]) for e in eps)
        samples = sum(int(round((float(meta[e]["duration_s"]) - float(meta[e]["analysis_start_s"])) / float(meta[e]["dt_s"]))) + 1 for e in eps)
        for k, short in METHOD_SHORT.items():
            cnt = sum(d["normal_alarms"][(e, k)] for e in eps)
            normals.append({"split": split, "detector": short, "threshold": th[k], "n_episodes": len(eps),
                            "monitoring_exposure_s": exposure_s, "monitoring_timestamps": samples,
                            "alarm_count": cnt,
                            "note": "timestamps are serially dependent; not independent trials"})
    # existence of a first alarm under P2/P3 in normal episodes
    peak = {(r["episode"], r["method"]): float(r["score_max"]) for r in d["persistence"]}
    for split in ("development", "evaluation"):
        eps = [e for e, m in meta.items() if m["condition"] == "normal" and m["split"] == split]
        f_cross_common = [e for e in eps if peak[(e, "Flow_only")] > theta_common]
        p2_known = not f_cross_common
        p2_any = any(d["normal_alarms"][(e, "Command_only")] > 0 for e in eps) if p2_known else None
        p3_any = any(d["normal_alarms"][(e, "Flow_only")] > 0 or d["normal_alarms"][(e, "Command_only")] > 0 for e in eps)
        normals.append({"split": split, "detector": "P2 (first alarm exists)", "threshold": theta_common, "n_episodes": len(eps),
                        "monitoring_exposure_s": "", "monitoring_timestamps": "",
                        "alarm_count": "" if p2_any is None else int(p2_any),
                        "note": "existence only; flow peak below common threshold in all episodes" if p2_known else f"unknown: flow peak exceeds common threshold in {f_cross_common}"})
        normals.append({"split": split, "detector": "P3 (first alarm exists)", "threshold": f"F={th['Flow_only']}, D={th['Command_only']}", "n_episodes": len(eps),
                        "monitoring_exposure_s": "", "monitoring_timestamps": "", "alarm_count": int(p3_any),
                        "note": "existence only (any branch alarmed); counts, repeats and cooldown of the OR rule are not defined"})

    p = d["params"]
    units = {
        "label": "기존 기록의 사후 정책 분석 (post-hoc analysis of preserved R2 records)",
        "thresholds": th,
        "command_residual_threshold_in_command_units": th["Command_only"] * p["σD"],
        "command_residual_definition": (
            "600 s trailing mean of the applied feedwater command minus the development-normal linear reference "
            "b0 + b1 * (600 s trailing mean of observed steam flow); a threshold of theta_D * sigma_D on this residual, "
            "not an instantaneous valve opening"
        ),
        "command_reference": {"b0": p["b0"], "b1": p["b1"], "sigma_D": p["σD"]},
        "flow_residual_threshold_in_residual_units": th["Flow_only"] * p["σF"],
        "sigma_F": p["σF"],
        "leak_progress_definition": "s(t) = clamp((t - onset_s) / progression_duration_s, 0, 1); configured value, not a measured leak flow",
        "not_reported": ["actual leak flow at alarm", "steam flow at alarm", "leak/steam ratio at alarm"],
        "not_reported_reason": "the 24 observation/trace NPZ files are not available; nominal 7 bar / 1 kg/s approximations are not substituted",
    }
    return {"blocks": blocks, "summary": summary, "groups": groups, "normals": normals, "units": units}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=Path("results_posthoc_r2"))
    args = ap.parse_args()
    root = resolve_repo_root()
    out = args.out if args.out.is_absolute() else root / args.out
    if out.resolve() in {(root / "results").resolve(), (root / "results_archived").resolve()}:
        raise SystemExit("refusing to write into preserved results directories")
    out.mkdir(parents=True, exist_ok=True)
    res = analyse(root)
    write_csv(out / "policy_first_alarms_by_block.csv", res["blocks"], lineterminator="\n")
    write_csv(out / "policy_summary.csv", res["summary"], lineterminator="\n")
    write_csv(out / "base_command_group_stats.csv", res["groups"], lineterminator="\n")
    write_csv(out / "normal_alarm_counts_by_split.csv", res["normals"], lineterminator="\n")
    write_json(out / "definitions_and_units.json", res["units"])
    print(json.dumps({"out": str(out), "files": sorted(p.name for p in out.iterdir())}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
