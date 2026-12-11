"""Development check (3rd review, item 2): the effective interval in the follow-up analysis.

Writes small synthetic run logs (2 s rows, conditioned columns present) to a
temporary directory with a run_manifest.json, runs
code/followup_analysis.py:analyse() of the code tree given by --code, and
reports the three counterexamples of the review:

  A  the development normal run leaves the model domain at 200 s; only its
     commands after 400 s are changed.  Do sigma_D, the thresholds and the
     evaluation outcomes change?
  B  an evaluation normal run trips at 200 s (monitoring from 60 s, log to
     1,200 s) and its level drops after the trip.  Exposure and alarm count?
  C  a leak run leaves the domain at 280 s; the functional-event condition
     starts at 300 s.  Event status and lead?

Synthetic data only; not a study result.

Usage: python -B code/dev_checks/repro_review3_interval.py --code <repo>/code [--json out.json]
"""
from __future__ import annotations

import argparse
import importlib
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from test_followup_analysis import EPS, KW, _after, _syn_log  # noqa: E402  (synthetic generator)


def _write(td: Path, logs: dict) -> None:
    import pandas as pd

    eps = []
    for ep, log in logs.items():
        pd.DataFrame(log).to_parquet(td / f"{ep}.parquet", index=False)
        eps.append({"episode": ep, "log_file": f"{ep}.parquet", **EPS[ep]})
    (td / "run_manifest.json").write_text(json.dumps({"episodes": eps}), encoding="utf-8")


def run(fa, logs: dict) -> dict:
    with tempfile.TemporaryDirectory() as td:
        _write(Path(td), logs)
        return fa.analyse(Path(td), **KW)


def base_logs() -> dict:
    return {"D1_normal": _syn_log(1, dom_at=200.0), "D2_normal": _syn_log(2), "E1_normal": _syn_log(3),
            "E1_tube_leak": _syn_log(4, leak_from=150.0, dom_at=280.0)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", type=Path, required=True, help="code/ directory of the tree to test")
    ap.add_argument("--json", type=Path)
    args = ap.parse_args()
    sys.path.insert(0, str(args.code.resolve()))
    for m in ("followup_analysis", "_common"):
        sys.modules.pop(m, None)
    fa = importlib.import_module("followup_analysis")

    a0 = run(fa, base_logs())
    logs = base_logs()
    logs["D1_normal"] = _after(logs["D1_normal"], 400.0, fw_shift=0.3)
    a1 = run(fa, logs)
    first = lambda res, name: [(r["status"], r["first_alarm_s"]) for r in res["blocks"] if r["detector_or_policy"] == name][0]  # noqa: E731
    out = {"label": "synthetic development check, not a study result", "code": str(args.code)}
    out["A_dev_domain_exit_then_later_command_change"] = {
        "sigma_D": [a0["definitions"]["fit_params"]["sigma_D"], a1["definitions"]["fit_params"]["sigma_D"]],
        "thresholds_equal": a0["definitions"]["thresholds"] == a1["definitions"]["thresholds"],
        "theta_D": [a0["definitions"]["thresholds"]["D"], a1["definitions"]["thresholds"]["D"]],
        "eval_leak_outcomes_equal": a0["blocks"] == a1["blocks"],
        "eval_leak_D": [first(a0, "D"), first(a1, "D")],
    }
    logs = base_logs()
    logs["E1_normal"] = _after(_syn_log(3, trip_at=200.0), 200.0, level_shift=-0.3)
    b = run(fa, logs)
    logs["E1_normal"] = _syn_log(3, trip_at=200.0)
    b0 = run(fa, logs)
    s = lambda res: [r for r in res["normals"] if r["episode"] == "E1_normal" and r["detector_or_policy"] == "S"][0]  # noqa: E731
    out["B_normal_trip_200_log_1200"] = {
        "monitoring_exposure_s": s(b)["monitoring_exposure_s"],
        "S_alarm_count_with_post_trip_level_drop": s(b)["alarm_count"],
        "S_alarm_count_without_post_trip_change": s(b0)["alarm_count"],
    }
    logs = base_logs()
    logs["E1_tube_leak"] = _syn_log(4, leak_from=150.0, dom_at=280.0, event_from=300.0)
    c = run(fa, logs)
    out["C_event_after_domain_exit"] = [
        {k: r.get(k) for k in ("detector_or_policy", "status", "first_alarm_s", "delay_s", "exposure_end_s",
                               "event_status", "event_start_s", "event_confirm_s", "lead_s")}
        for r in c["blocks"] if r["detector_or_policy"] in ("F", "D")]
    txt = json.dumps(out, indent=2, default=str)
    print(txt)
    if args.json:
        args.json.write_text(txt + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
