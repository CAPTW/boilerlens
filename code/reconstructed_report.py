"""Tables, figures and a Korean summary for the reconstructed 24-run study.

This is the new experiment that uses the fixed BoilerLens engine with an explicitly
reconstructed configuration (rerun/reconstructed/plan.json). It is not a restoration of
the R2 experiment and not a reproduction of its results.

Usage:
    python code/reconstructed_report.py --run-id <id> [--runs-root results_reconstructed]
                                        [--logs-dir DIR] [--out DIR] [--plan FILE]

Reads   <runs-root>/<id>/run_manifest.json, registry.json, *.record.json, LOG_CHECKSUMS.csv,
        and the per-run logs (parquet, provenance, sensor-draw traces) from --logs-dir
        (default: the run directory).  --plan defaults to the plan file named in the manifest.
Writes  --out (default <runs-root>/<id>/analysis/): followup_* from followup_analysis, plus
        report tables, figures and SUMMARY_KO.md.  An existing non-empty output directory is
        refused, so a re-analysis never overwrites the published results.

Before anything is written, verify_run_inputs() checks that the plan file is the one the run
was registered with (SHA-256 against run_manifest.json and registry.json), that manifest,
registry, per-run records and the plan's frozen table agree on every engine-configuration
hash, that the 24 configurations rebuilt from the plan still give those hashes, that every
log, provenance file and draw trace matches its recorded size and SHA-256, and that the
analysis code (code/_common.py, code/followup_analysis.py) is the code pinned in the plan.
Any mismatch stops the script; there is no warn-and-continue mode.

Thresholds come from the development normal runs (D1-D4) only, inside followup_analysis.
Nothing here changes a setting, a threshold rule or an outcome class.
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from pathlib import Path
from typing import Any, Mapping, Sequence

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import followup_analysis as fa  # noqa: E402

DETECTORS = ["S", "F", "D", "C"]
POLICIES = ["P1", "P2", "P3"]
NAMES = DETECTORS + POLICIES
NAME_KO = {
    "S": "S 상태 잔차", "F": "F 유량 잔차", "D": "D 명령 잔차", "C": "C 결합 점수",
    "P1": "P1 max(zF,zD)", "P2": "P2 C 임계 각각·OR", "P3": "P3 F·D 임계 각각·OR",
}
END_KO = {
    "normal_end": "정상 종료", "protection_trip": "보호 정지", "domain_exit": "모델 영역 이탈",
    "execution_failure": "실행 실패", "numeric_failure": "수치 실패", "not_run": "미실행",
}
GROUPS = [("development", None, "개발 D1-D4"), ("evaluation", None, "평가 E1-E8 전체"),
          ("evaluation", 0.55, "평가 기준명령 0.55"), ("evaluation", 0.50, "평가 기준명령 0.50")]

# Fixed categorical order of the reference palette (dataviz skill, light mode).
COLORS = {"S": "#257de0", "F": "#f47230", "D": "#00b894", "C": "#f2a600",
          "P1": "#ee7fac", "P2": "#008a17", "P3": "#6a4ce2"}
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
NAME_EN = {"S": "S state residual", "F": "F flow residual", "D": "D command residual", "C": "C combined",
           "P1": "P1 max(zF, zD)", "P2": "P2 F or D at C threshold", "P3": "P3 F or D at own thresholds"}


def _f(x: Any) -> float | None:
    if x is None or x == "" or x == "NA":
        return None
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _min(x: float | None) -> float | None:
    return None if x is None else round(x / 60.0, 1)


def _med(v: Sequence[float]) -> float | None:
    return statistics.median(v) if v else None


def write_csv(path: Path, rows: Sequence[Mapping[str, Any]]) -> None:
    keys: list[str] = []
    for r in rows:
        for k in r:
            if k not in keys:
                keys.append(k)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("NA" if r.get(k) is None else r.get(k)) for k in keys})


# ---------------------------------------------------------------- input provenance

ANALYSIS_CODE = ("code/_common.py", "code/followup_analysis.py")
RAW_SUFFIXES = (".parquet", ".provenance.json", ".sensor_draws.npz")


class InputMismatch(SystemExit):
    """Raised before any output is written when the analysis inputs do not match the run record."""


def _sha256(path: Path) -> str:
    import hashlib

    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_run_inputs(runs: Path, logs_dir: Path, plan_path: Path, *, root: Path = ROOT,
                      rebuild_configs: bool = True) -> list[str]:
    """Return every mismatch between the analysis inputs and the run record (empty list: consistent)."""
    errs: list[str] = []
    manifest = json.loads((runs / "run_manifest.json").read_text(encoding="utf-8"))
    reg_path = runs / "registry.json"
    registry = json.loads(reg_path.read_text(encoding="utf-8")) if reg_path.is_file() else None
    if registry is None:
        errs.append("registry.json is missing")
    plan_sha = _sha256(plan_path)
    if manifest.get("plan_sha256") != plan_sha:
        errs.append(f"plan file SHA-256 {plan_sha[:12]} differs from run_manifest.json plan_sha256 "
                    f"{str(manifest.get('plan_sha256'))[:12]}")
    if registry is not None and registry.get("plan_sha256") != manifest.get("plan_sha256"):
        errs.append("registry.json and run_manifest.json name different plans")
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    pins = plan.get("pins") or {}
    frozen = pins.get("episode_config_sha256") or {}
    if not pins:
        errs.append("plan is not frozen (no pins)")
    elif not frozen:
        errs.append("the frozen plan holds no episode_config_sha256 table")
    # one engine-configuration hash per episode, the same everywhere it is recorded
    records = manifest.get("records", {})
    reg_eps = (registry or {}).get("episodes", {})
    names = set(records) | set(reg_eps) | set(frozen)
    if registry is not None and set(records) != set(reg_eps):
        errs.append(f"manifest records and registry name different episodes: {sorted(set(records) ^ set(reg_eps))}")
    if frozen and set(frozen) != set(records):
        errs.append(f"frozen table and manifest records name different episodes: {sorted(set(frozen) ^ set(records))}")
    for ep in sorted(names):
        vals = {"manifest record": records.get(ep, {}).get("engine_config_sha256"),
                "registry": reg_eps.get(ep, {}).get("engine_config_sha256") if registry is not None else None,
                "frozen plan": frozen.get(ep)}
        rec_file = runs / f"{ep}.record.json"
        if rec_file.is_file():
            vals["record file"] = json.loads(rec_file.read_text(encoding="utf-8")).get("engine_config_sha256")
        else:
            errs.append(f"{ep}: {rec_file.name} is missing")
        if registry is None:
            vals.pop("registry")
        if len(set(vals.values())) != 1 or None in vals.values():
            errs.append(f"{ep}: engine-configuration hashes disagree ({', '.join(k for k in vals)})")
    if rebuild_configs and frozen and not errs:
        import reconstructed_study as rs
        import rerun_runner

        ovs = rs.episode_overlays(plan, root)
        for ep in sorted(frozen):
            try:
                cfg, _ = rs.build_full_config(plan, ovs[ep], root)
                if rerun_runner.sha256_obj(cfg) != frozen[ep]:
                    errs.append(f"{ep}: configuration rebuilt from the plan differs from the frozen hash")
            except Exception as exc:  # noqa: BLE001
                errs.append(f"{ep}: configuration could not be rebuilt ({type(exc).__name__}: {exc})")
    # the analysis code is the code pinned in the plan
    for rel in ANALYSIS_CODE:
        want = (pins.get("code_sha256") or {}).get(rel)
        if want is None or _sha256(root / rel) != want:
            errs.append(f"{rel} differs from the analysis code pinned in the plan")
    # raw files: present, recorded checksum, and the published checksum list
    # the analysis reads the episode list, so each listed log must be the one its record checks
    listed_eps = [e.get("episode") for e in manifest.get("episodes", [])]
    if len(set(listed_eps)) != len(listed_eps):
        errs.append("manifest episode list names an episode more than once")
    if set(listed_eps) != set(records):
        errs.append(f"manifest episode list and records name different episodes: "
                    f"{sorted(map(str, set(listed_eps) ^ set(records)))}")
    for e in manifest.get("episodes", []):
        r = records.get(e["episode"], {})
        if e.get("log_file") != r.get("log_file"):
            errs.append(f"{e['episode']}: manifest episode list and record give different log files")
        if e.get("log_sha256") != r.get("log_sha256"):
            errs.append(f"{e['episode']}: manifest episode list and record give different log SHA-256")
    expected: dict[str, tuple[int | None, str]] = {}
    for ep, r in records.items():
        for name, sha in (r.get("output_sha256") or {}).items():
            if name.endswith(RAW_SUFFIXES):
                expected[name] = (None, sha)
        if r.get("log_file"):
            expected[r["log_file"]] = (None, r.get("log_sha256"))
        if r.get("sensor_draw_trace_file"):
            expected[r["sensor_draw_trace_file"]] = (None, r.get("sensor_draw_trace_sha256"))
    ck = runs / "LOG_CHECKSUMS.csv"
    if ck.is_file():
        with ck.open(encoding="utf-8") as fh:
            listed = {row["file"]: (int(row["bytes"]), row["sha256"]) for row in csv.DictReader(fh)}
        for name in sorted(set(listed) | set(expected)):
            if name not in listed or name not in expected:
                errs.append(f"{name}: listed in only one of LOG_CHECKSUMS.csv and the run records")
            elif listed[name][1] != expected[name][1]:
                errs.append(f"{name}: LOG_CHECKSUMS.csv and the run record give different SHA-256")
            else:
                expected[name] = listed[name]
    for name, (size, sha) in sorted(expected.items()):
        f = logs_dir / name
        if not f.is_file():
            errs.append(f"{name}: not found in {logs_dir}")
            continue
        if size is not None and f.stat().st_size != size:
            errs.append(f"{name}: size {f.stat().st_size} differs from the recorded {size}")
        elif _sha256(f) != sha:
            errs.append(f"{name}: SHA-256 differs from the recorded value")
    return errs


def plan_parameters(plan: Mapping[str, Any]) -> dict[str, float]:
    s = plan["settings"]
    return {"start_s": float(s["monitoring_start_s"]["value"]), "window_s": float(s["window_s"]["value"]),
            "persist_s": float(s["persistence_s"]["value"]), "cooldown_s": float(s["renotify_s"]["value"])}


def block_base(root: Path) -> dict[str, float]:
    out: dict[str, float] = {}
    with (root / "data" / "episode_metadata.csv").open(encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            out[r["block"]] = float(r["base_regime"])
    return out


# ---------------------------------------------------------------- tables

def outcome_table(records: Mapping[str, Mapping[str, Any]], base: Mapping[str, float]) -> list[dict[str, Any]]:
    rows = []
    for ep in sorted(records):
        r = records[ep]
        block = ep.split("_", 1)[0]
        rows.append({
            "episode": ep, "block": block, "split": "development" if block.startswith("D") else "evaluation",
            "condition": "normal" if ep.endswith("_normal") else "tube_leak", "base_valve_command": base.get(block),
            "end_class": r.get("end_class"), "end_class_ko": END_KO.get(r.get("end_class", ""), ""),
            "end_cause": r.get("end_cause"), "last_time_s": r.get("last_time_s"), "n_rows": r.get("n_rows"),
            "exposure_end_s": r.get("exposure_end_s"), "exposure_end_reason": r.get("exposure_end_reason"),
            "wall_s": r.get("wall_s"), "log_sha256": r.get("log_sha256"),
            "engine_config_sha256": r.get("engine_config_sha256"),
        })
    return rows


def detection_summary(blocks: Sequence[Mapping[str, Any]], base: Mapping[str, float]) -> list[dict[str, Any]]:
    out = []
    for name in NAMES:
        for split, b, label in GROUPS:
            rows = [r for r in blocks if r["detector_or_policy"] == name and r["split"] == split
                    and (b is None or abs(base[r["block"]] - b) < 1e-9)]
            if not rows:
                continue
            det = [r for r in rows if r["status"] == "detected"]
            delays = [float(r["delay_s"]) for r in det]
            leads = [float(r["lead_s"]) for r in det if _f(r.get("lead_s")) is not None]
            ratios = [float(r["leak_to_steam_ratio_at_alarm"]) for r in det
                      if _f(r.get("leak_to_steam_ratio_at_alarm")) is not None]
            out.append({
                "group": label, "split": split, "base_valve_command": "all" if b is None else b,
                "detector_or_policy": name, "n_blocks": len(rows), "n_detected": len(det),
                "n_not_detected": sum(r["status"] == "not_detected" for r in rows),
                "n_censored_protection_trip": sum(r["status"] == "censored_protection_trip" for r in rows),
                "n_censored_domain_exit": sum(r["status"] == "censored_domain_exit" for r in rows),
                "n_with_pre_onset_alarm": sum(int(_f(r.get("pre_onset_alarms")) or 0) > 0 for r in rows),
                "delay_median_min_detected_only": _min(_med(delays)),
                "delay_min_min": _min(min(delays) if delays else None),
                "delay_max_min": _min(max(delays) if delays else None),
                "n_lead_defined": len(leads), "n_lead_negative": sum(x < 0 for x in leads),
                "n_lead_na_event_unobserved": len(det) - len(leads),
                "lead_median_min": _min(_med(leads)),
                "leak_to_steam_ratio_median_at_alarm": None if not ratios else round(_med(ratios), 4),
                "leak_to_steam_ratio_min_at_alarm": None if not ratios else round(min(ratios), 4),
                "leak_to_steam_ratio_max_at_alarm": None if not ratios else round(max(ratios), 4),
            })
    return out


def normal_alarm_table(normals: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for split in ("development", "evaluation"):
        for name in NAMES:
            rows = [r for r in normals if r["split"] == split and r["detector_or_policy"] == name]
            if not rows:
                continue
            exp_h = sum(float(r["monitoring_exposure_s"]) for r in rows) / 3600.0
            counts = [r["alarm_count"] for r in rows]
            count = None if any(c is None for c in counts) else int(sum(counts))
            out.append({"split": split, "detector_or_policy": name, "n_runs": len(rows),
                        "runs_with_alarm": sum(bool(r["first_alarm_exists"]) for r in rows),
                        "alarm_count": count, "monitoring_exposure_h": round(exp_h, 2),
                        "alarms_per_24h": None if count is None or exp_h == 0 else round(count / exp_h * 24.0, 3),
                        "note": "" if count is not None else "OR policy: existence of an alarm only"})
    return out


def paired_vs_c(blocks: Sequence[Mapping[str, Any]], base: Mapping[str, float]) -> list[dict[str, Any]]:
    by = {(r["block"], r["detector_or_policy"]): r for r in blocks}
    ev = sorted({r["block"] for r in blocks if r["split"] == "evaluation"})
    out = []
    for name in [n for n in NAMES if n != "C"]:
        for _, b, label in GROUPS[1:]:
            bl = [k for k in ev if b is None or abs(base[k] - b) < 1e-9]
            diffs = []
            both_not = only_x = only_c = 0
            for k in bl:
                x, c = by.get((k, name)), by.get((k, "C"))
                dx = x is not None and x["status"] == "detected"
                dc = c is not None and c["status"] == "detected"
                if dx and dc:
                    diffs.append(float(x["delay_s"]) - float(c["delay_s"]))
                elif dx:
                    only_x += 1
                elif dc:
                    only_c += 1
                else:
                    both_not += 1
            out.append({"group": label, "detector_or_policy": name, "reference": "C", "n_blocks": len(bl),
                        "n_both_detected": len(diffs), "n_earlier_than_C": sum(d < 0 for d in diffs),
                        "n_same_as_C": sum(d == 0 for d in diffs), "n_later_than_C": sum(d > 0 for d in diffs),
                        "n_only_this_detected": only_x, "n_only_C_detected": only_c, "n_neither_detected": both_not,
                        "paired_delay_diff_median_min": _min(_med(diffs)),
                        "paired_delay_diff_min_min": _min(min(diffs) if diffs else None),
                        "paired_delay_diff_max_min": _min(max(diffs) if diffs else None),
                        "note": "difference = this - C over blocks where both detected; negative = earlier"})
    return out


def per_block_table(blocks: Sequence[Mapping[str, Any]], base: Mapping[str, float]) -> list[dict[str, Any]]:
    out = []
    for r in sorted(blocks, key=lambda r: (r["split"] != "development", r["block"], NAMES.index(r["detector_or_policy"]))):
        out.append({"block": r["block"], "split": r["split"], "base_valve_command": base[r["block"]],
                    "detector_or_policy": r["detector_or_policy"], "status": r["status"],
                    "onset_s": r.get("onset_s"), "first_alarm_s": r.get("first_alarm_s"),
                    "delay_min": _min(_f(r.get("delay_s"))), "lead_min": _min(_f(r.get("lead_s"))),
                    "event_status": r.get("event_status"), "event_start_s": r.get("event_start_s"),
                    "pre_onset_alarms": r.get("pre_onset_alarms"), "censor_s": r.get("censor_s"),
                    "censor_reason": r.get("censor_reason"),
                    "leak_to_steam_ratio_at_alarm": r.get("leak_to_steam_ratio_at_alarm"),
                    "exposure_end_s": r.get("exposure_end_s"), "exposure_end_reason": r.get("exposure_end_reason")})
    return out


def log_checksums(runs: Path) -> list[dict[str, Any]]:
    """SHA-256 and size of the large per-run files that are not committed (logs, provenance, draw traces)."""
    import hashlib

    rows = []
    for f in sorted(runs.iterdir()):
        if f.suffix == ".parquet" or f.name.endswith(".provenance.json") or f.name.endswith(".sensor_draws.npz"):
            h = hashlib.sha256(f.read_bytes()).hexdigest()
            rows.append({"file": f.name, "bytes": f.stat().st_size, "sha256": h})
    return rows


def command_diagnostics(runs: Path, manifest: Mapping[str, Any], params: Mapping[str, float],
                        thresholds: Mapping[str, float]) -> list[dict[str, Any]]:
    """Descriptive check of the feedwater command per run (no setting or rule is changed by it).

    Fraction of monitored rows (inside the effective interval) with meta/fw_cmd >= 0.95, and the largest
    flow and command scores there, next to the development-normal thresholds.
    """
    import numpy as np
    from _common import reconstruct_features_from_observations

    eps = {e["episode"]: e for e in manifest["episodes"]}
    start = params["start_s"]
    full = {ep: fa.load_run_log(runs / e["log_file"]) for ep, e in eps.items()}
    bounds = {ep: fa.exposure_bounds(full[ep], start) for ep in eps}
    logs = {ep: fa.truncate_log(full[ep], bounds[ep]["n_rows_kept"]) for ep in eps}
    dev_blocks = sorted({e["block"] for e in eps.values() if e["split"] == "development"})
    rec = reconstruct_features_from_observations(logs, list(eps), dev_blocks=dev_blocks, window_s=params["window_s"],
                                                 start_s=start, require_conditioned=True)
    rows = []
    for ep in sorted(eps):
        tr, log = rec["traces"][ep], logs[ep]
        t = np.asarray(tr["time"], dtype=float)
        mon = t >= start
        fw = np.asarray(log["meta/fw_cmd"], dtype=float)[mon]
        rows.append({"episode": ep, "split": eps[ep]["split"], "condition": eps[ep]["condition"],
                     "monitored_rows": int(mon.sum()),
                     "fw_cmd_ge_0p95_fraction": round(float(np.mean(fw >= 0.95)), 4) if fw.size else None,
                     "fw_cmd_max": round(float(np.max(fw)), 4) if fw.size else None,
                     "flow_z_max": round(float(np.nanmax(tr["flow_z"][mon])), 3),
                     "command_z_max": round(float(np.nanmax(tr["command_z"][mon])), 3),
                     "theta_F": round(float(thresholds["F"]), 3), "theta_D": round(float(thresholds["D"]), 3),
                     "note": "descriptive; scores are compared with thresholds without the 600 s persistence rule"})
    return rows


# ---------------------------------------------------------------- figures

def _style(ax) -> None:
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=TEXT2, labelsize=9, length=0)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def figure_delay_by_block(blocks: Sequence[Mapping[str, Any]], base: Mapping[str, float], path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ev = sorted({r["block"] for r in blocks if r["split"] == "evaluation"})
    by = {(r["block"], r["detector_or_policy"]): r for r in blocks}
    fig, ax = plt.subplots(figsize=(8.0, 4.6), dpi=150)
    _style(ax)
    offs = {n: (i - 1.5) * 0.17 for i, n in enumerate(DETECTORS)}
    det_delays = [float(r["delay_s"]) / 60.0 for r in blocks
                  if r["split"] == "evaluation" and r["detector_or_policy"] in DETECTORS and r["status"] == "detected"]
    xmax = 25.0 * (int(max(det_delays + [25.0]) // 25.0) + 1)
    x_none = xmax + 25.0
    ax.axvline(xmax + 12.5, color=GRID, linewidth=1.0)
    for n in DETECTORS:
        xs, ys, cy = [], [], []
        for i, k in enumerate(ev):
            r = by.get((k, n))
            if r is None:
                continue
            if r["status"] == "detected":
                xs.append(float(r["delay_s"]) / 60.0)
                ys.append(i + offs[n])
            else:
                cy.append(i + offs[n])
        ax.scatter(xs, ys, s=34, color=COLORS[n], edgecolor="white", linewidth=1.2, zorder=3, label=NAME_EN[n])
        if cy:
            ax.scatter([x_none] * len(cy), cy, s=34, facecolor="white", edgecolor=COLORS[n], linewidth=1.4, zorder=3)
    ticks = [x for x in range(0, int(xmax) + 1, 25)]
    ax.set_xticks(ticks + [x_none])
    ax.set_xticklabels([str(x) for x in ticks] + ["none"])
    ax.set_xlim(-5, x_none + 10)
    ax.set_yticks(range(len(ev)))
    ax.set_yticklabels([f"{k}  ({base[k]:.2f})" for k in ev], color=TEXT, fontsize=9)
    ax.invert_yaxis()
    ax.set_xlabel("Detection delay after leak onset (min)", color=TEXT2, fontsize=9)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=4, frameon=False, fontsize=9, labelcolor=TEXT)
    fig.text(0.01, 0.01, "none (hollow): no confirmed alarm before run end or protection trip. Brackets: block base valve command.",
             color=TEXT2, fontsize=8)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(path.with_suffix(".svg"), metadata={"Date": None})
    fig.savefig(path.with_suffix(".png"))
    plt.close(fig)


def figure_paired(blocks: Sequence[Mapping[str, Any]], path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    by = {(r["block"], r["detector_or_policy"]): r for r in blocks}
    ev = sorted({r["block"] for r in blocks if r["split"] == "evaluation"})
    names = [n for n in NAMES if n != "C"]
    fig, ax = plt.subplots(figsize=(8.0, 4.2), dpi=150)
    _style(ax)
    ax.axvline(0, color=TEXT2, linewidth=1.0, zorder=2)
    for j, n in enumerate(names):
        vals = []
        for k in ev:
            x, c = by.get((k, n)), by.get((k, "C"))
            if x and c and x["status"] == "detected" and c["status"] == "detected":
                vals.append((float(x["delay_s"]) - float(c["delay_s"])) / 60.0)
        ax.scatter(vals, [j] * len(vals), s=34, color=COLORS[n], edgecolor="white", linewidth=1.2, zorder=3)
        if vals:
            m = statistics.median(vals)
            ax.plot([m, m], [j - 0.28, j + 0.28], color=TEXT, linewidth=2, zorder=2)
        ax.text(1.01, j, f"n={len(vals)}", transform=ax.get_yaxis_transform(), color=TEXT2, fontsize=8, va="center")
    ax.set_yticks(range(len(names)))
    ax.set_yticklabels([NAME_EN[n] for n in names], color=TEXT, fontsize=9)
    ax.invert_yaxis()
    ax.set_xlabel("Same-block delay difference, method - C (min; negative = earlier than C)", color=TEXT2, fontsize=9)
    fig.text(0.01, 0.01, "Evaluation blocks where both methods detected. Black bar: median.", color=TEXT2, fontsize=8)
    fig.tight_layout(rect=(0, 0.04, 0.95, 1))
    fig.savefig(path.with_suffix(".svg"), metadata={"Date": None})
    fig.savefig(path.with_suffix(".png"))
    plt.close(fig)


# ---------------------------------------------------------------- summary

def _fmt(x: Any) -> str:
    return "NA" if x is None else (f"{x:g}" if isinstance(x, float) else str(x))


def summary_ko(run_id: str, manifest: Mapping[str, Any], outcomes, det, normal, paired, defs, diag) -> str:
    counts = manifest["end_class_counts"]
    pair = manifest.get("pair_exogenous_check", {})
    n_pair_ok = sum(1 for v in pair.values() if v.get("identical"))
    th = defs["thresholds"]
    L = [
        f"# 재구성 설정 24개 운전 실험 결과 요약 ({run_id})",
        "",
        "이 결과는 수정된 BoilerLens 엔진과 명시적으로 재구성한 설정을 사용하는 새 24개 운전 실험입니다. "
        "기존 R2 원실험의 정확한 복원이나 원결과의 재현이 아닙니다. 설정마다 출처 등급(보존 기록, 원고·보충자료, "
        "공개 기본 설정 채택, 새 선택)을 rerun/reconstructed/SETTINGS_PROVENANCE.md에 적었습니다.",
        "",
        "## 방법",
        "",
        "- 블록: 개발 D1-D4, 평가 E1-E8. 블록마다 정상 운전과 관 누설 운전 1쌍, 모두 24개 운전.",
        "- 운전: 21,600 s, 주기 2 s, 처음 60 s 수동 후 캐스케이드. 블록별 플랜트 시드, 기준 밸브 명령, 누설 시작, "
        "진행 시간, 누설 계수는 보존 기록에서 가져왔고 D4는 기록된 대체 시드 3104를 썼습니다.",
        "- 부하 테이프와 센서·고장 난수 시드는 규칙으로 새로 만들었고 해시와 함께 고정했습니다. 같은 블록의 정상·누설 "
        "운전은 같은 테이프와 같은 시드를 씁니다.",
        "- 감시는 1,200 s부터, EWMA 120 s, 창 600 s, 지속 600 s, 재알림 1,800 s입니다.",
        "- 임계값은 개발 정상 운전 D1-D4만으로 정했습니다(정상 운전에서 알람이 없도록 하는 분위수). "
        f"S {th.get('S', float('nan')):.3f}, F {th.get('F', float('nan')):.3f}, D {th.get('D', float('nan')):.3f}, "
        f"C {th.get('C', float('nan')):.3f}.",
        "- 주 지표는 누설 시작부터 첫 알람까지의 지연입니다. 보조 지표 선행 시간은 기능 저하 사건 시작에서 알람을 뺀 값이며 "
        "음수(사건 뒤 알람)를 허용하고, 사건이 관찰되지 않으면 NA입니다. 보호 정지나 영역 이탈 뒤의 행은 분석에서 뺐습니다.",
        "",
        "## 운전 결과",
        "",
        "| 종료 분류 | 운전 수 |",
        "|---|---|",
    ]
    for k in ("normal_end", "protection_trip", "domain_exit", "execution_failure", "numeric_failure", "not_run"):
        L.append(f"| {END_KO[k]} | {counts.get(k, 0)} |")
    L += ["", "정상 종료가 아닌 운전:", ""]
    odd = [o for o in outcomes if o["end_class"] != "normal_end"]
    if not odd:
        L.append("- 없음")
    for o in odd:
        L.append(f"- {o['episode']}: {o['end_class_ko']}, {o['end_cause']}")
    L += ["", f"같은 블록 정상·누설 쌍의 외생 입력 확인: {n_pair_ok}/{len(pair)} 쌍이 공통 노출 구간에서 동일.", ""]
    L += ["## 탐지 결과 (평가 E1-E8)", "",
          "| 방법 | 묶음 | 블록 | 탐지 | 미탐지 | 보호정지 중도절단 | 영역이탈 중도절단 | 지연 중앙값(분) | 지연 범위(분) | 선행 정의/음수/NA | 알람 시 누설/증기 중앙값 |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in det:
        if r["split"] != "evaluation":
            continue
        L.append(f"| {r['detector_or_policy']} | {r['group']} | {r['n_blocks']} | {r['n_detected']} | {r['n_not_detected']} | "
                 f"{r['n_censored_protection_trip']} | {r['n_censored_domain_exit']} | "
                 f"{_fmt(r['delay_median_min_detected_only'])} | {_fmt(r['delay_min_min'])}-{_fmt(r['delay_max_min'])} | "
                 f"{r['n_lead_defined']}/{r['n_lead_negative']}/{r['n_lead_na_event_unobserved']} | "
                 f"{_fmt(r['leak_to_steam_ratio_median_at_alarm'])} |")
    L += ["", "지연 통계는 탐지한 블록만 대상으로 합니다. 분모는 각 행의 블록 수입니다.", "",
          "## 정상 운전 알람", "", "| 구분 | 방법 | 운전 | 알람 있는 운전 | 알람 수 | 감시 노출(시간) | 24시간당 |", "|---|---|---|---|---|---|---|"]
    for r in normal:
        L.append(f"| {r['split']} | {r['detector_or_policy']} | {r['n_runs']} | {r['runs_with_alarm']} | {_fmt(r['alarm_count'])} | "
                 f"{r['monitoring_exposure_h']} | {_fmt(r['alarms_per_24h'])} |")
    L += ["", "P2, P3는 OR 정책이라 반복 횟수가 정의되지 않아 알람 유무만 셉니다.", "",
          "## 같은 블록 비교 (C 기준, 평가 전체)", "",
          "| 방법 | 둘 다 탐지 | C보다 빠름 | 같음 | C보다 늦음 | 이 방법만 탐지 | C만 탐지 | 차이 중앙값(분) |", "|---|---|---|---|---|---|---|---|"]
    for r in paired:
        if r["group"] != "평가 E1-E8 전체":
            continue
        L.append(f"| {r['detector_or_policy']} | {r['n_both_detected']} | {r['n_earlier_than_C']} | {r['n_same_as_C']} | "
                 f"{r['n_later_than_C']} | {r['n_only_this_detected']} | {r['n_only_C_detected']} | "
                 f"{_fmt(r['paired_delay_diff_median_min'])} |")
    def g(name: str, group: str = "평가 E1-E8 전체") -> Mapping[str, Any]:
        return next(r for r in det if r["detector_or_policy"] == name and r["group"] == group)

    def pv(name: str) -> Mapping[str, Any]:
        return next(r for r in paired if r["detector_or_policy"] == name and r["group"] == "평가 E1-E8 전체")

    def frac(split: str, cond: str) -> tuple[float, float]:
        v = [r["fw_cmd_ge_0p95_fraction"] for r in diag if r["split"] == split and r["condition"] == cond]
        return min(v), max(v)

    def zmax(cond: str) -> float:
        return max(r["command_z_max"] for r in diag if r["split"] == "evaluation" and r["condition"] == cond)

    c, f, d, s_ = g("C"), g("F"), g("D"), g("S")
    nmin, nmax = frac("evaluation", "normal")
    dmin, dmax = frac("development", "normal")
    ev_norm = {r["detector_or_policy"]: r for r in normal if r["split"] == "evaluation"}
    L += ["", "## 주요 결과", "",
          f"- 결합 점수 C와 유량 잔차 F는 평가 누설 블록 {c['n_blocks']}개를 모두 탐지했습니다. 지연 중앙값은 C "
          f"{_fmt(c['delay_median_min_detected_only'])}분, F {_fmt(f['delay_median_min_detected_only'])}분입니다. "
          f"같은 블록 비교에서 F는 C보다 {pv('F')['n_earlier_than_C']}개 블록에서 이르고 {pv('F')['n_same_as_C']}개 블록에서 같았고, C가 F보다 빠른 블록은 "
          f"{pv('F')['n_later_than_C']}개였습니다. 블록별 차이(F-C)의 중앙값은 {_fmt(pv('F')['paired_delay_diff_median_min'])}분이며, 두 지연 중앙값의 차이와는 다른 값입니다.",
          f"- 명령 잔차 D는 {d['n_blocks']}개 중 {d['n_detected']}개만 탐지했습니다. 미탐지 {d['n_not_detected']}개, "
          f"보호 정지로 인한 중도절단 {d['n_censored_protection_trip']}개입니다. 이번 실험에서 F에 D를 더한 C는 첫 탐지를 앞당기지 못했습니다.",
          f"- 상태 편차 S는 {s_['n_detected']}개를 탐지했고 지연 중앙값은 {_fmt(s_['delay_median_min_detected_only'])}분입니다. "
          f"선행 시간이 정의된 {s_['n_lead_defined']}개 모두 음수여서, 기능 저하 구간이 시작된 뒤에 알람이 났습니다.",
          f"- 평가 정상 운전 {ev_norm['C']['n_runs']}개(감시 노출 {ev_norm['C']['monitoring_exposure_h']}시간)에서 D와 C는 각각 "
          f"{ev_norm['D']['runs_with_alarm']}개 운전에서 알람을 냈고(운전마다 1회), S와 F는 알람이 없었습니다. 표본이 작아 알람이 없었다는 것을 오경보율 0으로 해석하지 않습니다.",
          f"- 기준 명령 0.50 블록은 0.55 블록보다 C 지연 중앙값이 길었습니다({_fmt(g('C', '평가 기준명령 0.50')['delay_median_min_detected_only'])}분 대 "
          f"{_fmt(g('C', '평가 기준명령 0.55')['delay_median_min_detected_only'])}분). 0.50 블록은 누설 진행도 느리게 기록되어 있어 한 원인으로 나눌 수 없습니다.",
          "",
          "## 급수 명령 진단 (설명용)", "",
          f"정상 운전에서도 급수 명령이 0.95 이상인 감시 구간 비율이 개발 {dmin:.1%}-{dmax:.1%}, 평가 {nmin:.1%}-{nmax:.1%}였습니다. "
          f"평가 누설 운전의 명령 점수 최댓값({zmax('tube_leak'):.2f})은 평가 정상 운전의 최댓값({zmax('normal'):.2f})과 비슷했습니다. "
          "급수 명령이 정상 운전에서 이미 자주 높은 값에 머물러 누설로 인한 명령 증가가 점수에 잘 나타나지 않았을 가능성이 있습니다. "
          "이 가능성은 따로 시험하지 않았으므로 D가 약했던 원인으로 확정하지 않습니다. "
          "이 해석은 기록을 설명할 뿐이며, 이 진단을 이유로 설정이나 규칙을 바꾸거나 다시 실행하지 않았습니다. "
          "재구성 설정(급수 계통 매개변수, 부하 테이프)이 원실험과 달라 생긴 차이일 가능성이 있어 저자 검토가 필요합니다. "
          "운전별 값은 analysis/report_command_diagnostics.csv에 있습니다.",
          ]
    L += ["", "## 한계", "",
          "- 원실험의 부하 실현값, 일부 센서 매개변수, 원실험 당시 패치(파일럿·이코노마이저 누설)는 공개 자료에 없어 "
          "새 선택이나 공개 기본 설정으로 채웠습니다. 따라서 R2의 59.0분, 75.9분 같은 수치와 직접 비교할 수 없습니다. "
          "차이는 엔진 수정, 재구성 설정, 새 부하 실현값과 난수, 분석 정의 변경이 함께 작용한 결과로 보아야 합니다.",
          "- 블록이 개발 4개, 평가 8개로 적어 중앙값과 개수 비교의 불확실성이 큽니다. 통계 검정은 하지 않았습니다.",
          "- 부하 테이프는 무작위 보행이라 블록 안에서 평균이 기준 명령에서 벗어납니다. 0.50, 0.55는 밸브 명령 값이며 "
          "정격 부하 비율이 아닙니다.",
          "- 개발 결과는 설정이나 임계값 규칙을 바꾸는 데 쓰지 않았습니다. 불리한 결과 때문에 다시 돌린 운전은 없습니다.",
          "",
          "표: analysis/report_*.csv, 그림: analysis/fig_*.svg, 운전 기록: run_records.csv, run_manifest.json.", ""]
    return "\n".join(L)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--runs-root", type=Path, default=ROOT / "results_reconstructed")
    ap.add_argument("--plan", type=Path, default=None, help="default: the plan file named in run_manifest.json")
    ap.add_argument("--logs-dir", type=Path, default=None, help="directory holding the per-run logs (default: the run directory)")
    ap.add_argument("--out", type=Path, default=None, help="output directory (default: <run>/analysis); must be new or empty")
    a = ap.parse_args(argv)
    runs = a.runs_root / a.run_id
    manifest = json.loads((runs / "run_manifest.json").read_text(encoding="utf-8"))
    plan_path = a.plan or ROOT / manifest["plan_file"]
    logs_dir = a.logs_dir or runs
    out = a.out or runs / "analysis"
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"refusing to write into the non-empty directory {out}; choose a new --out")
    errs = verify_run_inputs(runs, logs_dir, plan_path)
    if errs:
        raise InputMismatch("analysis refused, inputs do not match the run record:\n  " + "\n  ".join(errs[:40]))
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    base = block_base(ROOT)
    out.mkdir(parents=True, exist_ok=True)
    eps = {e["episode"]: e for e in manifest["episodes"]}
    full_logs = {ep: fa.load_run_log(logs_dir / e["log_file"]) for ep, e in eps.items()}
    res = fa.analyse_logs(full_logs, eps, **plan_parameters(plan))
    fa.write_csv(out / "followup_blocks.csv", fa._uniform(res["blocks"]), lineterminator="\n")
    fa.write_csv(out / "followup_summary.csv", fa._uniform(res["summary"]), lineterminator="\n")
    fa.write_csv(out / "followup_normal_alarms.csv", fa._uniform(res["normals"]), lineterminator="\n")
    fa.write_csv(out / "followup_normal_summary.csv", fa._uniform(res["normal_summary"]), lineterminator="\n")
    fa.write_json(out / "followup_definitions.json", res["definitions"])
    if not (runs / "LOG_CHECKSUMS.csv").is_file():  # first analysis of a new run; never rewritten afterwards
        write_csv(runs / "LOG_CHECKSUMS.csv", log_checksums(logs_dir))
    outcomes = outcome_table(manifest["records"], base)
    det = detection_summary(res["blocks"], base)
    normal = normal_alarm_table(res["normals"])
    paired = paired_vs_c(res["blocks"], base)
    write_csv(out / "report_run_outcomes.csv", outcomes)
    write_csv(out / "report_detection_summary.csv", det)
    write_csv(out / "report_normal_alarms.csv", normal)
    write_csv(out / "report_paired_vs_C.csv", paired)
    write_csv(out / "report_per_block.csv", per_block_table(res["blocks"], base))
    diag = command_diagnostics(logs_dir, manifest, plan_parameters(plan), res["definitions"]["thresholds"])
    write_csv(out / "report_command_diagnostics.csv", diag)
    figure_delay_by_block(res["blocks"], base, out / "fig_delay_by_block")
    figure_paired(res["blocks"], out / "fig_paired_vs_C")
    (out / "SUMMARY_KO.md").write_text(summary_ko(a.run_id, manifest, outcomes, det, normal, paired, res["definitions"], diag),
                                       encoding="utf-8")
    print(json.dumps({"out": str(out), "end_class_counts": manifest["end_class_counts"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
