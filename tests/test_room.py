"""Adaptive fork area matching, 2026-12-25."""

from homeassistant.helpers import area_registry as ar, entity_registry as er

from custom_components.plant.config_flow import _merge_source_device
from custom_components.plant.const import FLOW_SENSOR_HUMIDITY


async def test_area(hass):
    office = ar.async_get(hass).async_create("Office").id
    registry = er.async_get(hass)

    def add(platform, uid):
        item = registry.async_get_or_create(
            "sensor", platform, uid, original_device_class="humidity"
        )
        registry.async_update_entity(item.entity_id, area_id=office)
        return item.entity_id

    def suggest(**values):
        return _merge_source_device(hass, {"source_area": office, **values}, {}, {})[
            0
        ].get(FLOW_SENSOR_HUMIDITY)

    add("plant", "loop")
    assert suggest() is None
    assert add("demo", "air") == suggest()
    assert suggest(**{FLOW_SENSOR_HUMIDITY: "sensor.manual"}) == "sensor.manual"
    add("demo", "other")
    assert suggest() is None
