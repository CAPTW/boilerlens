"""Fix-candidate tests added after the third review (candidate 7fde337).

Item 1: leak progression thresholds must not act on commands in study reruns
(safety.fault_progress_actuation = False); the existing ProcessSafetyMonitor
protection (process, controller-state and sensor-state) stays in force.  Short development runs (16 s at dt = 2 s); not study runs.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

_CFG = Path(__file__).resolve().parents[1] / "configs" / "ab4_marine_aux.yaml"


def _leak_cfg(*, progress_actuation: bool | None) -> dict:
    cfg = yaml.safe_load(_CFG.read_text(encoding="utf-8"))
    cfg["sim"].update(dt=2.0, horizon_s=16.0, seed=7)
    cfg["sim"].setdefault("timebase", {}).update(controller_dt_s=2.0, sensor_dt_s=2.0, logger_dt_s=2.0)
    cfg["fault_instances"] = [{
        "name": "tube_leak", "type": "tube_leak", "onset_s": 2.0, "duration_s": 4.0,
        "k_leak_kg_s_per_sqrtbar": 1e-6, "severity": {"kind": "linear", "min": 0.0, "max": 1.0},
    }]
    if progress_actuation is not None:
        cfg["safety"]["fault_progress_actuation"] = progress_actuation
    cfg["validation"] = {"schema_strict": True}
    return cfg


def _run(cfg: dict) -> list[dict]:
    pytest.importorskip("iapws")
    from boiler_pdm_sim.simulator import Simulator

    return Simulator(seed=7).run(cfg)


def _events(rows: list[dict]) -> list[str]:
    return [e for r in rows for e in r["label/event_log_latest"]]


def test_default_engine_keeps_original_progress_actuation():
    # Original behaviour is unchanged for configurations that do not opt out.
    rows = _run(_leak_cfg(progress_actuation=None))
    by_t = {round(r["time"], 1): r for r in rows}
    assert by_t[6.0]["label/trip_faults"] == ["tube_leak"]
    assert by_t[6.0]["meta/fuel_cmd"] == 0.0
    assert "tube_leak_trip_t=6.0" in _events(rows)
    assert "meta/fault_progress_actuation" not in rows[0]


def test_progress_complete_without_process_limit_does_not_trip():
    rows = _run(_leak_cfg(progress_actuation=False))
    assert all(r["label/safety_state"] == "safe" for r in rows)
    assert all("tube_leak" not in r["label/trip_faults"] and "tube_leak" not in r["label/alarm_faults"] for r in rows)
    by_t = {round(r["time"], 1): r for r in rows}
    for t in (6.0, 8.0, 16.0):  # progression complete at 6 s
        assert by_t[t]["meta/fuel_cmd"] > 0.0
        assert by_t[t]["meta/steam_demand_cmd"] > 0.0
    ev = _events(rows)
    assert "tube_leak_progress_trip_t=6.0" in ev and "tube_leak_progress_alarm_t=6.0" in ev
    assert not any(e.startswith("tube_leak_trip_t=") or e.startswith("safety_trip_enter") for e in ev)
    assert by_t[16.0]["meta/fault_progress_actuation"] == 0.0
    assert by_t[16.0]["meta/fault_progress_trip_count"] == 1.0
    assert by_t[4.0]["meta/fault_progress_trip_count"] == 0.0


def test_process_protection_still_trips_when_progress_actuation_is_off():
    cfg = _leak_cfg(progress_actuation=False)
    cfg["safety"]["process"]["alarm"]["pressure_H"] = 4.5
    cfg["safety"]["process"]["trip"]["pressure_H"] = 5.0  # below the operating pressure (~7 bar)
    rows = _run(cfg)
    by_t = {round(r["time"], 1): r for r in rows}
    assert by_t[0.0]["label/safety_state"] == "trip"
    assert by_t[0.0]["label/trip_faults"] == ["pressure_H"]
    assert all(r["meta/fuel_cmd"] == 0.0 and r["meta/fw_cmd"] == 0.0 for r in rows)
    assert "pressure_H_trip_t=0.0" in _events(rows)
    assert "tube_leak" not in by_t[16.0]["label/trip_faults"]
