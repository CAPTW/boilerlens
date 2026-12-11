"""Control strategy helpers for single/two/three-element drum control."""

from __future__ import annotations

from dataclasses import dataclass
from math import exp, isfinite, nan
from typing import Any

from .pid import PID


def _clamp(value: float, lower: float, upper: float) -> float:
    value = float(value)
    if not isfinite(value):
        return value  # propagate NaN instead of returning a limit
    return float(max(lower, min(upper, value)))


def _coerce_schedule(schedule: object) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if not isinstance(schedule, list):
        return out
    for item in schedule:
        if not isinstance(item, dict):
            continue
        out.append({str(k): v for k, v in item.items() if k is not None})
    out.sort(key=lambda item: float(item.get("start_s", 0.0)))
    return out


def resolve_control_mode(
    cfg: dict[str, Any],
    *,
    t: float,
) -> str:
    mode = str(cfg.get("mode", "auto")).strip().lower() or "auto"
    for item in _coerce_schedule(cfg.get("mode_schedule")):
        start = float(item.get("start_s", 0.0))
        duration = item.get("duration_s")
        if t < start:
            continue
        if duration is not None and t >= start + float(duration):
            continue
        item_mode = str(item.get("mode", mode)).strip().lower()
        if item_mode:
            mode = item_mode
    if mode not in {"manual", "auto", "cascade"}:
        return "auto"
    return mode


@dataclass
class ActuatorConfig:
    name: str
    command_lag_s: float = 0.0
    rate_limit: float = 10.0
    deadband: float = 0.0
    saturation_min: float = 0.0
    saturation_max: float = 1.0
    stiction_deadband: float = 0.0
    stiction_gain: float = 1.0
    position_feedback_available: bool = True

    @classmethod
    def from_mapping(cls, name: str, cfg: object) -> "ActuatorConfig":
        raw = cfg if isinstance(cfg, dict) else {}
        saturation = raw.get("saturation", {})
        if isinstance(saturation, (list, tuple)) and len(saturation) >= 2:
            sat_min = float(saturation[0])
            sat_max = float(saturation[1])
        elif isinstance(saturation, dict):
            sat_min = float(saturation.get("min", raw.get("umin", 0.0)))
            sat_max = float(saturation.get("max", raw.get("umax", 1.0)))
        else:
            sat_min = float(raw.get("umin", 0.0))
            sat_max = float(raw.get("umax", 1.0))
        stiction = raw.get("stiction_params", {})
        if not isinstance(stiction, dict):
            stiction = {}
        return cls(
            name=str(name),
            command_lag_s=float(raw.get("command_lag_s", 0.0)),
            rate_limit=float(raw.get("rate_limit", raw.get("max_step_rate_per_s", 10.0))),
            deadband=float(raw.get("deadband", 0.0)),
            saturation_min=float(min(sat_min, sat_max)),
            saturation_max=float(max(sat_min, sat_max)),
            stiction_deadband=float(stiction.get("deadband", raw.get("stiction_deadband", 0.0))),
            stiction_gain=float(stiction.get("gain", raw.get("stiction_gain", 1.0))),
            position_feedback_available=bool(raw.get("position_feedback_available", True)),
        )


