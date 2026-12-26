"""Adaptive fork acceptance, 2026-12-25."""

from dataclasses import asdict
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from homeassistant.util import dt as dt_util

from custom_components.plant.adaptive import reading
from custom_components.plant.balance import (
    MEDIA,
    Budget,
    demand,
    seasonal_factor,
    water_space,
)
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
    b.water(15000, 100, None, "too_dry")
    assert b.factor == 1.1 and b.reserve == 100
    for _ in range(100):
        b.adjust(1.1)
    assert b.factor == 2
    for _ in range(100):
        b.adjust(0.9)
    assert b.factor == 0.5
    b.advance(15500, 10000)
    b.advance(18000, 10000)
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
    sensor.b.used = 1820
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


def test_calendar_and_hydro():
    summer, winter = date(2028, 6, 21), date(2028, 12, 21)
    assert seasonal_factor(summer, 50, True) > 1 > seasonal_factor(winter, 50, True)
    assert seasonal_factor(winter, -50, True) > 1 > seasonal_factor(summer, -50, True)
    assert seasonal_factor(summer, 0, True) == seasonal_factor(summer, 60, False) == 1
    assert seasonal_factor(winter, 89, True) >= 0.8
    for medium in ("leca", "reservoir"):
        profile = CFG | {
            "medium": medium,
            "tank_ml": 800,
            "dead_ml": 100,
            "check_percent": 20,
        }
        assert water_space(profile) == (700, 100, 0.2)
        with pytest.raises(ValueError):
            water_space(profile | {"dead_ml": 800})
    assert water_space(CFG | {"tank_ml": 800, "dead_ml": 100}) == (400, 0, 0.25)


def test_learning_guards():
    b = Budget(lower=0.9, upper=1.01)
    for hour in range(25):
        b.advance(hour * 3600, 100, 70 - hour)
    assert b.factor == 1.01
    b.adjust(0.1)
    assert b.factor == 0.9
    for readings in (
        [60] * 6 + [54],
        [50, 49, 48, 59, 58, 57, 56],
        [60, 59, 58, None, 57, 56, 55],
    ):
        b = Budget()
        for hour, value in enumerate(readings):
            b.advance(hour * 3600, 100, value)
        assert b.factor == 1
    b.water(22000, 100)
    b.advance(23000, 100)
    b.water(23000, 100, 50, "too_dry")
    assert not b.calibrated and b.factor == 1
    b.advance(24000, float("nan"))
    assert b.uncertain and b.rate is None
    b.water(25000, 100, float("nan"))
    assert b.watered == 23000


