"""Fix-candidate tests added after the independent review of candidate 60c7b15.

Short development checks only (sensor/conditioner units, controller units and
20-40 s simulator runs at dt = 2 s); they are not study runs.
"""

from __future__ import annotations

import math
from copy import deepcopy
from pathlib import Path

import numpy as np
import pytest
import yaml

from boiler_pdm_sim.control.loops import BoilerControl
from boiler_pdm_sim.sensors.conditioner import ObservationConditioner
from boiler_pdm_sim.sensors.sensor_model import SensorModel

_CFG = Path(__file__).resolve().parents[1] / "configs" / "ab4_marine_aux.yaml"
TRUTH = {"drum_level": 0.85, "drum_pressure": 7.0, "feedwater_flow": 1.3, "steam_flow": 1.3}


def _public_cfg() -> dict:
    return yaml.safe_load(_CFG.read_text(encoding="utf-8"))


def _dp_level_cfg(period: float) -> dict:
    lvl = deepcopy(_public_cfg()["sensors"]["drum_level"])
    lvl.update(sample_period_s=period, noise_std=0.0, drift_per_hour=0.0, dropout_p=0.0, tau_s=0.0)
    return lvl


def _run_sensor_conditioner(period: float, dropout_window: tuple[float, float] | None, t_end: float, call_dt: float = 2.0):
    sm = SensorModel({"drum_level": _dp_level_cfg(period)}, np.random.default_rng(1))
    cond = ObservationConditioner(channels=("drum_level",), max_hold_s=10.0)
    trace = []
    t = 0.0
    while t <= t_end + 1e-9:
        params = None
        if dropout_window is not None and dropout_window[0] <= t < dropout_window[1]:
            params = {"sensors": {"drum_level": {"dropout_p": 1.0}}}
        obs = sm.observe(t, TRUTH, params)
        out = cond.condition(t, obs, sm.last_quality_flags(), sm.last_sample_info())
        rec = cond.record()["drum_level"]
        trace.append((t, out["drum_level"], rec["status"], rec["last_valid_t"], rec["sample_t"]))
        t += call_dt
    return trace


# --- stale re-delivery and the hold timer (review item 3) -------------------

def test_redelivered_stale_sample_does_not_refresh_hold_timer():
    # sensor period 4 s, call period 2 s, every real sample from 4 s dropped
    trace = _run_sensor_conditioner(4.0, (4.0, 1e9), 32.0)
    status = {t: st for t, _, st, _, _ in trace}
    last_valid = {t: lv for t, _, _, lv, _ in trace}
    assert all(last_valid[t] == 0.0 for t in status)  # only the 0 s sample was valid
    assert all(status[t] != "unavailable" for t in status if t <= 10.0)
    assert all(status[t] == "unavailable" for t in status if t >= 12.0)
    assert status[32.0] == "unavailable"


def test_same_period_sampling_stays_valid_with_zero_sample_age():
    trace = _run_sensor_conditioner(2.0, None, 40.0)
    for t, val, st, lv, st_t in trace:
        assert st == "valid" and lv == t and st_t == t and val == pytest.approx(0.85, abs=1e-6)


def test_slower_sensor_without_dropout_stays_valid():
    trace = _run_sensor_conditioner(4.0, None, 40.0)
    for t, val, st, lv, _ in trace:
        assert st == "valid"
        assert t - lv in (0.0, 2.0)  # age grows between sample instants, never beyond the period


def test_recovery_after_dropout_restarts_from_the_new_sample():
    trace = _run_sensor_conditioner(4.0, (4.0, 24.0), 40.0)
    status = {t: st for t, _, st, _, _ in trace}
    last_valid = {t: lv for t, _, _, lv, _ in trace}
    assert status[12.0] == "unavailable" and status[20.0] == "unavailable"
    assert status[24.0] == "valid" and last_valid[24.0] == 24.0
    assert status[26.0] == "valid" and last_valid[26.0] == 24.0  # re-delivery keeps the 24 s sample age


def test_finite_bad_quality_value_is_never_accepted():
    cond = ObservationConditioner(channels=("drum_level",), max_hold_s=10.0)
    cond.condition(0.0, {"drum_level": 0.85}, {"drum_level": "good"}, {"drum_level": {"sample_t": 0.0, "fresh": True}})
    for k in range(1, 8):
        t = 2.0 * k
        out = cond.condition(t, {"drum_level": 1.5}, {"drum_level": "bad"}, {"drum_level": {"sample_t": t, "fresh": True}})
        if t <= 10.0:
            assert out["drum_level"] == 0.85 and cond.status["drum_level"] == "held"
        else:
            assert math.isnan(out["drum_level"]) and cond.status["drum_level"] == "unavailable"


# --- cascade transfer boundaries (review item 4) -----------------------------

def _transfer_controller():
    cfg = _public_cfg()["control"]
    cfg["mode"] = "cascade"
    cfg["mode_schedule"] = [{"start_s": 0.0, "mode": "manual", "duration_s": 60.0}, {"start_s": 60.0, "mode": "cascade"}]
    return BoilerControl(cfg), cfg


