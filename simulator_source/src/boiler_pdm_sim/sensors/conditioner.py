"""Observation conditioner between the sensor model and the controller.

Fix-candidate module (branch claude/boilerlens-fix-candidate).  It implements
the conditioning contract stated for the PUB053 study ("the sensor conditioner
updates on a finite good-quality sample, holds the previous value through
invalid samples for at most ``max_hold_s`` seconds, then marks the channel
unavailable") for the public simulator, which previously fed raw observations,
including NaN dropouts, straight into the PID loops.

Policy, per channel:

* finite sample with quality ``good``/``degraded``/``stale`` -> accepted and
  remembered as the last valid value;
* invalid sample (non-finite, or quality ``bad``) -> the last valid value is
  held while ``t - t_last_valid <= max_hold_s``;
* after that the channel is *unavailable*: the controller receives NaN and
  the PID ``INVALID_INPUT_POLICY`` (hold last output, freeze state) applies.
  This is an explicit hold, not a certified safe-stop;
* a channel that never had a valid sample is unavailable (no substitution of
  zero, nominal or truth values).

Only the channels named in ``channels`` reach the controller.  Any other key
of the observation dict (for example plant-truth channels that the sensor
model passes through because they have no sensor configuration) is dropped, so
the controller cannot read truth through the observation path.
"""

from __future__ import annotations

import math
from typing import Any, Iterable

DEFAULT_MAX_HOLD_S = 10.0
DEFAULT_CONTROL_CHANNELS = ("drum_level", "drum_pressure", "steam_flow", "feedwater_flow")


class ObservationConditioner:
    def __init__(self, channels: Iterable[str] = DEFAULT_CONTROL_CHANNELS, max_hold_s: float = DEFAULT_MAX_HOLD_S) -> None:
        self.channels = tuple(str(c) for c in channels)
        self.max_hold_s = float(max_hold_s)
        if not (math.isfinite(self.max_hold_s) and self.max_hold_s >= 0.0):
            raise ValueError(f"max_hold_s must be finite and >= 0, got {max_hold_s!r}")
        self._last_value: dict[str, float] = {}
        self._last_valid_t: dict[str, float] = {}
        self.status: dict[str, str] = {c: "unavailable" for c in self.channels}

    @classmethod
    def from_config(cls, control_cfg: dict[str, Any] | None) -> "ObservationConditioner":
        cfg = (control_cfg or {}).get("obs_conditioner") or {}
        if not isinstance(cfg, dict):
            cfg = {}
        channels = cfg.get("channels") or DEFAULT_CONTROL_CHANNELS
        return cls(channels=channels, max_hold_s=float(cfg.get("max_hold_s", DEFAULT_MAX_HOLD_S)))

    def condition(self, t: float, obs: dict[str, float], quality: dict[str, str] | None = None) -> dict[str, float]:
        quality = quality or {}
        out: dict[str, float] = {}
        for ch in self.channels:
            raw = obs.get(ch, float("nan"))
            try:
                val = float(raw)
            except (TypeError, ValueError):
                val = float("nan")
            q = str(quality.get(ch, "good"))
            if math.isfinite(val) and q != "bad":
                self._last_value[ch] = val
                self._last_valid_t[ch] = float(t)
                self.status[ch] = "valid"
                out[ch] = val
                continue
            t_valid = self._last_valid_t.get(ch)
            if t_valid is not None and (float(t) - t_valid) <= self.max_hold_s + 1e-9:
                self.status[ch] = "held"
                out[ch] = self._last_value[ch]
            else:
                self.status[ch] = "unavailable"
                out[ch] = float("nan")
        return out

    def all_available(self) -> bool:
        return all(s != "unavailable" for s in self.status.values())
