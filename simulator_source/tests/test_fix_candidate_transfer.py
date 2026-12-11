"""Fix-candidate tests for defect D (manual -> cascade transfer) and the
obs -> conditioner -> controller path.  Short development runs (300 s, dt = 2 s),
not study runs."""

from __future__ import annotations

import math
from pathlib import Path

import pytest
import yaml

pytest.importorskip("iapws")
pd = pytest.importorskip("pandas")

from boiler_pdm_sim.control.loops import BoilerControl
from boiler_pdm_sim.simulator import Simulator

_CFG = Path(__file__).resolve().parents[1] / "configs" / "ab4_marine_aux.yaml"


def _cfg(horizon_s: float = 300.0) -> dict:
    cfg = yaml.safe_load(_CFG.read_text(encoding="utf-8"))
    cfg["sim"].update(dt=2.0, horizon_s=horizon_s, seed=3001)
    cfg["sim"].setdefault("timebase", {}).update(controller_dt_s=2.0, sensor_dt_s=2.0, logger_dt_s=2.0)
    cfg["control"]["closed_loop_source"] = "obs"
    cfg["control"]["mode"] = "cascade"
    cfg["control"]["mode_schedule"] = [
        {"start_s": 0.0, "mode": "manual", "duration_s": 60.0},
        {"start_s": 60.0, "mode": "cascade"},
    ]
    return cfg


def test_level_pid_is_tracked_in_flow_trim_units_at_cascade_transfer():
    cfg = _cfg()["control"]
    ctl = BoilerControl(cfg)
    y = {"drum_level": 0.83, "drum_pressure": 7.0, "steam_flow": 1.30, "feedwater_flow": 1.40}
    for t in range(0, 60, 2):
        ctl.step(float(t), y, 2.0, 0.55)
    valve_before = ctl._coordinator.feedwater_actuator.position
    ctl.step(60.0, y, 2.0, 0.55)
    coord = ctl._coordinator
    gain, fmax = coord.level_trim_gain, coord.max_steam_flow
    flow_sp = y["steam_flow"] + gain * coord.level_pid._out * fmax
    # outer output reproduces the measured feedwater flow (up to one integration step)
    assert flow_sp == pytest.approx(y["feedwater_flow"], abs=gain * fmax * cfg["drum_level_pid"]["ki"] * 0.02 * 2.0 + 1e-9)
    # ... so the valve does not jump at the transfer
    assert abs(coord.feedwater_actuator.position - valve_before) < 1e-3
    # and the outer integrator was not simply zeroed
    assert coord.level_pid._i != 0.0


def test_manual_to_cascade_hot_start_is_bumpless_in_closed_loop():
    df = pd.DataFrame(Simulator(seed=3001).run(_cfg()))
    fw = df["meta/fw_cmd"].to_numpy()
    t = df["time"].to_numpy()
    i60 = int(abs(t - 60.0).argmin())
    assert df["meta/control_mode"].iloc[i60] == "cascade"
    assert abs(fw[i60] - fw[i60 - 1]) < 5e-3
    assert all(math.isfinite(v) for v in fw)


def test_obs_dropout_longer_than_hold_keeps_commands_finite():
    cfg = _cfg()
    lvl = cfg["sensors"]["drum_level"]
    lvl.update(block_dropout_p=0.05, block_dropout_len_min=8, block_dropout_len_max=8)
    rows = Simulator(seed=3001).run(cfg)
    df = pd.DataFrame(rows)
    for col in ("meta/fw_cmd", "meta/fuel_cmd"):
        assert df[col].map(math.isfinite).all(), col
    events = [str(e) for e in df["label/event_log_latest"].explode().dropna()]
    assert any(e.startswith("control_input_drum_level_unavailable") for e in events)
    assert any(e.startswith("control_input_drum_level_valid") for e in events)  # recovery
    if "label/trip_count" in df.columns:
        assert df["label/trip_count"].max() == 0.0
