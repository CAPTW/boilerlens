"""Lightweight PID controller.

Fix-candidate notes (branch claude/boilerlens-fix-candidate, not part of the
preserved R2 run):

* Invalid input policy.  A non-finite error, or a non-finite / non-positive
  ``dt``, is rejected: the controller state (integrator, previous error,
  saturation state) is left untouched and the previous output is returned.
  This is ``INVALID_INPUT_POLICY = "hold_last_output"``.  It is an explicit
  hold of the last command, not a certified safe-stop, and it does not
  substitute zero or a nominal value for the missing measurement.  How long a
  measurement may be held before it is declared unavailable is decided
  upstream by :class:`boiler_pdm_sim.sensors.conditioner.ObservationConditioner`;
  once the input is unavailable the controller keeps holding the last command
  until a finite input returns, and integration then resumes from the frozen
  state.
* Back-calculation anti-windup is discretised exactly for one step.  With
  tracking rate ``Kt`` (1/s) the saturation excess ``raw - u`` decays as
  ``exp(-Kt*dt)``; the integrator correction therefore uses the factor
  ``1 - exp(-Kt*dt)`` (at most 1) instead of ``Kt*dt``, which over-corrected
  and pushed the output back inside the limit when ``Kt*dt > 1`` (for example
  ``dt = 2 s`` with ``Kt = 1``).
"""

from __future__ import annotations

import math

INVALID_INPUT_POLICY = "hold_last_output"


class PID:
    def __init__(
        self,
        kp: float,
        ki: float,
        kd: float,
        umin: float,
        umax: float,
        *,
        out_init: float = 0.0,
        antiwindup_gain: float = 1.0,
    ) -> None:
        self.kp = float(kp)
        self.ki = float(ki)
        self.kd = float(kd)
        self.umin = float(umin)
        self.umax = float(umax)
        self.antiwindup_gain = float(antiwindup_gain)
        self._i = 0.0
        self._prev_err = 0.0
        self._out = out_init
        self._sat_state = "none"
        self._prev_sat_state = "none"
        self._pending_sat_event = None
        self._raw_output = out_init
        self.last_input_valid = True
        self.invalid_input_count = 0
        self._reset_derivative = False

    def reset(self, out_init: float = 0.0) -> None:
        self._i = 0.0
        self._prev_err = 0.0
        self._out = out_init
        self._sat_state = "none"
        self._prev_sat_state = "none"
        self._pending_sat_event = None
        self._raw_output = out_init
        self.last_input_valid = True
        self.invalid_input_count = 0
        self._reset_derivative = False

    def track(self, out: float, *, error: float = 0.0) -> float:
        """Track an externally selected output for bumpless mode transfer.

        ``out`` must be expressed in this controller's own output units (for
        the outer drum-level loop of the cascade that is the flow-setpoint trim,
        not a valve position).  Non-finite ``out`` or ``error`` leave the state
        unchanged.
        """
        error = float(error)
        out = float(out)
        if not (math.isfinite(out) and math.isfinite(error)):
            return self._out
        u = max(self.umin, min(self.umax, out))
        self._prev_err = error
        self._i = u - self.kp * error
        self._out = u
        self._raw_output = u
        self._sat_state = "upper" if u >= self.umax else "lower" if u <= self.umin else "none"
        self._prev_sat_state = self._sat_state
        self._pending_sat_event = None
        self._reset_derivative = False
        return self._out

    def update(self, error: float, dt: float) -> float:
        try:
            dt = float(dt)
            error = float(error)
        except (TypeError, ValueError):
            dt, error = float("nan"), float("nan")
        if not (math.isfinite(dt) and dt > 0.0 and math.isfinite(error)):
            # INVALID_INPUT_POLICY: keep every state variable, hold last output.
            self.last_input_valid = False
            self.invalid_input_count += 1
            self._reset_derivative = True
            return self._out
        self.last_input_valid = True

        if self._reset_derivative:
            # first valid sample after an invalid stretch: no derivative kick
            self._prev_err = error
            self._reset_derivative = False
        p = self.kp * error
        d = self.kd * (error - self._prev_err) / dt
        self._prev_err = error

        i_next = self._i + self.ki * error * dt
        raw = p + i_next + d
        u = max(self.umin, min(self.umax, raw))

        self._sat_state = "upper" if u >= self.umax else "lower" if u <= self.umin else "none"
        if self.antiwindup_gain != 0.0 and self._sat_state != "none":
            # exact one-step decay of the saturation excess (factor <= 1)
            factor = 1.0 - math.exp(-max(0.0, self.antiwindup_gain) * dt)
            i_next += factor * (u - raw)
            u = max(self.umin, min(self.umax, p + i_next + d))
            self._sat_state = "upper" if u >= self.umax else "lower" if u <= self.umin else "none"

        self._i = i_next
        self._out = u
        self._raw_output = float(p + self._i + d)

        if self._sat_state != self._prev_sat_state:
            if self._sat_state != "none":
                self._pending_sat_event = self._sat_state
            self._prev_sat_state = self._sat_state

        return self._out

    def pop_saturation_event(self) -> str | None:
        event = self._pending_sat_event
        self._pending_sat_event = None
        return event

    @property
    def saturated(self) -> bool:
        return self._sat_state != "none"

    @property
    def sat_state(self) -> str:
        return self._sat_state

    @property
    def raw_output(self) -> float:
        return self._raw_output
