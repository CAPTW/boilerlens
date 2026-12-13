"""Development check (4th review, item 1): a trip or domain exit on the last log row.

Builds the review's counterexample from synthetic run logs (2 s rows, last row
1,200 s, leak onset 150 s, functional-event condition from 1,080 s, so its
120 s dwell ends exactly on the last row) and reports, for the code tree given
by --code, what code/followup_analysis.py does when the first trip or domain
exit is also on the last row:

  interval   exposure end, its reason and the rows kept
  event      functional-event status, confirmation time and lead per detector
  alarm      block_outcome() for an alarm at the same time as the trip/exit
  dev fit    whether changing only the last (trip) row of a development normal
             run changes the fit or the thresholds

Synthetic data only; not a study result.

Usage: python -B code/dev_checks/repro_review4_tie.py --code <repo>/code [--json out.json]
"""
from __future__ import annotations

import argparse
import importlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from test_followup_analysis import EPS, KW, _syn_log  # noqa: E402  (synthetic generator)


def _logs(**over):
    logs = {"D1_normal": _syn_log(1, dom_at=200.0), "D2_normal": _syn_log(2), "E1_normal": _syn_log(3),
            "E1_tube_leak": _syn_log(4, leak_from=150.0, dom_at=280.0)}
    logs.update(over)
    return logs


def _last_row_changed(log):
    out = {k: (v.copy() if isinstance(v, np.ndarray) else v) for k, v in log.items()}
    out["meta/fw_cmd"][-1] += 0.5
    for key in ("meta/obs_held_drum_level", "truth/drum_level", "meta/obs_held_feedwater_flow"):
        out[key][-1] -= 0.2
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", type=Path, required=True, help="code/ directory of the tree to test")
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    sys.path.insert(0, str(args.code.resolve()))
    for m in ("followup_analysis", "_common"):
        sys.modules.pop(m, None)
    fa = importlib.import_module("followup_analysis")
    out: dict = {"code": str(args.code.resolve())}
    for name, kw in (("trip_on_last_row", {"trip_at": 1200.0}), ("domain_exit_on_last_row", {"dom_at": 1200.0})):
        leak = _syn_log(4, leak_from=150.0, event_from=1080.0, **kw)
        b = fa.exposure_bounds(leak, KW["start_s"])
        res = fa.analyse_logs(_logs(E1_tube_leak=leak), EPS, **KW)
        out[name] = {
            "interval": {k: b[k] for k in ("exposure_end_s", "exposure_end_reason", "n_rows_kept", "n_rows_total")},
            "blocks": {r["detector_or_policy"]: {k: r[k] for k in ("status", "first_alarm_s", "delay_s", "event_status",
                                                                   "event_confirm_s", "lead_s", "exposure_end_reason")}
                       for r in res["blocks"]},
        }
    alarm = {}
    for kw in ({"trip_s": 1200.0}, {"domain_exit_s": 1200.0}):
        base = dict(alarms=[1200.0], onset_s=150.0, start_s=60.0, run_end_s=1200.0, trip_s=None, domain_exit_s=None,
                    event_start_s=None, event_confirm_s=None)
        base.update(kw)
        o = fa.block_outcome(**base)
        alarm[next(iter(kw))] = {k: o[k] for k in ("status", "first_alarm_s", "exposure_end_reason")}
    out["alarm_at_trip_or_exit_time"] = alarm
    trip = _syn_log(2, trip_at=1200.0)
    a = fa.analyse_logs(_logs(D2_normal=trip), EPS, **KW)
    b2 = fa.analyse_logs(_logs(D2_normal=_last_row_changed(trip)), EPS, **KW)
    out["dev_normal_last_trip_row_changed"] = {
        "fit_params_same": a["definitions"]["fit_params"] == b2["definitions"]["fit_params"],
        "thresholds_same": a["definitions"]["thresholds"] == b2["definitions"]["thresholds"],
        "thresholds_before": a["definitions"]["thresholds"], "thresholds_after": b2["definitions"]["thresholds"],
    }
    text = json.dumps(out, indent=1, default=str)
    if args.json:
        args.json.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