async def test_cold_start(hass, hass_storage, mock_config_entry_no_sensors):
    """Cold fixture with only persisted data, no existing entity or live event."""
    entry = mock_config_entry_no_sensors
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(entry, options={"adaptive": CFG})
    now = dt_util.utcnow().timestamp()
    b = Budget(
        last=now - 10800,
        rate=80,
        reserve=230,
        watered=now - 12000,
        factor=1.2,
        calibrated=True,
    )
    key = f"plant.budget.{entry.entry_id}"
    hass_storage[key] = {
        "version": 1,
        "minor_version": 1,
        "key": key,
        "data": {"profile": ["soil", 400], "budget": asdict(b)},
    }
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    plant = entry.runtime_data.plant
    sensor = plant.reserve
    assert sensor.b.watered == b.watered and sensor.b.factor == 1.2
    assert sensor.b.reserve == 230 and sensor.b.uncertain
    assert sensor.extra_state_attributes["suggested_ml"] is None
    assert (
        hass.states.get(plant.entity_id).attributes["estimated_reserve_entity"]
        == sensor.entity_id
    )
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_hydro_options(hass, init_integration_no_sensors):
    entry = init_integration_no_sensors
    flow = hass.config_entries.options
    menu = await flow.async_init(entry.entry_id)
    fid = menu["flow_id"]
    await flow.async_configure(fid, {"next_step_id": "adaptive"})
    data = CFG | {
        "medium": "leca",
        "tank_ml": 600,
        "dead_ml": 600,
        "automatic_season": True,
        "vpd_source": "sensor.vpd",
        "light_source": "sensor.light",
    }
    form = await flow.async_configure(fid, data)
    assert form["errors"] == {"dead_ml": "tank_capacity"}
    hass.states.async_set("sensor.vpd", "1", {"unit_of_measurement": "kPa"})
    hass.states.async_set("sensor.light", "10000", {"unit_of_measurement": "lx"})
    result = await flow.async_configure(fid, data | {"dead_ml": 100})
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    plant = entry.runtime_data.plant
    sensor = plant.reserve
    assert sensor.capacity == 500
    await hass.services.async_call(
        "plant",
        "mark_cared",
        {"entity_id": plant.entity_id, "care": "water"},
        blocking=True,
    )
    assert sensor.extra_state_attributes["estimated_tank_ml"] == 600
    sensor.b.reserve = 150
    await sensor.tick(dt_util.utcnow())
    assert sensor.extra_state_attributes["check"] == "check"
    assert sensor.extra_state_attributes["estimated_tank_ml"] == 250
    sensor.b.watered -= 3600
    plant.care_events["water"].report()
    assert sensor.b.uncertain and sensor.native_value == 30
    await hass.services.async_call(
        "plant",
        "mark_cared",
        {
            "entity_id": plant.entity_id,
            "care": "water",
            "water_ml": 600,
            "feedback": "optimal",
        },
        blocking=True,
    )
    event = hass.states.get(plant.care_events["water"].entity_id)
    assert (
        event.attributes["water_ml"] == 600
        and event.attributes["feedback"] == "optimal"
    )
    assert sensor.native_value == 100 and not sensor.b.uncertain
    assert sensor.extra_state_attributes["season_factor"] == round(
        seasonal_factor(dt_util.now().date(), hass.config.latitude, True), 3
    )



@pytest.mark.parametrize("medium", ["leca", "reservoir"])
async def test_tank_check_not_masked_by_soil_probe(hass, init_integration, medium):
    """A wet root zone is not proof that usable tank water remains."""
    entry = init_integration
    cfg = CFG | {
        "medium": medium,
        "mode": "hybrid",
        "tank_ml": 600,
        "dead_ml": 100,
        "vpd_source": "sensor.adaptive_vpd",
        "light_source": "sensor.adaptive_light",
    }
    hass.states.async_set(
        "sensor.adaptive_vpd", "1", {"unit_of_measurement": "kPa"}
    )
    hass.states.async_set(
        "sensor.adaptive_light", "10000", {"unit_of_measurement": "lx"}
    )
    hass.config_entries.async_update_entry(entry, options={"adaptive": cfg})
    await hass.async_block_till_done()
    plant = entry.runtime_data.plant
    sensor = plant.reserve
    moisture = entry.data[FLOW_PLANT_INFO][FLOW_SENSOR_MOISTURE]
    hass.states.async_set(moisture, "70", {"unit_of_measurement": "%"})
    await hass.async_block_till_done()
    sensor.water(None, None)
    sensor.b.reserve = 10
    await sensor.tick(dt_util.utcnow())
    assert sensor.extra_state_attributes["source"] == "estimate"
    assert sensor.extra_state_attributes["check"] == "check"
    assert sensor.extra_state_attributes["days"] == 0
    assert sensor.extra_state_attributes["estimated_tank_ml"] == 110

    hass.config_entries.async_update_entry(
        entry, options={"adaptive": cfg | {"mode": "sensor"}}
    )
    await hass.async_block_till_done()
    sensor = entry.runtime_data.plant.reserve
    await sensor.tick(dt_util.utcnow())
    assert sensor.extra_state_attributes["source"] == "sensor"
    assert sensor.extra_state_attributes["check"] == "ok"
