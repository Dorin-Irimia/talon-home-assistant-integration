"""Select entities — selector pentru locuința implicită."""
from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, MANUFACTURER, CONF_HOUSEHOLD_ID
from .coordinator import TalonCoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: TalonCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([TalonHouseholdSelect(coordinator)])


class TalonHouseholdSelect(SelectEntity):
    """Permite schimbarea locuinței active fără re-config."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:home-group"
    _attr_name = "Locuință activă"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: TalonCoordinator) -> None:
        self.coordinator = coordinator
        self._attr_unique_id = f"{coordinator.entry.entry_id}_household_select"

    async def async_added_to_hass(self):
        self.async_on_remove(
            self.coordinator.async_add_listener(self.async_write_ha_state)
        )

    @property
    def options(self) -> list[str]:
        return [h.get("name", h.get("id", "?")) for h in self.coordinator.data.get("households", [])]

    @property
    def current_option(self) -> str | None:
        for h in self.coordinator.data.get("households", []):
            if h.get("id") == self.coordinator.household_id:
                return h.get("name") or h.get("id")
        return None

    async def async_select_option(self, option: str) -> None:
        # Găsim ID-ul după nume
        for h in self.coordinator.data.get("households", []):
            if (h.get("name") or h.get("id")) == option:
                new_opts = {**self.coordinator.entry.options, CONF_HOUSEHOLD_ID: h.get("id")}
                self.hass.config_entries.async_update_entry(
                    self.coordinator.entry, options=new_opts
                )
                # Reload-ul se face automat prin update_listener din __init__.py
                return

    @property
    def device_info(self):
        return {
            "identifiers": {(DOMAIN, self.coordinator.entry.entry_id)},
            "name": "TALON",
            "manufacturer": MANUFACTURER,
        }