class ActuatorChain:
    def __init__(self, cfg: ActuatorConfig, *, initial_position: float) -> None:
        self.cfg = cfg
        self._command = _clamp(initial_position, cfg.saturation_min, cfg.saturation_max)
        self._position = self._command

    @property
    def position(self) -> float:
        return float(self._position)

    def track(self, target: float) -> None:
        tracked = _clamp(target, self.cfg.saturation_min, self.cfg.saturation_max)
        self._command = tracked
        self._position = tracked

    @property
    def command(self) -> float:
        return float(self._command)

    def update(
        self,
        command: float,
        dt: float,
        *,
        degradation: dict[str, Any] | None = None,
    ) -> tuple[float, list[str]]:
        events: list[str] = []
        dt = max(1e-6, float(dt))
        if not isfinite(float(command)):
            # fix candidate: an unavailable controller output holds the last
            # actuator command (explicit hold, not a certified safe-stop)
            command = self._command
            events.append(f"{self.cfg.name}_actuator_hold_invalid_command")
        target = _clamp(command, self.cfg.saturation_min, self.cfg.saturation_max)
        if abs(target - command) > 1e-9:
            events.append(f"{self.cfg.name}_actuator_saturation")

        if abs(target - self._command) < self.cfg.deadband:
            target = self._command
        else:
            max_delta = max(0.0, self.cfg.rate_limit) * dt
            if max_delta > 0.0 and abs(target - self._command) > max_delta:
                target = self._command + max_delta * (1.0 if target > self._command else -1.0)
                events.append(f"{self.cfg.name}_actuator_rate_limit")

        tau = max(0.0, self.cfg.command_lag_s)
        if tau > 1e-6:
            alpha = 1.0 - exp(-dt / tau)
            target_pos = self._position + alpha * (target - self._position)
        else:
            target_pos = target

        stiction = 0.0
        stiction_deadband = self.cfg.stiction_deadband
        if isinstance(degradation, dict):
            stiction = float(degradation.get("valve_stiction", 0.0))
            stiction_deadband = max(stiction_deadband, float(degradation.get("valve_stiction_deadband", 0.0)))
        travel = float(target_pos - self._position)
        if abs(travel) < stiction_deadband:
            target_pos = self._position
            if stiction_deadband > 0.0:
                events.append(f"{self.cfg.name}_actuator_stiction")
        elif stiction > 0.0:
            target_pos = self._position + travel * max(0.0, 1.0 - stiction * max(0.1, self.cfg.stiction_gain))
            events.append(f"{self.cfg.name}_actuator_stiction")

        self._command = target
        self._position = _clamp(target_pos, self.cfg.saturation_min, self.cfg.saturation_max)
        return float(self._position), events


