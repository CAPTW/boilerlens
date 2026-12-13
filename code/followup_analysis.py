"""Follow-up analysis definition for new runs (post-fix rerun), separate from the R2 path.

Label: "후속 실험 분석 정의" — a changed analysis definition, not a defect fix.
The R2 reproduction path (code/reproduce_analysis.py) is unchanged and keeps
its own first-alarm rule.  This module implements rules 1-8 of
rerun/RERUN_GUIDE_KO.md section 4 for logs written by code/rerun_runner.py.

Effective interval (every episode, computed BEFORE feature reconstruction):
  exposure end  earliest of: run end (last log row), first row in the
                process-protection trip state (label/safety_state == trip), first
                row outside the model domain (truth/state_feasible <= 0).
  same time     when ends coincide, protection_trip comes first, then
                domain_exit, then run_end.  A trip or domain exit on the last
                log row is therefore a trip/domain-exit end, not a run end.
  rows kept     a trip or domain-exit row and every later row are removed
                (that row is already in the post-boundary state), also when it
                is the last row; for a run end with neither, all rows are kept.
                Log truncation and block_outcome use the same rule
                (exposure_end / inside_interval).  An alarm or an event
                confirmation on a trip or domain-exit row is outside.  Features, the development-normal fit (sigmas and
                regression coefficients), threshold calibration, alarm streams,
                normal-run alarm counts and exposure, pre-onset alarm counts and
                the functional event are all computed on the kept rows only, so
                data after the boundary cannot change any of them.
  exposure_s    exposure end - monitoring start (0 when the boundary comes
                before the monitoring start).
  insufficient  a development normal run with fewer than MIN_DEV_FIT_ROWS
                available monitored rows (state or flow/command) after the cut
                stops the analysis (InsufficientDevelopmentData).

Per tube-leak block and per detector/policy:
  first alarm   first confirmed alarm at or after leak onset within the kept
                rows.  It is NOT limited by the functional event or any other
                future time.
  status        detected | not_detected (censored at run end) |
                censored_protection_trip | censored_domain_exit
  delay_s       first alarm - onset (detected only)
  lead_s        event start - first alarm (negative when the alarm comes after
                the event start), only when event_status = event_observed, i.e.
                the full dwell condition is confirmed within the kept rows.
                event_unconfirmed_at_exposure_end: the condition is active at
                the exposure end but its dwell is not complete (no lead);
                event_not_observed: no such condition in the kept rows (no lead).
                Detection delay does not depend on the event.
  at the alarm  truth/m_leak, truth/steam_flow, their ratio and
                truth/drum_pressure read from the log row at the alarm time
                (row times and alarm times are the same grid; no approximation)
Alarms before onset in a leak run are counted separately (pre_onset_alarms).
Normal runs: alarm counts per detector/policy, development and evaluation
reported separately, with monitoring exposure.

Detectors/policies (combination order is explicit):
  S   state score max(|e_l|/sigma_l, |e_p|/sigma_p) (120 s EWMA), own threshold, then persistence
  F   flow residual zF, own threshold, then persistence
  D   command residual zD, own threshold, then persistence
  P1  max(zF, zD) with the threshold of C, then persistence (= existing combined C)
  P2  zF and zD each with the threshold of C, each persisted, then OR (earliest)
  P3  zF with its own threshold and zD with its own threshold, each persisted, then OR
Thresholds: zero-alarm quantile calibration on development normal runs only.

Usage:
  python -B code/followup_analysis.py --runs rerun_outputs/dev/<run> --out rerun_outputs/dev/<run>/analysis
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (  # noqa: E402
    detect_functional_event,
    detect_sequential_alarms,
    extract_raw_trip_and_domain_exit,
    reconstruct_features_from_observations,
    write_csv,
    write_json,
)

DETECTORS = ("S", "F", "D", "C")
POLICIES = ("P1", "P2", "P3")
MIN_DEV_FIT_ROWS = 10
EVENT_LEVEL_CUTOFF_M = 0.75
EVENT_DWELL_S = 120.0


class InsufficientDevelopmentData(ValueError):
    """Development normal data inside the effective interval is too short to fit or calibrate."""


# Order used when two exposure ends fall on the same time.  A trip or domain
# exit at the last log time still ends the interval *before* that row (the row
# is already in the post-boundary state); run_end wins only when no trip or
# domain exit happens at or before the last row.
_END_PRIORITY = {"protection_trip": 0, "domain_exit": 1, "run_end": 2}
_TIME_EPS = 1e-9


def exposure_end(run_end_s: float, trip_s: float | None, domain_exit_s: float | None) -> tuple[str, float]:
    """(reason, time) of the exposure end.  Earliest time wins; on equal times
    protection_trip, then domain_exit, then run_end (see _END_PRIORITY)."""
    ends = [("run_end", float(run_end_s))]
    if trip_s is not None:
        ends.append(("protection_trip", float(trip_s)))
    if domain_exit_s is not None:
        ends.append(("domain_exit", float(domain_exit_s)))
    t_min = min(x[1] for x in ends)
    tied = [x for x in ends if x[1] <= t_min + _TIME_EPS]
    return min(tied, key=lambda x: _END_PRIORITY[x[0]])


def inside_interval(x: float, reason: str, end_s: float) -> bool:
    """Boundary rule shared by log truncation and block_outcome: the run_end row
    is inside; a trip or domain-exit row is outside."""
    return x <= end_s + _TIME_EPS if reason == "run_end" else x < end_s - _TIME_EPS


def exposure_bounds(log: Mapping[str, np.ndarray], start_s: float) -> dict[str, Any]:
    """Effective interval of one episode, from the full log, before any feature is computed.

    Returns the exposure end, its reason, the number of rows kept and the
    sources.  Rows kept are exactly the rows with inside_interval() true: rows
    before a trip/domain-exit row, or all rows when the run ends with neither
    (a trip or domain exit on the last row excludes that row).
    """
    t = np.asarray(log["time"], dtype=float)
    trip_t, dom_t, src = extract_raw_trip_and_domain_exit(log, t, {})
    reason, end = exposure_end(float(t[-1]), trip_t, dom_t)
    n_keep = int(np.count_nonzero([inside_interval(float(x), reason, end) for x in t]))
    return {"exposure_end_s": end, "exposure_end_reason": reason, "n_rows_kept": n_keep,
            "n_rows_total": int(len(t)), "trip_s": trip_t, "domain_exit_s": dom_t,
            "exposure_s": max(0.0, end - start_s), **src}


def truncate_log(log: Mapping[str, np.ndarray], n_keep: int) -> dict[str, np.ndarray]:
    return {k: (v[:n_keep] if isinstance(v, np.ndarray) and v.ndim >= 1 and len(v) == len(log["time"]) else v)
            for k, v in log.items()}


def functional_event(log: Mapping[str, np.ndarray]) -> tuple[str, float | None, float | None]:
    """Functional event on the kept rows: (status, start, confirmation)."""
    t = np.asarray(log["time"], dtype=float)
    if t.size == 0:
        return "event_not_observed", None, None
    ev_start, ev_conf = detect_functional_event(t, log["meta/fw_cmd"], log["truth/drum_level"],
                                                level_cutoff=EVENT_LEVEL_CUTOFF_M, dwell_s=EVENT_DWELL_S)
    if ev_start is not None:
        return "event_observed", ev_start, ev_conf
    cond = (np.asarray(log["meta/fw_cmd"], dtype=float) >= 0.95) & (np.asarray(log["truth/drum_level"], dtype=float) <= EVENT_LEVEL_CUTOFF_M)
    if cond[-1]:
        a = len(cond) - 1
        while a > 0 and cond[a - 1]:
            a -= 1
        return "event_unconfirmed_at_exposure_end", float(t[a]), None
    return "event_not_observed", None, None


def load_run_log(path: Path) -> dict[str, np.ndarray]:
    """Read a run log (parquet) into column arrays; string columns stay object arrays."""
    import pandas as pd

    df = pd.read_parquet(path)
    out: dict[str, np.ndarray] = {}
    for c in df.columns:
        col = df[c]
        if col.dtype == object:
            out[c] = col.to_numpy()
        else:
            out[c] = col.to_numpy(dtype=float) if col.dtype != bool else col.to_numpy()
    return out


def calibrate(traces: Mapping[str, Mapping[str, np.ndarray]], dev_normals: Sequence[str], *, start_s: float,
              persist_s: float, cooldown_s: float,
              quantiles: Sequence[float] = (0.99, 0.995, 0.999, 0.9995, 1.0)) -> dict[str, float]:
    keys = {"S": ("state_score", "available_state"), "F": ("flow_z", "available_flow_command"),
            "D": ("command_z", "available_flow_command"), "C": ("combined_score", "available_flow_command")}
    th: dict[str, float] = {}
    for det, (k, av) in keys.items():
        vals = np.concatenate([traces[e][k][(traces[e]["time"] >= start_s) & traces[e][av] & np.isfinite(traces[e][k])]
                               for e in dev_normals])
        if vals.size == 0:
            raise ValueError(f"detector {det}: no available development-normal monitoring rows")
        for q in quantiles:
            cand = float(np.quantile(vals, q, method="linear"))
            n = sum(len(detect_sequential_alarms(traces[e]["time"], traces[e][k], traces[e][av], cand, start_s=start_s,
                                                 persist_s=persist_s, cooldown_s=cooldown_s)) for e in dev_normals)
            if n == 0:
                th[det] = cand
                break
        if det not in th:
            raise ValueError(f"detector {det}: no zero-alarm threshold among {list(quantiles)}")
    return th


def alarm_streams(tr: Mapping[str, np.ndarray], th: Mapping[str, float], *, start_s: float, persist_s: float,
                  cooldown_s: float) -> dict[str, list[float]]:
    t = tr["time"]
    kw = dict(start_s=start_s, persist_s=persist_s, cooldown_s=cooldown_s)
    st, fc = tr["available_state"], tr["available_flow_command"]
    s = {
        "S": detect_sequential_alarms(t, tr["state_score"], st, th["S"], **kw),
        "F": detect_sequential_alarms(t, tr["flow_z"], fc, th["F"], **kw),
        "D": detect_sequential_alarms(t, tr["command_z"], fc, th["D"], **kw),
        "C": detect_sequential_alarms(t, tr["combined_score"], fc, th["C"], **kw),
    }
    s["P1"] = list(s["C"])
    f_c = detect_sequential_alarms(t, tr["flow_z"], fc, th["C"], **kw)
    d_c = detect_sequential_alarms(t, tr["command_z"], fc, th["C"], **kw)
    s["P2"] = sorted(f_c + d_c)  # branch alarms merged; only the first is used (no OR cooldown defined)
    s["P3"] = sorted(s["F"] + s["D"])
    s["_P2_branches"] = {"F@theta_C": f_c, "D@theta_C": d_c}  # type: ignore[assignment]
    return s


def _row_at(log: Mapping[str, np.ndarray], t_alarm: float) -> int:
    t = np.asarray(log["time"], dtype=float)
    i = int(np.argmin(np.abs(t - t_alarm)))
    if abs(t[i] - t_alarm) > 1e-6:
        raise ValueError(f"alarm time {t_alarm} is not a log row time")
    return i


def block_outcome(*, alarms: Sequence[float], onset_s: float, start_s: float, run_end_s: float,
                  trip_s: float | None, domain_exit_s: float | None, event_start_s: float | None,
                  event_confirm_s: float | None, event_status: str | None = None) -> dict[str, Any]:
    """Classify one leak run for one detector/policy (rules 1-6).

    Boundary rule (same as exposure_bounds, via exposure_end/inside_interval):
    an alarm at a trip or domain-exit time is outside the interval (that row is
    already in the post-boundary state), also when that time is the run end;
    an alarm at the run end is inside only when no trip or domain exit falls on
    it.  The functional event counts (and lead is computed) only when
    event_status is event_observed and its confirmation lies inside the
    interval.
    """
    end_reason, end_s = exposure_end(run_end_s, trip_s, domain_exit_s)

    def inside(x: float) -> bool:
        return inside_interval(x, end_reason, end_s)

    post = [a for a in alarms if a >= onset_s - 1e-9 and inside(a)]
    pre = [a for a in alarms if a < onset_s - 1e-9 and a >= start_s - 1e-9 and inside(a)]
    if event_status is None:
        event_status = "event_observed" if event_start_s is not None else "event_not_observed"
    if event_status == "event_observed" and (event_confirm_s is None or not inside(float(event_confirm_s))):
        event_status = "event_unconfirmed_at_exposure_end" if event_start_s is not None and inside(float(event_start_s)) else "event_not_observed"
    out: dict[str, Any] = {
        "onset_s": onset_s, "exposure_start_s": start_s, "exposure_end_s": end_s,
        "exposure_end_reason": end_reason, "pre_onset_alarms": len(pre),
        "event_start_s": event_start_s, "event_confirm_s": event_confirm_s if event_status == "event_observed" else None,
        "event_status": event_status,
        "first_alarm_s": None, "delay_s": None, "lead_s": None,
    }
    if post:
        a = float(post[0])
        out.update(status="detected", first_alarm_s=a, delay_s=a - onset_s,
                   censor_s=None, censor_reason=None)
        if event_status == "event_observed":
            out["lead_s"] = float(event_start_s) - a
    elif end_reason == "run_end":
        out.update(status="not_detected", censor_s=end_s, censor_reason="no alarm before run end")
    else:
        out.update(status=f"censored_{end_reason}", censor_s=end_s,
                   censor_reason=f"{end_reason.replace('_', ' ')} before any post-onset alarm")
    return out


def analyse(runs_dir: Path, *, start_s: float, window_s: float, persist_s: float, cooldown_s: float) -> dict[str, Any]:
    manifest = json.loads((runs_dir / "run_manifest.json").read_text(encoding="utf-8"))
    eps = {e["episode"]: e for e in manifest["episodes"]}
    full_logs = {ep: load_run_log(runs_dir / e["log_file"]) for ep, e in eps.items()}
    return analyse_logs(full_logs, eps, start_s=start_s, window_s=window_s, persist_s=persist_s, cooldown_s=cooldown_s)


def _empty_trace(log: Mapping[str, np.ndarray]) -> dict[str, np.ndarray]:
    n = len(log["time"])
    nan = np.full(n, np.nan)
    off = np.zeros(n, dtype=bool)
    return {"time": np.asarray(log["time"], dtype=float), "state_score": nan, "flow_z": nan, "command_z": nan,
            "combined_score": nan, "available_state": off, "available_flow_command": off}


def analyse_logs(full_logs: Mapping[str, Mapping[str, np.ndarray]], eps: Mapping[str, Mapping[str, Any]], *,
                 start_s: float, window_s: float, persist_s: float, cooldown_s: float) -> dict[str, Any]:
    """Analysis on in-memory logs (``eps``: episode -> block, split, condition, onset_s)."""
    bounds = {ep: exposure_bounds(full_logs[ep], start_s) for ep in eps}
    logs = {ep: truncate_log(full_logs[ep], bounds[ep]["n_rows_kept"]) for ep in eps}
    dev_normals = [ep for ep, e in eps.items() if e["split"] == "development" and e["condition"] == "normal"]
    if not dev_normals:
        raise InsufficientDevelopmentData("no development normal run: thresholds cannot be calibrated")
    for ep in dev_normals:
        if bounds[ep]["n_rows_kept"] < 2 or bounds[ep]["exposure_s"] <= 0.0:
            raise InsufficientDevelopmentData(
                f"{ep}: effective interval ends at {bounds[ep]['exposure_end_s']} s "
                f"({bounds[ep]['exposure_end_reason']}), before the monitoring start {start_s} s")
    dev_blocks = sorted({eps[ep]["block"] for ep in dev_normals})
    usable = [ep for ep in eps if bounds[ep]["n_rows_kept"] >= 2]
    rec = reconstruct_features_from_observations(logs, usable, dev_blocks=dev_blocks, window_s=window_s,
                                                 start_s=start_s, require_conditioned=True)
    traces = dict(rec["traces"])
    for ep in eps:
        if ep not in traces:
            traces[ep] = _empty_trace(logs[ep])
    for ep in dev_normals:
        tr = traces[ep]
        mon = tr["time"] >= start_s
        n_state = int(np.count_nonzero(mon & tr["available_state"]))
        n_fc = int(np.count_nonzero(mon & tr["available_flow_command"]))
        if min(n_state, n_fc) < MIN_DEV_FIT_ROWS:
            raise InsufficientDevelopmentData(
                f"{ep}: {n_state} state rows and {n_fc} flow/command rows available inside the effective "
                f"interval (minimum {MIN_DEV_FIT_ROWS}); fit and thresholds not computed")
    th = calibrate(traces, dev_normals, start_s=start_s, persist_s=persist_s, cooldown_s=cooldown_s)
    blocks: list[dict[str, Any]] = []
    normals: list[dict[str, Any]] = []
    for ep, e in sorted(eps.items()):
        log, tr, bd = logs[ep], traces[ep], bounds[ep]
        streams = alarm_streams(tr, th, start_s=start_s, persist_s=persist_s, cooldown_s=cooldown_s)
        if e["condition"] == "normal":
            exposure = bd["exposure_s"]
            for name in DETECTORS + POLICIES:
                normals.append({"episode": ep, "block": e["block"], "split": e["split"], "detector_or_policy": name,
                                "alarm_count": len(streams[name]) if name not in ("P2", "P3") else None,
                                "first_alarm_exists": bool(streams[name]),
                                "monitoring_exposure_s": exposure,
                                "exposure_end_s": bd["exposure_end_s"], "exposure_end_reason": bd["exposure_end_reason"],
                                "note": "" if name not in ("P2", "P3") else "OR-policy repeat count/cooldown not defined; existence only"})
            continue
        ev_status, ev_start, ev_conf = functional_event(log)
        run_end = float(np.asarray(full_logs[ep]["time"], dtype=float)[-1])
        for name in DETECTORS + POLICIES:
            o = block_outcome(alarms=streams[name], onset_s=float(e["onset_s"]), start_s=start_s, run_end_s=run_end,
                              trip_s=bd["trip_s"], domain_exit_s=bd["domain_exit_s"], event_start_s=ev_start,
                              event_confirm_s=ev_conf, event_status=ev_status)
            row = {"block": e["block"], "split": e["split"], "episode": ep, "detector_or_policy": name, **o,
                   "trip_source": bd["trip_source"], "domain_exit_source": bd["domain_exit_source"]}
            if o["first_alarm_s"] is not None:
                i = _row_at(log, o["first_alarm_s"])
                leak = float(log["truth/m_leak"][i])
                steam = float(log["truth/steam_flow"][i])
                row.update(leak_flow_at_alarm_kg_s=leak, steam_flow_at_alarm_kg_s=steam,
                           leak_to_steam_ratio_at_alarm=(leak / steam) if steam > 0 else None,
                           drum_pressure_at_alarm_bar=float(log["truth/drum_pressure"][i]),
                           at_alarm_source="truth/m_leak, truth/steam_flow, truth/drum_pressure at the alarm row")
            if name == "P2":
                b = streams["_P2_branches"]
                fa = o["first_alarm_s"]
                row["P2_first_branch"] = (None if fa is None else
                                          "+".join(k for k, v in b.items() if any(abs(x - fa) < 1e-9 for x in v)))
            blocks.append(row)
    summary = summarise(blocks)
    normal_summary = []
    for split in ("development", "evaluation"):
        for name in DETECTORS + POLICIES:
            rows = [r for r in normals if r["split"] == split and r["detector_or_policy"] == name]
            if not rows:
                continue
            counts = [r["alarm_count"] for r in rows]
            normal_summary.append({"split": split, "detector_or_policy": name, "n_runs": len(rows),
                                   "alarm_count": None if any(c is None for c in counts) else int(sum(counts)),
                                   "runs_with_alarm": sum(1 for r in rows if r["first_alarm_exists"]),
                                   "monitoring_exposure_s": sum(r["monitoring_exposure_s"] for r in rows)})
    definitions = {
        "label": "후속 실험 분석 정의 (changed analysis definition for new runs; not the R2 rule)",
        "parameters": {"monitoring_start_s": start_s, "window_s": window_s, "persistence_s": persist_s, "renotify_s": cooldown_s},
        "thresholds": th,
        "calibration": f"zero-alarm quantile on development normal runs {dev_normals}",
        "policies": {"P1": "max(zF,zD) > theta_C, then persistence", "P2": "zF > theta_C and zD > theta_C, each persisted, then OR",
                     "P3": "zF > theta_F and zD > theta_D, each persisted, then OR"},
        "observation_source": "conditioned monitor inputs meta/obs_held_* with meta/obs_available_* (raw fallback refused)",
        "units": {"delay_s": "s", "lead_s": "s (event start - alarm; negative = after event start)",
                  "leak_flow_at_alarm_kg_s": "kg/s (truth/m_leak)", "steam_flow_at_alarm_kg_s": "kg/s (truth/steam_flow)"},
        "fit_params": rec["fit_params"],
        "fit_sample_n": rec["fit_sample_n"],
        "state_fit_sample_n": rec["state_fit_sample_n"],
        "effective_interval": {
            "rule": ("exposure end = earliest of run end, first protection-trip row, first domain-exit row; "
                     "the trip/domain-exit row and later rows are removed before feature reconstruction, "
                     "fitting, calibration, alarm counting and event detection; run end keeps every row"),
            "min_dev_fit_rows": MIN_DEV_FIT_ROWS,
            "per_episode": {ep: {k: bounds[ep][k] for k in ("exposure_end_s", "exposure_end_reason", "n_rows_kept",
                                                            "n_rows_total", "exposure_s")} for ep in sorted(eps)},
        },
        "functional_event": {"rule": f"meta/fw_cmd >= 0.95 and truth/drum_level <= {EVENT_LEVEL_CUTOFF_M} m for "
                                     f"{EVENT_DWELL_S} s, confirmed inside the effective interval"},
    }
    return {"blocks": blocks, "summary": summary, "normals": normals, "normal_summary": normal_summary, "definitions": definitions}


def summarise(blocks: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for name in DETECTORS + POLICIES:
        for split in sorted({r["split"] for r in blocks}):
            rows = [r for r in blocks if r["detector_or_policy"] == name and r["split"] == split]
            if not rows:
                continue
            det = [float(r["delay_s"]) for r in rows if r["status"] == "detected"]
            cens: dict[str, int] = {}
            for r in rows:
                if r["status"] != "detected":
                    cens[r["status"]] = cens.get(r["status"], 0) + 1
            out.append({
                "split": split, "detector_or_policy": name, "n_blocks": len(rows), "n_detected": len(det),
                "n_not_detected": cens.get("not_detected", 0),
                "n_censored_protection_trip": cens.get("censored_protection_trip", 0),
                "n_censored_domain_exit": cens.get("censored_domain_exit", 0),
                "delay_median_s_detected_only": statistics.median(det) if det else None,
                "delay_min_s_detected_only": min(det) if det else None,
                "delay_max_s_detected_only": max(det) if det else None,
                "note": "delay statistics cover detected blocks only; see counts for the rest",
            })
    return out


def _uniform(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Same columns on every row; undefined values are written as the text NA."""
    keys: list[str] = []
    for r in rows:
        for k in r:
            if k not in keys:
                keys.append(k)
    return [{k: ("NA" if r.get(k) is None else r.get(k)) for k in keys} for r in rows]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--runs", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--start-s", type=float, default=1200.0)
    ap.add_argument("--window-s", type=float, default=600.0)
    ap.add_argument("--persist-s", type=float, default=600.0)
    ap.add_argument("--renotify-s", type=float, default=1800.0)
    a = ap.parse_args()
    res = analyse(a.runs, start_s=a.start_s, window_s=a.window_s, persist_s=a.persist_s, cooldown_s=a.renotify_s)
    a.out.mkdir(parents=True, exist_ok=True)
    write_csv(a.out / "followup_blocks.csv", _uniform(res["blocks"]), lineterminator="\n")
    write_csv(a.out / "followup_summary.csv", _uniform(res["summary"]), lineterminator="\n")
    write_csv(a.out / "followup_normal_alarms.csv", _uniform(res["normals"]), lineterminator="\n")
    write_csv(a.out / "followup_normal_summary.csv", _uniform(res["normal_summary"]), lineterminator="\n")
    write_json(a.out / "followup_definitions.json", res["definitions"])
    print(json.dumps(res["summary"], indent=1, ensure_ascii=False, default=str)[:3000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
