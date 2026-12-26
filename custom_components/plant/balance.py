"""Local water budget. Adaptive fork 2026-12-25."""

from dataclasses import dataclass
from math import cos, exp, isfinite, pi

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


def seasonal_factor(day, latitude, enabled):
    """2026-12-26. Smooth annual proxy for day length, mirrored south of the equator."""
    if not enabled or not valid(latitude, -90, 90):
        return 1.0
    start = day.replace(month=1, day=1)
    year = (start.replace(year=start.year + 1) - start).days
    amplitude = 0.2 * max(-1, min(1, latitude / 50))
    return 1 + amplitude * cos(2 * pi * ((day - start).days - 171) / year)


def water_space(cfg):
    """Available water excluding inaccessible volume below the intake."""
    medium = cfg["medium"]
    density, fraction, _ = MEDIA[medium]
    gross = cfg["litres"] * (cfg["capacity"] or density)
    dead = 0
    if medium in ("leca", "reservoir"):
        # A measured tank replaces, never adds to, nominal substrate capacity.
        gross = cfg.get("tank_ml", 0) or gross
        dead = cfg.get("dead_ml", 0)
    if not valid(gross, 0.001, 1000000) or not valid(dead, 0, gross) or gross <= dead:
        raise ValueError("Invalid usable water capacity")
    return gross - dead, dead, (cfg.get("check_percent", 0) / 100 or fraction)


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

    previous: float | None = None
    samples: int = 0
    learned_at: float | None = None
    lower: float = 0.5
    upper: float = 2
    reference: float = 4
    full_start: bool = False

    def advance(self, now, rate, moisture=None):
        """Integrate only contiguous samples. Learn direction over six hours."""
        if not valid(now, 0, 1e12):
            return
        if not valid(rate, 0, 1e7):
            rate = None
        if not valid(moisture, 0, 100):
            moisture = None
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
        # Never learn from a refill, discontinuity or isolated pair of samples.
        if moisture is None or rate is None:
            self.anchor = self.previous = None
            self.samples = 0
            return
        if (
            self.anchor is None
            or self.previous is None
            or moisture > self.previous + 1
            or self.previous - moisture > 6
        ):
            self.anchor, self.since = moisture, now
            self.samples = 1
        elif dt > 0 and moisture != self.previous:
            self.samples += 1
        self.previous = moisture
        elapsed = now - self.since
        if elapsed >= 21600:
            drop = (self.anchor - moisture) * 21600 / elapsed
            ready = self.learned_at is None or now - self.learned_at >= 86400
            if ready and self.samples >= 4 and 1 <= drop <= 12 and not self.uncertain:
                ratio = drop / self.reference
                if abs(ratio - 1) > 0.2:
                    self.adjust(1.03 if ratio > 1 else 0.97)
                    self.learned_at = now
            self.anchor, self.since = moisture, now
            self.samples = 1

    def adjust(self, multiplier):
        self.factor = min(self.upper, max(self.lower, self.factor * multiplier))

    def water(self, now, capacity, amount=None, feedback=None):
        """Debounce repeated reports. No amount means a full refill."""
        if not valid(now, self.last, 1e12) or not valid(capacity, 0.001, 1e6):
            return
        if amount is not None and not valid(amount, 0.1, 1e6):
            return
        if self.watered and now - self.watered < 300:
            return
        # Only compare volumes when the user confirms an optimal cycle.
        if (
            feedback == "optimal"
            and amount is not None
            and self.full_start
            and amount <= capacity
            and not self.uncertain
            and self.used >= capacity * 0.1
        ):
            self.adjust(max(0.9, min(1.1, amount / self.used)))
        if (
            self.watered
            and feedback in ("optimal", "too_dry", "still_wet")
            and not self.uncertain
            and self.reserve is not None
            and self.used >= capacity * 0.05
        ):
            self.adjust({"optimal": 1, "too_dry": 1.1, "still_wet": 0.9}[feedback])
            self.calibrated = True
        if amount is None or amount >= capacity:
            self.reserve = capacity
            self.uncertain = False
        elif self.reserve is not None:
            self.reserve = min(capacity, self.reserve + amount)
        self.full_start = (
            amount is None
            or amount >= capacity
            or (feedback == "optimal" and self.reserve == capacity)
        )
        self.used = 0
        self.watered = now
        self.anchor = None