class ThreeElementCoordinator:
    """Coordinator around drum level/pressure/flow loops and actuator chains."""

    def __init__(
        self,
        *,
        control_cfg: dict[str, Any],
        level_pid: PID,
        pressure_pid: PID,
    ) -> None:
        flow_cfg = control_cfg.get("feedwater_flow_pid", {})
        if not isinstance(flow_cfg, dict):
            flow_cfg = {}
        self.level_pid = level_pid
        self.pressure_pid = pressure_pid
        self.flow_pid = PID(
            kp=float(flow_cfg.get("kp", 0.35)),
            ki=float(flow_cfg.get("ki", 0.04)),
            kd=float(flow_cfg.get("kd", 0.0)),
            umin=float(flow_cfg.get("umin", 0.0)),
            umax=float(flow_cfg.get("umax", 1.0)),
            out_init=float(flow_cfg.get("out_init", control_cfg.get("drum_level_pid", {}).get("out_feedforward", 0.55))),
            antiwindup_gain=float(flow_cfg.get("antiwindup_gain", 1.0)),
        )
        actuator_cfg = control_cfg.get("actuator", {})
        if not isinstance(actuator_cfg, dict):
            actuator_cfg = {}
        self.fuel_actuator = ActuatorChain(
            ActuatorConfig.from_mapping("fuel", actuator_cfg.get("fuel")),
            initial_position=float(control_cfg.get("manual_outputs", {}).get("fuel_cmd", 0.4)),
        )
        self.feedwater_actuator = ActuatorChain(
            ActuatorConfig.from_mapping("feedwater", actuator_cfg.get("feedwater")),
            initial_position=float(control_cfg.get("manual_outputs", {}).get("fw_cmd", control_cfg.get("drum_level_pid", {}).get("out_feedforward", 0.55))),
        )
        self.steam_actuator = ActuatorChain(
            ActuatorConfig.from_mapping("steam", actuator_cfg.get("steam")),
            initial_position=float(control_cfg.get("manual_outputs", {}).get("steam_demand", 0.6)),
        )
        self.strategy = str(control_cfg.get("strategy", "three_element")).strip().lower() or "three_element"
        if self.strategy not in {"single_element", "two_element", "three_element"}:
            self.strategy = "three_element"
        self.low_load_threshold = float(control_cfg.get("low_load_fallback_threshold", 0.58))
        self.level_feedforward = float(control_cfg.get("drum_level_pid", {}).get("out_feedforward", 0.55))
        self.max_steam_flow = max(1e-6, float(control_cfg.get("steam_flow_nominal_kg_s", 2.0)))
        self.level_trim_gain = float(control_cfg.get("level_trim_to_flow_gain", 0.22))
        self.mode_cfg = control_cfg
        manual = control_cfg.get("manual_outputs", {})
        if not isinstance(manual, dict):
            manual = {}
        self.manual_outputs = {
            "fuel_cmd": float(manual.get("fuel_cmd", 0.4)),
            "fw_cmd": float(manual.get("fw_cmd", self.level_feedforward)),
            "steam_demand": float(manual.get("steam_demand", 0.6)),
        }
        self._last_mode = "auto"
        self._last_strategy = self.strategy
        self._level_transfer_pending = False
        self._pressure_transfer_pending = False

    def _effective_strategy(self, requested: str, load_cmd: float, y: dict[str, float]) -> str:
        steam_flow = float(y.get("steam_flow", y.get("steam_flow_true", nan)))
        load_indicator = load_cmd if not isfinite(steam_flow) else max(load_cmd, steam_flow / self.max_steam_flow)
        if requested in {"two_element", "three_element"} and load_indicator < self.low_load_threshold:
            return "single_element"
        return requested

    def _level_output_for_transfer(
        self,
        *,
        strategy: str,
        mode: str,
        steam_flow: float,
        feedwater_flow: float,
    ) -> float:
        """Level-PID output that reproduces the current operating point.

        The level PID output has a different role per structure, so it must be
        tracked in its own units (fix candidate for defect D; previously it was
        tracked to the feedwater *valve position* in every structure):

        * single element: valve = feedforward + trim       -> trim in valve units
        * two element / three element (auto):
          valve = feedforward + steam_ratio + g*trim         -> trim in valve units / g
        * three element (cascade): flow_sp = steam + g*trim*Fmax
          -> trim chosen so that flow_sp equals the measured feedwater flow,
             which makes the inner flow error zero at the transfer.
        Non-finite measurements give NaN, so the PID keeps its state.
        """
        position = self.feedwater_actuator.position
        g = self.level_trim_gain if abs(self.level_trim_gain) > 1e-12 else nan
        if strategy == "single_element":
            return position - self.level_feedforward
        steam_ratio = _clamp(steam_flow / self.max_steam_flow, 0.0, 1.2)
        if strategy == "two_element" or (strategy == "three_element" and mode != "cascade"):
            return (position - self.level_feedforward - steam_ratio) / g
        return (feedwater_flow - steam_flow) / (g * self.max_steam_flow)

    def _level_transfer_inputs_valid(self, *, strategy: str, mode: str, level_error: float, steam_flow: float, feedwater_flow: float) -> bool:
        """Inputs the level-loop transfer needs (explicit list per structure)."""
        if not isfinite(level_error):
            return False
        if strategy == "single_element":
            return True
        if strategy == "three_element" and mode == "cascade":
            return isfinite(steam_flow) and isfinite(feedwater_flow)
        return isfinite(steam_flow)

    def _track_level_transfer(
        self,
        *,
        t: float,
        strategy: str,
        mode: str,
        level_error: float,
        steam_flow: float,
        feedwater_flow: float,
    ) -> list[str]:
        """Initialise the level loop (and the inner flow loop) at a transfer.

        Called only when every input in :meth:`_level_transfer_inputs_valid`
        is finite.  The outer output is limited to the PID range first; the
        flow setpoint that the limited output actually produces is then used to
        compute the remaining inner flow error, and the inner flow PID is
        initialised with that error.  With ``track(out, error=e)`` the first
        update after the transfer returns ``out + ki*e*dt`` (one ordinary
        integral step) instead of ``out + kp*e`` (a proportional bump).
        """
        events: list[str] = []
        level_out = self._level_output_for_transfer(
            strategy=strategy, mode=mode, steam_flow=steam_flow, feedwater_flow=feedwater_flow
        )
        level_out_limited = _clamp(level_out, self.level_pid.umin, self.level_pid.umax)
        if abs(level_out_limited - level_out) > 1e-9:
            events.append(f"level_transfer_output_clamped_t={t:.1f}")
        self.level_pid.track(level_out_limited, error=level_error)
        if strategy == "three_element" and mode == "cascade":
            flow_sp = steam_flow + self.level_trim_gain * level_out_limited * self.max_steam_flow
            inner_error = flow_sp - feedwater_flow
            self.flow_pid.track(self.feedwater_actuator.position, error=inner_error)
        return events

    def _begin_transfer(
        self,
        *,
        t: float,
        strategy: str,
        mode: str,
        level_error: float,
        pressure_error: float,
        steam_flow: float,
        feedwater_flow: float,
    ) -> list[str]:
        """Bumpless-transfer policy at a mode or structure change.

        Transfer into ``manual`` needs no tracking.  For any other target the
        level loop and the pressure loop are transferred separately:

        * if the inputs a loop needs are valid, its PID state is initialised
          from the current actuator position (``_track_level_transfer`` /
          pressure ``track``) and the loop runs from this step;
        * otherwise the transfer of that loop is *deferred*: the PID states
          (outer level, inner flow, or pressure) are left untouched, the loop
          is not updated, and its actuator target is held at the current
          position.  At the first step where the inputs are valid again the
          transfer is completed with the then-current measurements and
          position, and the loop starts.  While the level-loop transfer is
          deferred the inner flow loop does not run either (valve held).
          This is an explicit hold, not a certified safe state.
        """
        events: list[str] = []
        self._level_transfer_pending = False
        self._pressure_transfer_pending = False
        if mode == "manual":
            return events
        if self._level_transfer_inputs_valid(
            strategy=strategy, mode=mode, level_error=level_error, steam_flow=steam_flow, feedwater_flow=feedwater_flow
        ):
            events.extend(
                self._track_level_transfer(
                    t=t, strategy=strategy, mode=mode, level_error=level_error,
                    steam_flow=steam_flow, feedwater_flow=feedwater_flow,
                )
            )
        else:
            self._level_transfer_pending = True
            events.append(f"level_transfer_deferred_invalid_input_t={t:.1f}")
        if isfinite(pressure_error):
            self.pressure_pid.track(self.fuel_actuator.position, error=pressure_error)
        else:
            self._pressure_transfer_pending = True
            events.append(f"pressure_transfer_deferred_invalid_input_t={t:.1f}")
        return events

    def step(
        self,
        *,
        t: float,
        y: dict[str, float],
        dt: float,
        load_cmd: float,
        degradation: dict[str, Any] | None = None,
    ) -> tuple[dict[str, float], list[str], dict[str, float | str]]:
        events: list[str] = []
        mode = resolve_control_mode(self.mode_cfg, t=t)
        requested_strategy = self.strategy
        strategy = self._effective_strategy(requested_strategy, load_cmd, y)

        # Missing measurements stay NaN (no substitution of 0.0); the PIDs and
        # actuator chains then hold their last output.
        level = float(y.get("drum_level", nan))
        pressure = float(y.get("drum_pressure", nan))
        steam_flow = float(y.get("steam_flow", y.get("steam_flow_true", nan)))
        feedwater_flow = float(y.get("feedwater_flow", nan))
        level_sp = float(self.mode_cfg.get("drum_level_pid", {}).get("setpoint_level_m", 3.3))
        pressure_sp = float(self.mode_cfg.get("pressure_pid", {}).get("setpoint_pressure_bar", 10.0))
        level_error = level_sp - level
        pressure_error = pressure_sp - pressure

        if mode != self._last_mode or strategy != self._last_strategy:
            events.extend(
                self._begin_transfer(
                    t=t,
                    strategy=strategy,
                    mode=mode,
                    level_error=level_error,
                    pressure_error=pressure_error,
                    steam_flow=steam_flow,
                    feedwater_flow=feedwater_flow,
                )
            )
            if mode != self._last_mode:
                events.append(f"control_mode_{self._last_mode}_to_{mode}_t={t:.1f}")
            if strategy != self._last_strategy:
                events.append(f"control_strategy_{self._last_strategy}_to_{strategy}_t={t:.1f}")
            self._last_mode = mode
            self._last_strategy = strategy

        if self._level_transfer_pending and self._level_transfer_inputs_valid(
            strategy=strategy, mode=mode, level_error=level_error, steam_flow=steam_flow, feedwater_flow=feedwater_flow
        ):
            events.extend(
                self._track_level_transfer(
                    t=t, strategy=strategy, mode=mode, level_error=level_error,
                    steam_flow=steam_flow, feedwater_flow=feedwater_flow,
                )
            )
            events.append(f"level_transfer_completed_t={t:.1f}")
            self._level_transfer_pending = False
        if self._pressure_transfer_pending and isfinite(pressure_error):
            self.pressure_pid.track(self.fuel_actuator.position, error=pressure_error)
            events.append(f"pressure_transfer_completed_t={t:.1f}")
            self._pressure_transfer_pending = False

        steam_ratio = _clamp(steam_flow / self.max_steam_flow, 0.0, 1.2)
        if self._level_transfer_pending:
            # deferred transfer: level and flow PID states untouched, valve held
            feedwater_target = self.feedwater_actuator.position
        else:
            level_trim = self.level_pid.update(level_error, dt)
            if strategy == "single_element":
                feedwater_target = self.level_feedforward + level_trim
            elif strategy == "two_element":
                feedwater_target = self.level_feedforward + steam_ratio + self.level_trim_gain * level_trim
            else:
                flow_sp = steam_flow + self.level_trim_gain * level_trim * self.max_steam_flow
                flow_error = flow_sp - feedwater_flow
                if mode == "cascade":
                    feedwater_target = self.flow_pid.update(flow_error, dt)
                else:
                    feedwater_target = self.level_feedforward + steam_ratio + self.level_trim_gain * level_trim

        if self._pressure_transfer_pending:
            fuel_target = self.fuel_actuator.position
        else:
            fuel_target = self.pressure_pid.update(pressure_error, dt)

        if mode == "manual":
            fuel_target = self.manual_outputs["fuel_cmd"]
            feedwater_target = self.manual_outputs["fw_cmd"]
            steam_target = self.manual_outputs.get("steam_demand", load_cmd)
        else:
            steam_target = load_cmd

        fuel_cmd, fuel_events = self.fuel_actuator.update(fuel_target, dt, degradation=degradation)
        fw_cmd, fw_events = self.feedwater_actuator.update(feedwater_target, dt, degradation=degradation)
        steam_cmd, steam_events = self.steam_actuator.update(steam_target, dt, degradation=degradation)
        events.extend(fuel_events)
        events.extend(fw_events)
        events.extend(steam_events)

        for name, pid in (("level", self.level_pid), ("pressure", self.pressure_pid), ("feedwater_flow", self.flow_pid)):
            sat = pid.pop_saturation_event()
            if sat:
                events.append(f"sat_{name}_pid_{sat}")

        snapshot: dict[str, float | str] = {
            "mode": mode,
            "strategy": strategy,
            "fuel_position": fuel_cmd,
            "feedwater_position": fw_cmd,
            "steam_position": steam_cmd,
            "level_pid_saturated": float(1.0 if self.level_pid.saturated else 0.0),
            "pressure_pid_saturated": float(1.0 if self.pressure_pid.saturated else 0.0),
            "flow_pid_saturated": float(1.0 if self.flow_pid.saturated else 0.0),
            "level_transfer_pending": float(1.0 if self._level_transfer_pending else 0.0),
            "pressure_transfer_pending": float(1.0 if self._pressure_transfer_pending else 0.0),
        }
        return {
            "fuel_cmd": float(fuel_cmd),
            "fw_cmd": float(fw_cmd),
            "steam_demand": float(steam_cmd),
        }, events, snapshot
