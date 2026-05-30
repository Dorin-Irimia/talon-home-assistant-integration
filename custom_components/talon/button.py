"""Button entities pentru TALON — acțiuni rapide (refresh, mark-as-done)."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, MANUFACTURER
from .coordinator import TalonCoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: TalonCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([TalonRefreshButton(coordinator)])


class TalonRefreshButton(ButtonEntity):
    """Buton pentru refresh manual al datelor TALON."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:refresh"
    _attr_name = "Refresh date TALON"

    def __init__(self, coordinator: TalonCoordinator) -> None:
        self.coordinator = coordinator
        self._attr_unique_id = f"{coordinator.entry.entry_id}_refresh_button"

    @property
    def device_info(self):
        return {
            "identifiers": {(DOMAIN, self.coordinator.entry.entry_id)},
            "name": "TALON",
            "manufacturer": MANUFACTURER,
        }

    async def async_press(self) -> None:
        await self.coordinator.async_request_refresh()