@pytest.mark.parametrize("fw_flow", [1.1, 1.4, 2.0])
def test_cascade_transfer_inner_loop_starts_with_remaining_flow_error(fw_flow):
    ctl, cfg = _transfer_controller()
    y = {"drum_level": 0.85, "drum_pressure": 7.0, "steam_flow": 1.3, "feedwater_flow": fw_flow}
    for t in range(0, 60, 2):
        ctl.step(float(t), y, 2.0, 0.55)
    coord = ctl._coordinator
    valve = coord.feedwater_actuator.position
    ctl.step(60.0, y, 2.0, 0.55)
    events = ctl.pop_events()
    lvl, flow = coord.level_pid, coord.flow_pid
    assert lvl.umin <= lvl._out <= lvl.umax
    achieved_sp = y["steam_flow"] + coord.level_trim_gain * lvl._out * coord.max_steam_flow
    inner_error = achieved_sp - fw_flow
    fcfg = cfg["feedwater_flow_pid"]
    # first inner update after the transfer changes the output by one integral
    # step (ki*e*dt) plus the outer loop's own first step, never by kp*e
    outer_step = abs(cfg["drum_level_pid"]["ki"] * (0.85 - 0.85) * 2.0)
    bound = abs(fcfg["ki"] * inner_error * 2.0) + fcfg["kp"] * coord.level_trim_gain * coord.max_steam_flow * outer_step + 1e-9
    assert abs(flow._out - valve) <= bound
    if abs(inner_error) > 1e-6:
        assert abs(flow._out - valve) < fcfg["kp"] * abs(inner_error)
        assert any(e.startswith("level_transfer_output_clamped_t=60.0") for e in events)
    else:
        assert not any("clamped" in e for e in events)


def test_cascade_transfer_with_unavailable_level_is_deferred_then_completed():
    ctl, cfg = _transfer_controller()
    y = {"drum_level": 0.83, "drum_pressure": 7.0, "steam_flow": 1.3, "feedwater_flow": 1.3}
    for t in range(0, 60, 2):
        ctl.step(float(t), y, 2.0, 0.55)
    coord = ctl._coordinator
    i_level, i_flow = coord.level_pid._i, coord.flow_pid._i
    valve = coord.feedwater_actuator.position
    y_nan = dict(y, drum_level=float("nan"))
    events = []
    for t in (60.0, 62.0, 64.0):
        cmd = ctl.step(t, y_nan, 2.0, 0.55)
        events += ctl.pop_events()
        assert coord.level_pid._i == i_level and coord.flow_pid._i == i_flow  # state preserved
        assert cmd["fw_cmd"] == pytest.approx(valve)  # valve held
    assert "level_transfer_deferred_invalid_input_t=60.0" in events
    cmd = ctl.step(66.0, y, 2.0, 0.55)
    events = ctl.pop_events()
    assert "level_transfer_completed_t=66.0" in events
    fcfg, lcfg = cfg["feedwater_flow_pid"], cfg["drum_level_pid"]
    e_outer = lcfg["setpoint_level_m"] - y["drum_level"]
    # after completion the valve moves by ordinary integral steps only
    bound = abs(fcfg["ki"] * 2.0 * coord.level_trim_gain * coord.max_steam_flow * lcfg["ki"] * e_outer * 2.0) + \
        fcfg["kp"] * coord.level_trim_gain * coord.max_steam_flow * abs(lcfg["ki"] * e_outer * 2.0) + 1e-6
    assert abs(coord.flow_pid._out - valve) <= bound


# --- strict schema with transfer, dropout, expiry and recovery (item 5) ------

def _sim_cfg(horizon: float) -> dict:
    cfg = _public_cfg()
    cfg["sim"].update(dt=2.0, horizon_s=horizon, seed=7)
    cfg["sim"].setdefault("timebase", {}).update(controller_dt_s=2.0, sensor_dt_s=2.0, logger_dt_s=2.0)
    cfg["control"].update(
        closed_loop_source="obs",
        mode="cascade",
        mode_schedule=[{"start_s": 0.0, "mode": "manual", "duration_s": 6.0}, {"start_s": 6.0, "mode": "cascade"}],
    )
    cfg["validation"] = {"schema_strict": True}
    return cfg


def _force_level(monkeypatch, start: float, end: float, *, value: float = float("nan")):
    original = SensorModel.observe

    def observe(self, t, y_truth, params=None):
        obs = original(self, t, y_truth, params)
        if start <= t < end:
            obs["drum_level"] = value
            self._last_quality["drum_level"] = "bad"
        return obs

    monkeypatch.setattr(SensorModel, "observe", observe)


def test_strict_schema_run_with_transfer_dropout_expiry_and_recovery(monkeypatch):
    pytest.importorskip("iapws")
    from boiler_pdm_sim.simulator import Simulator

    _force_level(monkeypatch, 10.0, 30.0)
    rows = Simulator(seed=7).run(_sim_cfg(40.0))  # strict mode raises on any unknown event
    events = [e for r in rows for e in r["label/event_log_latest"]]
    assert "control_mode_manual_to_cascade_t=6.0" in events
    assert any(e.startswith("control_input_drum_level_unavailable_t=") for e in events)
    assert any(e.startswith("control_input_drum_level_valid_t=") for e in events)
    by_t = {round(r["time"], 1): r for r in rows}
    assert by_t[12.0]["meta/obs_status_drum_level"] == "held"
    assert by_t[12.0]["meta/obs_held_drum_level"] == pytest.approx(by_t[8.0]["meta/obs_held_drum_level"])
    assert by_t[22.0]["meta/obs_available_drum_level"] == 0.0
    assert math.isnan(by_t[22.0]["meta/obs_held_drum_level"])
    assert by_t[30.0]["meta/obs_available_drum_level"] == 1.0
    # the controller sees the same sample one step later
    assert by_t[32.0]["meta/control_input_status_drum_level"] == "valid"
    assert by_t[30.0]["meta/control_input_status_drum_level"] == "unavailable"
    assert all(math.isfinite(r["meta/fw_cmd"]) for r in rows)
