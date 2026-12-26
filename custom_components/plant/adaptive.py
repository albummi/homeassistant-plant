"""Adaptive fork 2026-12-25. Local reserve sensor and care bridge."""

from dataclasses import asdict
from datetime import timedelta

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .balance import Budget, demand, seasonal_factor, valid, water_space
from .const import (
    DEFAULT_LUX_TO_PPFD,
    DOMAIN,
    FLOW_PLANT_INFO,
    FLOW_SENSOR_CO2,
    FLOW_SENSOR_HUMIDITY,
    FLOW_SENSOR_ILLUMINANCE,
    FLOW_SENSOR_MOISTURE,
    FLOW_SENSOR_TEMPERATURE,
    PPFD_SOURCE_UNIT_FACTORS,
    UNIT_DLI,
    UNIT_TOTAL_LIGHT_INTEGRAL,
)


def storage(hass, entry):
    return Store(hass, 1, f"plant.budget.{entry.entry_id}")


def reading(state, now, kind):
    if (
        state is None
        or not 0 <= (now - state.last_reported).total_seconds() <= 7200
        or state.attributes.get("restored")
    ):
        return None
    try:
        x = float(state.state)
    except (ValueError, TypeError):
        return None
    unit = state.attributes.get("unit_of_measurement")
    if kind == "temperature":
        if unit == "°F":
            x = (x - 32) / 1.8
        elif unit == "K":
            x -= 273.15
        elif unit != "°C":
            return None
        return x if valid(x, -10, 55) else None
    if kind == "light":
        if unit in PPFD_SOURCE_UNIT_FACTORS:
            x *= PPFD_SOURCE_UNIT_FACTORS[unit] * 1e6 / DEFAULT_LUX_TO_PPFD
        elif unit in (UNIT_DLI, UNIT_TOTAL_LIGHT_INTEGRAL):
            x *= 1e6 / 86400 / DEFAULT_LUX_TO_PPFD
        elif unit != "lx":
            return None
        return x if valid(x, 0, 200000) else None
    expected, limit = {
        "co2": ("ppm", 10000),
        "vpd": ("kPa", 10),
        "percent": ("%", 100),
    }[kind]
    return x if unit == expected and valid(x, 0, limit) else None


