"""Number entities — permit setarea kilometrajului direct din HA."""
from __future__ import annotations

from typing import Any

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, MANUFACTURER, MODULE_VEHICLES
from .coordinator import TalonCoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: TalonCoordinator = hass.data[DOMAIN][entry.entry_id]
    if not coordinator.is_enabled(MODULE_VEHICLES):
        return
    entities = [
        TalonVehicleKmNumber(coordinator, v["id"])
        for v in coordinator.data.get("vehicles", []) or []
        if v.get("id")
    ]
    async_add_entities(entities)


class TalonVehicleKmNumber(NumberEntity):
    _attr_has_entity_name = True
    _attr_icon = "mdi:counter"
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 0
    _attr_native_max_value = 9_999_999
    _attr_native_step = 1
    _attr_native_unit_of_measurement = "km"
    _attr_name = "Setează kilometraj"

    def __init__(self, coordinator: TalonCoordinator, vehicle_id: str) -> None:
        self.coordinator = coordinator
        self._vehicle_id = vehicle_id
        self._attr_unique_id = (
            f"{coordinator.entry.entry_id}_vehicle_{vehicle_id}_set_km"
        )

    async def async_added_to_hass(self):
        self.async_on_remove(
            self.coordinator.async_add_listener(self.async_write_ha_state)
        )

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success

    @property
    def _vehicle(self) -> dict[str, Any] | None:
        for v in self.coordinator.data.get("vehicles", []) or []:
            if v.get("id") == self._vehicle_id:
                return v
        return None

    @property
    def native_value(self) -> float | None:
        v = self._vehicle
        return float(v.get("km")) if v and v.get("km") is not None else None

    @property
    def device_info(self):
        v = self._vehicle or {}
        return {
            "identifiers": {(DOMAIN, f"{self.coordinator.entry.entry_id}_vehicle_{self._vehicle_id}")},
            "name": f"Vehicul {v.get('plate', self._vehicle_id)}",
            "manufacturer": MANUFACTURER,
            "via_device": (DOMAIN, self.coordinator.entry.entry_id),
        }

    async def async_set_native_value(self, value: float) -> None:
        new_km = int(value)
        await self.coordinator.client.update_vehicle(
            self._vehicle_id, {"km": new_km}
        )
        await self.coordinator.async_request_refresh()
