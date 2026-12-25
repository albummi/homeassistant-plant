"""Adaptive fork acceptance, 2026-12-25."""

from datetime import timedelta
from types import SimpleNamespace

import pytest
from homeassistant.util import dt as dt_util

from custom_components.plant.adaptive import reading
from custom_components.plant.balance import MEDIA, Budget, demand
from custom_components.plant.const import FLOW_PLANT_INFO, FLOW_SENSOR_MOISTURE

CFG = {
    "mode": "hybrid",
    "medium": "soil",
    "litres": 2,
    "capacity": 0,
    "baseline": 50,
    "size": 1,
    "growth": 1,
}


def test_climate():
    base = demand(CFG, 20, 50, 10000)
    assert demand(CFG, 30, 50, 10000) > base > demand(CFG, 20, 80, 10000)
    assert demand(CFG, 20, 50, 0) < base == demand(CFG, 20, 50, 10000)
    assert demand(CFG, 20, 50, 200000) == demand(CFG, 20, 50, 20000)
    assert demand(CFG, 20, 101, 0) is None
    assert demand(CFG, 20, 60, None) is None
    assert demand(CFG, None, None, 10000, 1) == 50
    assert demand(CFG | {"growth": 0.5}, 20, 50, 10000) == base / 2
    assert len({demand(CFG | {"medium": m}, 20, 50, 10000) for m in MEDIA}) >= 5
    assert MEDIA["reservoir"][:2] == (1000, 0.1)


def test_balance():
    b = Budget()
    b.advance(1000, 240)
    b.water(1000, 100)
    b.advance(4600, 240)
    assert b.reserve == 90
    b.water(4600, 100, 5, "too_dry")
    b.water(4601, 100, 5, "too_dry")
    assert b.reserve == 95 and b.factor == 1.1 and b.calibrated
    b.advance(14600, 240)
    assert b.reserve == 95 and b.uncertain
    for i in range(100):
        b.water(15000 + i * 500, 100, 20, "too_dry")
    assert b.factor == 2 and b.reserve == 100
    for i in range(100):
        b.water(70000 + i * 500, 100, 20, "still_wet")
    assert b.factor == 0.5
    b.advance(15500, 10000)
    b.advance(17000, 10000)
    assert b.reserve == 0


def test_trend():
    b = Budget()
    for hour in range(7):
        b.advance(3600 * hour, 100, 60 - hour)
    assert b.factor == 1.03 and b.reserve is None
    b.advance(86400, 100, 10)
    assert b.factor == 1.03


def test_reading():
    now = dt_util.utcnow()

    def sample(x, unit, kind, age=0):
        return reading(
            SimpleNamespace(
                state=x,
                attributes={"unit_of_measurement": unit},
                last_reported=now - timedelta(hours=age),
            ),
            now,
            kind,
        )

    assert sample(68, "°F", "temperature") == 20
    assert sample(30, "°C", "temperature", 3) is None
    assert sample("nan", "%", "percent") is None
    assert sample(100, "ml", "percent") is None
    assert sample(185, "μmol/s⋅m²", "light") == pytest.approx(10000)
    assert sample(15.984, "mol/m²", "light") == pytest.approx(10000)


async def test_lifecycle(hass, init_integration):
    entry = init_integration
    assert entry.runtime_data.plant.reserve is None

    async def configure(mode):
        flow = hass.config_entries.options
        menu = await flow.async_init(entry.entry_id)
        form = await flow.async_configure(menu["flow_id"], {"next_step_id": "adaptive"})
        assert form["step_id"] == "adaptive"
        result = await flow.async_configure(form["flow_id"], CFG | {"mode": mode})
        assert result["type"] == "create_entry"
        await hass.async_block_till_done()
        return entry.runtime_data.plant.reserve

    sensor = await configure("virtual")
    uid = sensor.entity_id
    assert sensor.native_value is None

    async def water(**kw):
        await hass.services.async_call(
            "plant",
            "mark_cared",
            dict(entity_id=entry.runtime_data.plant.entity_id, care="water", **kw),
            blocking=True,
        )

    await water(date=str(dt_util.now().date() - timedelta(days=1)))
    assert sensor.native_value is None
    await water()
    assert sensor.native_value == 100
    await water(water_ml=20, feedback="too_dry")
    assert sensor.b.factor == 1
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    sensor = entry.runtime_data.plant.reserve
    assert sensor.entity_id == uid and sensor.native_value == 100
    sensor = await configure("hybrid")
    moisture = entry.data[FLOW_PLANT_INFO][FLOW_SENSOR_MOISTURE]
    hass.states.async_set(moisture, "70", {"unit_of_measurement": "%"})
    await sensor.tick(dt_util.utcnow())
    assert sensor.extra_state_attributes["source"] == "sensor"
    assert sensor.extra_state_attributes["check"] == "ok"
    hass.states.async_set(moisture, "unavailable")
    sensor = await configure("sensor")
    assert sensor.extra_state_attributes["source"] == "unavailable"
    assert await configure("off") is None


async def test_reservoir_without_probe(hass, init_integration_no_sensors):
    entry = init_integration_no_sensors
    cfg = CFG | {
        "medium": "reservoir",
        "mode": "virtual",
        "vpd_source": "sensor.air",
        "light_source": "sensor.par",
    }
    hass.states.async_set("sensor.air", "1", {"unit_of_measurement": "kPa"})
    hass.states.async_set("sensor.par", "185", {"unit_of_measurement": "μmol/s⋅m²"})
    hass.config_entries.async_update_entry(entry, options={"adaptive": cfg})
    await hass.async_block_till_done()
    sensor = entry.runtime_data.plant.reserve
    sensor.water(None, None)
    assert sensor.extra_state_attributes["estimated_ml"] == 2000
    assert sensor.extra_state_attributes["days"] == 36
    sensor.b.reserve = 180
    await sensor.tick(dt_util.utcnow())
    assert sensor.extra_state_attributes["check"] == "check"
    assert sensor.extra_state_attributes["suggested_ml"] is None
    sensor.b.watered -= 600
    sensor.water(10, "still_wet")
    assert sensor.extra_state_attributes["suggested_ml"] == 1810
    hass.states.async_set("sensor.air", "unknown")
    await sensor.tick(dt_util.utcnow())
    assert sensor.extra_state_attributes["suggested_ml"] is None
    assert sensor.extra_state_attributes["check"] == "unknown"


def test_volume_feedback():
    b = Budget()
    b.advance(1000, 240)
    b.water(1000, 100)
    b.advance(4600, 240)
    b.water(4600, 100, 15, "optimal")
    assert b.factor == 1.1 and b.reserve == 100