class Reserve(SensorEntity):
    """Keep the estimate separate from the plant moisture meter."""

    _attr_has_entity_name = True
    _attr_translation_key = "estimated_reserve"
    _attr_native_unit_of_measurement = "%"
    _attr_should_poll = False
    _attr_icon = "mdi:watering-can-outline"

    def __init__(self, entry, plant):
        self.entry = entry
        self.plant = plant
        self.cfg = plant.adaptive
        self._attr_unique_id = f"{entry.entry_id}_estimated_reserve"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, plant.unique_id)}, name=plant.name
        )
        self.capacity, self.dead, self.threshold = water_space(self.cfg)
        self.b = Budget()

    @callback
    def async_entity_id_changed(self, old_entity_id: str) -> None:
        """Subscriptions use external sources and storage uses entry_id."""
        if (parent := getattr(super(), "async_entity_id_changed", None)) is not None:
            parent(old_entity_id)

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.store = storage(self.hass, self.entry)
        saved = await self.store.async_load()
        if isinstance(saved, dict) and saved.get("profile") == self.profile:
            try:
                restored = Budget(**saved["budget"])
                if (
                    all(
                        value is None
                        or isinstance(value, bool)
                        or valid(value, 0, 1e12)
                        for value in asdict(restored).values()
                    )
                    and (
                        restored.reserve is None
                        or valid(restored.reserve, 0, self.capacity)
                    )
                    and all(
                        type(flag) is bool
                        for flag in (
                            restored.uncertain,
                            restored.calibrated,
                            restored.full_start,
                        )
                    )
                    and all(
                        x is None or valid(x, 0.000001, 1e7)
                        for x in (restored.rate, restored.average)
                    )
                    and valid(restored.last, 0, dt_util.utcnow().timestamp())
                    and valid(restored.factor, 0.1, 3)
                    and valid(restored.watered, 0, dt_util.utcnow().timestamp())
                    and valid(restored.used, 0, 1e12)
                    and valid(restored.since, 0, 1e12)
                    and valid(restored.samples, 0, 1e9)
                ):
                    self.b = restored
            except (TypeError, KeyError, ValueError):
                self.b = Budget()
        self.b.lower = self.cfg.get("learn_min", 0.5)
        self.b.upper = self.cfg.get("learn_max", 2)
        self.b.reference = self.cfg.get("trend_reference", 4)
        self.b.adjust(1)
        # Discard partial learning windows on reload or sensor replacement.
        self.b.anchor = None
        self.probe = None
        self.plant.reserve = self
        moisture = self.entry.data[FLOW_PLANT_INFO].get(FLOW_SENSOR_MOISTURE)
        if moisture:
            self.async_on_remove(
                async_track_state_change_event(
                    self.hass, [moisture], self.moisture_changed
                )
            )
        self.sample(dt_util.utcnow())
        self.async_on_remove(
            async_track_time_interval(self.hass, self.tick, timedelta(minutes=15))
        )

    @property
    def profile(self):
        return [self.cfg["medium"], self.capacity]

    def snapshot(self):
        return {"profile": self.profile, "budget": asdict(self.b)}

    async def async_will_remove_from_hass(self):
        self.plant.reserve = None
        await self.store.async_save(self.snapshot())
        await super().async_will_remove_from_hass()

    async def moisture_changed(self, event):
        if self.plant.reserve is self:
            self.sample(dt_util.utcnow())
            self.async_write_ha_state()

    def water(self, amount, feedback):
        now = dt_util.utcnow()
        self.sample(now)
        self.b.water(now.timestamp(), self.capacity, amount, feedback)
        self.sample(now)
        self.async_write_ha_state()

    def sample(self, now):
        info = self.entry.data[FLOW_PLANT_INFO]

        def get(key, kind):
            entity = self.cfg.get(key) or info.get(key)
            return reading(self.hass.states.get(entity), now, kind) if entity else None

        moisture = get(FLOW_SENSOR_MOISTURE, "percent")
        temp = get(FLOW_SENSOR_TEMPERATURE, "temperature")
        humidity = get(FLOW_SENSOR_HUMIDITY, "percent")
        light = get("light_source", "light")
        if light is None:
            light = get(FLOW_SENSOR_ILLUMINANCE, "light")
        rate = demand(self.cfg, temp, humidity, light, get("vpd_source", "vpd"))
        season = seasonal_factor(
            dt_util.as_local(now).date(),
            self.hass.config.latitude,
            self.cfg.get("automatic_season", False),
        )
        if rate is not None:
            rate *= season
        b = self.b
        if self.probe != info.get(FLOW_SENSOR_MOISTURE):
            self.probe = info.get(FLOW_SENSOR_MOISTURE)
            b.anchor = None
        mode = self.cfg["mode"]
        b.advance(
            now.timestamp(),
            rate,
            (
                moisture
                if mode == "hybrid" and self.cfg["medium"] not in ("leca", "reservoir")
                else None
            ),
        )
        level = None if b.reserve is None else 100 * b.reserve / self.capacity
        self._attr_native_value = None if level is None else round(level)
        source = "estimate"
        status = "unknown"
        days = None
        # A root-zone moisture probe cannot establish the remaining tank water.
        # Keep measured soil checks in sensor-only mode; virtual/hybrid tanks
        # must use the tank estimate, while the original soil meter stays intact.
        tank = self.cfg["medium"] in ("leca", "reservoir")
        if moisture is not None and (not tank or mode == "sensor"):
            source = "sensor"
            limit = self.plant.min_moisture
            try:
                minimum = float(limit.native_value)
            except (TypeError, ValueError, AttributeError):
                minimum = None
            if valid(minimum, 0, 100):
                status = "check" if moisture <= minimum else "ok"
        elif mode == "sensor":
            source = "unavailable"
        elif level is not None and rate is not None and not b.uncertain:
            remaining = b.reserve - self.capacity * self.threshold
            status = "check" if remaining <= 0 else "ok"
            days = max(0, remaining / ((b.average or rate) * b.factor))
            if days > 365:
                days = None
        confident = (
            b.calibrated and not b.uncertain and rate is not None and level is not None
        )
        self._attr_extra_state_attributes = {
            "source": source,
            "season_factor": round(season, 3),
            "learning_factor": round(b.factor, 3),
            "usable_capacity_ml": round(self.capacity),
            "check_percent": round(100 * self.threshold, 1),
            "uncertain": b.uncertain,
            "estimated_tank_ml": (
                round(self.dead + b.reserve)
                if b.reserve is not None and self.cfg["medium"] in ("leca", "reservoir")
                else None
            ),
            "reserve_source": "estimate",
            "mode": mode,
            "check": status,
            "confidence": "medium" if confident else "low",
            "estimated_ml": None if level is None else round(b.reserve),
            "consumption_ml_day": (
                None if rate is None else round((b.average or rate) * b.factor, 1)
            ),
            "suggested_ml": (
                round(self.capacity - b.reserve)
                if confident and status == "check" and source == "estimate"
                else None
            ),
            "days": None if days is None else round(days, 1),
            "next_check": (
                None if days is None else (now + timedelta(days=days)).isoformat()
            ),
            "co2_ppm": get(FLOW_SENSOR_CO2, "co2"),
        }
        self.store.async_delay_save(self.snapshot, 5)

    async def tick(self, now):
        self.sample(now)
        self.async_write_ha_state()
        attrs = self._attr_extra_state_attributes
        tasks = self.plant.care_tasks
        lead = self.plant.care_settings.water_lead_days
        if (
            tasks
            and lead
            and attrs["confidence"] == "medium"
            and attrs["days"] is not None
            and attrs["days"] <= lead
        ):
            await tasks.async_water_predicted(
                dt_util.as_local(dt_util.parse_datetime(attrs["next_check"])).date(),
                now,
                estimated=True,
            )
