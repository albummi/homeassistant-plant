"""Local water budget. Adaptive fork 2026-12-25."""

from dataclasses import dataclass
from math import exp, isfinite

# Available ml per litre, check fraction, relative demand.
MEDIA = {
    "soil": (200, 0.25, 1),
    "cactus": (100, 0.05, 0.45),
    "orchid": (120, 0.15, 1.15),
    "pon": (180, 0.2, 0.9),
    "leca": (90, 0.3, 0.85),
    "reservoir": (1000, 0.1, 1),
}


def valid(x, low, high):
    return type(x) in (float, int) and isfinite(x) and low <= x <= high


def demand(cfg, temperature, humidity, lux, vpd=None):
    """Instantaneous ml/day equivalent. Missing light is not darkness."""
    if not valid(vpd, 0, 10):
        if not valid(temperature, -10, 55) or not valid(humidity, 0, 100):
            return None
        vpd = (
            0.6108
            * exp(17.27 * temperature / (temperature + 237.3))
            * (1 - humidity / 100)
        )
    if not valid(lux, 0, 200000):
        return None
    climate = min(3, max(0.1, vpd)) * (0.25 + 1.5 * min(1, lux / 20000))
    return (
        cfg["baseline"]
        * cfg["growth"]
        * cfg["size"]
        * MEDIA[cfg["medium"]][2]
        * climate
    )


@dataclass
class Budget:
    reserve: float | None = None
    last: float = 0
    rate: float | None = None
    factor: float = 1
    watered: float = 0
    calibrated: bool = False
    anchor: float | None = None
    since: float = 0
    uncertain: bool = False
    average: float | None = None
    used: float = 0

    def advance(self, now, rate, moisture=None):
        """Integrate only contiguous samples. Learn direction over six hours."""
        dt = now - self.last
        if dt < 0:
            return
        if dt > 7200 or rate is None or self.rate is None:
            self.anchor = None
            self.average = None
            if self.reserve is not None:
                self.uncertain = True
        else:
            mean = (self.rate + rate) / 2
            if self.reserve is not None:
                loss = mean * self.factor * dt / 86400
                self.used += loss
                self.reserve = max(0, self.reserve - loss)
            self.average = (
                mean
                if self.average is None
                else self.average + (mean - self.average) * dt / 86400
            )
        self.last = now
        self.rate = rate
        if moisture is None or rate is None:
            self.anchor = None
        elif self.anchor is None or moisture > self.anchor + 2:
            self.anchor, self.since = moisture, now
        elif now - self.since >= 21600:
            drop = self.anchor - moisture
            if 0 < drop <= 12:
                self.adjust(1.03 if drop > 4 else 0.98)
            self.anchor, self.since = moisture, now

    def adjust(self, multiplier):
        self.factor = min(2, max(0.5, self.factor * multiplier))

    def water(self, now, capacity, amount=None, feedback=None):
        """Debounce repeated reports. No amount means a full refill."""
        if self.watered and now - self.watered < 300:
            return
        # Only compare volumes when the user confirms an optimal cycle.
        if (
            feedback == "optimal"
            and amount is not None
            and not self.uncertain
            and self.used >= capacity * 0.1
        ):
            self.adjust(max(0.9, min(1.1, amount / self.used)))
        if self.watered and feedback:
            self.adjust({"optimal": 1, "too_dry": 1.1, "still_wet": 0.9}[feedback])
            self.calibrated = True
        if amount is None or amount >= capacity:
            self.reserve = capacity
            self.uncertain = False
        elif self.reserve is not None:
            self.reserve = min(capacity, self.reserve + amount)
        self.used = 0
        self.watered = now
        self.anchor = None
