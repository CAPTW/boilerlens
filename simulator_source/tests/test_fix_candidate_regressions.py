"""Regression tests for the fix-candidate branch (defects A-E).

Each test fails on the preserved snapshot (commit dfa7332) and passes on the
fix candidate.  They are unit / short development tests; none of them is a
study run.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from boiler_pdm_sim.control.pid import INVALID_INPUT_POLICY, PID
from boiler_pdm_sim.sensors.conditioner import ObservationConditioner
from boiler_pdm_sim.sensors.drum_level_dp import DrumLevelDPInstrument
from boiler_pdm_sim.sensors.sensor_model import SensorModel


def _pid(**kw):
    base = dict(kp=0.7, ki=0.02, kd=0.0, umin=0.0, umax=1.0)
    base.update(kw)
    return PID(**base)


# ---------------------------------------------------------------- A: non-finite input
def test_pid_nan_error_holds_output_and_freezes_state():
    pid = _pid()
    outs = [pid.update(e, 2.0) for e in (0.1, float("nan"), 0.1, 0.1)]
    ref = _pid()
    ref_outs = [ref.update(e, 2.0) for e in (0.1, 0.1, 0.1)]
    assert all(math.isfinite(u) for u in outs)
    assert math.isfinite(pid._i)
    assert outs[1] == outs[0]  # held, not 1.0
    assert outs[2:] == pytest.approx(ref_outs[1:])  # invalid step skipped entirely
    assert INVALID_INPUT_POLICY == "hold_last_output"


@pytest.mark.parametrize("bad_dt", [float("nan"), float("inf"), 0.0, -2.0])
def test_pid_invalid_dt_is_rejected(bad_dt):
    pid = _pid()
    u0 = pid.update(0.1, 2.0)
    i0 = pid._i
    assert pid.update(0.1, bad_dt) == u0
    assert pid._i == i0
    assert pid.last_input_valid is False
    assert pid.invalid_input_count == 1
    pid.update(0.1, 2.0)
    assert pid.last_input_valid is True


@pytest.mark.parametrize("bad", [float("inf"), float("-inf"), float("nan")])
def test_pid_non_finite_error_never_reaches_state(bad):
    pid = _pid(kd=0.5)
    pid.update(0.2, 2.0)
    for _ in range(5):
        pid.update(bad, 2.0)
    assert all(math.isfinite(v) for v in (pid._i, pid._prev_err, pid._out, pid.raw_output))


def test_pid_no_derivative_kick_after_invalid_stretch():
    pid = _pid(kp=0.0, ki=0.0, kd=1.0, umin=-10.0, umax=10.0)
    pid.update(0.0, 2.0)
    pid.update(float("nan"), 2.0)
    assert pid.update(3.0, 2.0) == pytest.approx(0.0)  # derivative restarts from the new sample


# ---------------------------------------------------------------- C: anti-windup at dt = 2 s
@pytest.mark.parametrize("err", [1.5, 2.0, 4.0, 10.0])
def test_antiwindup_does_not_pull_output_back_inside_limit(err):
    assert _pid().update(err, 2.0) == pytest.approx(1.0)
    assert _pid().update(-err, 2.0) == pytest.approx(0.0)


def test_antiwindup_hold_keeps_integrator_bounded_and_recovers_on_reversal():
    pid = _pid()
    for _ in range(200):
        assert pid.update(4.0, 2.0) == pytest.approx(1.0)
    assert pid._i <= 1.0  # integrator does not wind up beyond the limit
    u_rev = pid.update(-0.5, 2.0)
    assert u_rev < 1.0  # leaves the limit on the first reversed sample

    no_aw = _pid(antiwindup_gain=0.0)
    for _ in range(200):
        no_aw.update(4.0, 2.0)
    assert no_aw.update(-0.5, 2.0) == pytest.approx(1.0)  # without anti-windup it stays saturated


def test_antiwindup_small_dt_matches_continuous_back_calculation():
    kt, dt = 1.0, 0.01
    pid = _pid(antiwindup_gain=kt)
    pid.update(2.0, dt)
    raw = 0.7 * 2.0 + 0.02 * 2.0 * dt
    expected_i = 0.02 * 2.0 * dt + (1.0 - math.exp(-kt * dt)) * (1.0 - raw)
    assert pid._i == pytest.approx(expected_i)
    assert (1.0 - math.exp(-kt * dt)) == pytest.approx(kt * dt, rel=1e-2)


# ---------------------------------------------------------------- B: DP level dropout
_STUDY_LEVEL = {
    "sample_period_s": 1.0, "tau_s": 0.6, "noise_std": 0.0, "drift_per_hour": 0.0,
    "range_min": 0.0, "range_max": 1.5, "quality_flag_logic": "good",
    "nominal_pressure_bar": 7.0, "reference_leg_height_m": 1.5, "reference_leg_temp_C": 60.0,
    "radar": {"enabled": False},
}


def test_dp_level_dropout_is_missing_and_bad_not_range_max_good():
    sm = SensorModel({"drum_level": dict(_STUDY_LEVEL, dropout_p=1.0)}, np.random.default_rng(0))
    obs = sm.observe(0.0, {"drum_level": 0.85, "drum_pressure": 7.0})
    q = sm.last_quality_flags()
    for key in ("drum_level", "drum_level_dp_raw", "drum_level_compensated"):
        assert math.isnan(obs[key])
        assert q[key] == "bad"


def test_dp_level_normal_sample_still_good():
    sm = SensorModel({"drum_level": dict(_STUDY_LEVEL, dropout_p=0.0)}, np.random.default_rng(0))
    obs = sm.observe(0.0, {"drum_level": 0.85, "drum_pressure": 7.0})
    assert obs["drum_level"] == pytest.approx(0.85, abs=1e-6)
    assert sm.last_quality_flags()["drum_level"] == "good"


def test_dp_instrument_validates_before_clipping():
    inst = DrumLevelDPInstrument(_STUDY_LEVEL, np.random.default_rng(0))
    res = inst.observe(0.0, truth={"drum_level": 0.85, "drum_pressure": 7.0}, base_level_obs=float("nan"), sampled=True)
    assert math.isnan(res.level_compensated) and math.isnan(res.level_dp_raw)
    assert res.quality == "bad"


def test_conditioner_hold_expire_recover():
    cond = ObservationConditioner(channels=("drum_level",), max_hold_s=10.0)
    assert cond.condition(0.0, {"drum_level": 0.85}, {"drum_level": "good"})["drum_level"] == 0.85
    held = [cond.condition(t, {"drum_level": float("nan")}, {"drum_level": "bad"})["drum_level"] for t in (2, 4, 6, 8, 10)]
    assert held == [0.85] * 5 and cond.status["drum_level"] == "held"
    assert math.isnan(cond.condition(12.0, {"drum_level": float("nan")}, {"drum_level": "bad"})["drum_level"])
    assert cond.status["drum_level"] == "unavailable"
    assert cond.condition(14.0, {"drum_level": 0.80}, {"drum_level": "good"})["drum_level"] == 0.80
    assert cond.status["drum_level"] == "valid"


def test_conditioner_never_substitutes_and_drops_unlisted_channels():
    cond = ObservationConditioner(channels=("drum_level", "steam_flow"), max_hold_s=10.0)
    out = cond.condition(0.0, {"drum_level": float("nan"), "level_true_internal": 0.83, "steam_flow": 0.8}, {})
    assert set(out) == {"drum_level", "steam_flow"}
    assert math.isnan(out["drum_level"])  # never valid -> unavailable, not 0 or truth


def test_conditioner_rejects_finite_bad_quality():
    cond = ObservationConditioner(channels=("x",), max_hold_s=0.0)
    cond.condition(0.0, {"x": 1.0}, {"x": "good"})
    assert math.isnan(cond.condition(2.0, {"x": 1.5}, {"x": "bad"})["x"])  # clamped range value is not used


# ---------------------------------------------------------------- E: elapsed-time sensor lag
def _lag_after(period, call_dt, tau=1.0, t_end=2.0):
    sm = SensorModel({"x": {"sample_period_s": period, "tau_s": tau}}, np.random.default_rng(0))
    sm.observe(0.0, {"x": 0.0})
    t, y = 0.0, None
    while t < t_end - 1e-9:
        t += call_dt
        y = sm.observe(t, {"x": 1.0})["x"]
    return y


@pytest.mark.parametrize("period,call_dt", [(2.0, 2.0), (1.0, 2.0), (2.0, 1.0), (0.0, 0.5), (1.0, 1.0)])
def test_sensor_lag_uses_elapsed_time(period, call_dt):
    assert _lag_after(period, call_dt) == pytest.approx(1.0 - math.exp(-2.0), rel=1e-9)


def test_sensor_lag_repeated_call_does_not_double_count():
    sm = SensorModel({"x": {"sample_period_s": 0.0, "tau_s": 1.0}}, np.random.default_rng(0))
    sm.observe(0.0, {"x": 0.0})
    a = sm.observe(2.0, {"x": 1.0})["x"]
    b = sm.observe(2.0, {"x": 1.0})["x"]
    assert a == pytest.approx(b)


def test_sensor_lag_dropout_recovery_keeps_elapsed_time():
    sm = SensorModel({"x": {"sample_period_s": 0.0, "tau_s": 1.0}}, np.random.default_rng(0))
    sm.observe(0.0, {"x": 0.0})
    assert math.isnan(sm.observe(2.0, {"x": 1.0}, {"sensors": {"x": {"dropout_p": 1.0}}})["x"])
    y = sm.observe(4.0, {"x": 1.0})["x"]
    assert y == pytest.approx(1.0 - math.exp(-4.0))
