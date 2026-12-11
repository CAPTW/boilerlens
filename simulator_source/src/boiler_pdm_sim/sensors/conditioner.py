"""Observation conditioner between the sensor model and its consumers.

Fix-candidate module (branch claude/boilerlens-fix-candidate).  It implements
the conditioning contract stated for the PUB053 study ("the sensor conditioner
updates on a finite good-quality sample, holds the previous value through
invalid samples for at most ``max_hold_s`` seconds, then marks the channel
unavailable") for the public simulator.

Policy, per channel, evaluated at time ``t``:

* A *new valid sample* is a value that the sensor model acquired at a sample
  instant not seen before (``fresh`` is True or ``sample_t`` advanced), that is
  finite, and whose quality is ``good`` or ``degraded``.  Only a new valid
  sample updates the remembered value and the remembered acquisition time
  ``last_valid_t``.  ``last_valid_t`` is the sample instant, not the call time.
* Everything else is not a new valid sample: a non-finite value, quality
  ``bad``, quality ``stale`` (frozen instrument or re-delivered value), and a
  value re-delivered between sample instants even when its quality flag still
  reads ``good``.  Re-delivery therefore never refreshes the hold timer: the
  sample age ``t - last_valid_t`` keeps growing.
* While the sample age is at most ``max_hold_s`` the remembered value is
  delivered.  Status ``valid`` means the current input is the accepted sample
  itself or a re-delivery of it; ``held`` means the current input is an
  invalid sample (or a re-delivery of one) and the remembered value is
  substituted.
* After that the channel is ``unavailable``: the consumer receives NaN.  For
  the controller the PID ``INVALID_INPUT_POLICY`` (hold last output, freeze
  state) then applies; for the monitor the row is excluded from the scores and
  breaks the persistence run.  This is an explicit hold, not a certified
  safe-stop.
* A channel that never had a valid sample is unavailable (no substitution of
  zero, nominal or truth values).

Only the channels named in ``channels`` are delivered.  Any other key of the
observation dict (for example plant-truth channels that the sensor model
passes through because they have no sensor configuration) is dropped.  Whether
a delivered channel had a sensor configuration is reported per channel
(``configured``) so that a passthrough of truth is not mistaken for a
configured measurement.
"""

from __future__ import annotations

import math
from typing import Any, Iterable, Mapping

DEFAULT_MAX_HOLD_S = 10.0
DEFAULT_CONTROL_CHANNELS = ("drum_level", "drum_pressure", "steam_flow", "feedwater_flow")
VALID_QUALITIES = frozenset({"good", "degraded"})


class ObservationConditioner:
    def __init__(self, channels: Iterable[str] = DEFAULT_CONTROL_CHANNELS, max_hold_s: float = DEFAULT_MAX_HOLD_S) -> None:
        self.channels = tuple(str(c) for c in channels)
        self.max_hold_s = float(max_hold_s)
        if not (math.isfinite(self.max_hold_s) and self.max_hold_s >= 0.0):
            raise ValueError(f"max_hold_s must be finite and >= 0, got {max_hold_s!r}")
        self._last_value: dict[str, float] = {}
        self._last_valid_t: dict[str, float] = {}
        self._seen_sample_t: dict[str, float] = {}
        self._last_new_accepted: dict[str, bool] = {}
        self.status: dict[str, str] = {c: "unavailable" for c in self.channels}
        self._record: dict[str, dict[str, Any]] = {}

    @classmethod
    def from_config(cls, control_cfg: dict[str, Any] | None) -> "ObservationConditioner":
        cfg = (control_cfg or {}).get("obs_conditioner") or {}
        if not isinstance(cfg, dict):
            cfg = {}
        channels = cfg.get("channels") or DEFAULT_CONTROL_CHANNELS
        return cls(channels=channels, max_hold_s=float(cfg.get("max_hold_s", DEFAULT_MAX_HOLD_S)))

    def _new_sample(self, ch: str, t: float, info: Mapping[str, Any] | None) -> tuple[bool, float]:
        """Return (is_new_sample, sample_t) for channel ``ch``."""
        if info is None:
            # No acquisition bookkeeping supplied: the call is taken as a new
            # sample at ``t`` (the quality flag still rejects ``stale``).
            return True, t
        try:
            sample_t = float(info.get("sample_t", float("nan")))
        except (TypeError, ValueError):
            sample_t = float("nan")
        fresh = bool(info.get("fresh", False))
        if not math.isfinite(sample_t):
            return fresh, (t if fresh else float("nan"))
        seen = self._seen_sample_t.get(ch)
        return (fresh or seen is None or sample_t > seen + 1e-9), sample_t

    def condition(
        self,
        t: float,
        obs: Mapping[str, float],
        quality: Mapping[str, str] | None = None,
        sample_info: Mapping[str, Mapping[str, Any]] | None = None,
    ) -> dict[str, float]:
        quality = quality or {}
        t = float(t)
        out: dict[str, float] = {}
        for ch in self.channels:
            raw = obs.get(ch, float("nan"))
            try:
                val = float(raw)
            except (TypeError, ValueError):
                val = float("nan")
            q = str(quality.get(ch, "good"))
            info = None if sample_info is None else sample_info.get(ch)
            is_new, sample_t = self._new_sample(ch, t, info)
            if is_new and math.isfinite(sample_t):
                self._seen_sample_t[ch] = sample_t
            input_ok = math.isfinite(val) and q in VALID_QUALITIES
            accepted = bool(is_new and input_ok)
            if accepted:
                self._last_value[ch] = val
                self._last_valid_t[ch] = sample_t if math.isfinite(sample_t) else t
            if is_new:
                self._last_new_accepted[ch] = accepted
            # "valid": the current input is the accepted sample itself or a
            # re-delivery of it (whatever flag the re-delivery carries);
            # "held": the current input is an invalid sample or a re-delivery
            # of an invalid sample, and the remembered value is substituted.
            current_is_accepted = accepted or (not is_new and self._last_new_accepted.get(ch, False))
            t_valid = self._last_valid_t.get(ch)
            age = (t - t_valid) if t_valid is not None else float("nan")
            if t_valid is not None and age <= self.max_hold_s + 1e-9:
                self.status[ch] = "valid" if current_is_accepted else "held"
                out[ch] = self._last_value[ch]
            else:
                self.status[ch] = "unavailable"
                out[ch] = float("nan")
            self._record[ch] = {
                "raw": val,
                "quality": q,
                "sample_t": sample_t,
                "new_sample": bool(is_new),
                "accepted": accepted,
                "last_valid_t": float(t_valid) if t_valid is not None else float("nan"),
                "sample_age_s": float(age),
                "value": out[ch],
                "status": self.status[ch],
                "available": self.status[ch] != "unavailable",
                "configured": (None if info is None else bool(info.get("configured", True))),
            }
        return out

    def record(self) -> dict[str, dict[str, Any]]:
        """Per-channel details of the last :meth:`condition` call (for logging)."""
        return {ch: dict(v) for ch, v in self._record.items()}

    def all_available(self) -> bool:
        return all(s != "unavailable" for s in self.status.values())
