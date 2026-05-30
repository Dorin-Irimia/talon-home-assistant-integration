"""Binary sensors pentru TALON."""
from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, MANUFACTURER, MODULE_EVENTS, MODULE_DOCUMENTS, MODULE_VEHICLES, MODULE_BUDGET
from .coordinator import TalonCoordinator


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: TalonCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[BinarySensorEntity] = []

    if coordinator.is_enabled(MODULE_EVENTS):
        entities.append(TalonHasOverdueBinary(coordinator))
    if coordinator.is_enabled(MODULE_DOCUMENTS):
        entities.append(TalonHasExpiringDocsBinary(coordinator))
    if coordinator.is_enabled(MODULE_BUDGET):
        entities.append(TalonBudgetExceededBinary(coordinator))
        entities.append(TalonShoppingExceedsBudgetBinary(coordinator))

    if coordinator.is_enabled(MODULE_VEHICLES):
        for v in coordinator.data.get("vehicles", []) or []:
            vid = v.get("id")
            if vid:
                entities.append(TalonVehicleAvailableBinary(coordinator, vid))
                entities.append(TalonVehicleHasAlertsBinary(coordinator, vid))

    async_add_entities(entities)


class _TalonBinaryBase(BinarySensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator: TalonCoordinator) -> None:
        self.coordinator = coordinator
        self._entry = coordinator.entry

    async def async_added_to_hass(self):
        self.async_on_remove(
            self.coordinator.async_add_listener(self.async_write_ha_state)
        )

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success

    @property
    def device_info(self) -> dict[str, Any]:
        return {
            "identifiers": {(DOMAIN, self._entry.entry_id)},
            "name": "TALON",
            "manufacturer": MANUFACTURER,
        }


class TalonHasOverdueBinary(_TalonBinaryBase):
    _attr_icon = "mdi:alert"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_name = "Are restanțe"
        self._attr_unique_id = f"{coordinator.entry.entry_id}_has_overdue"

    @property
    def is_on(self) -> bool:
        return int(
            (self.coordinator.data.get("computed") or {}).get("overdue_count", 0)
        ) > 0


class TalonHasExpiringDocsBinary(_TalonBinaryBase):
    _attr_icon = "mdi:file-alert"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_name = "Documente care expiră"
        self._attr_unique_id = f"{coordinator.entry.entry_id}_has_expiring_docs"

    @property
    def is_on(self) -> bool:
        return int(
            (self.coordinator.data.get("computed") or {}).get(
                "expiring_documents_count", 0
            )
        ) > 0


class TalonBudgetExceededBinary(_TalonBinaryBase):
    _attr_icon = "mdi:cash-remove"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_name = "Buget depășit luna asta"
        self._attr_unique_id = f"{coordinator.entry.entry_id}_budget_exceeded"

    @property
    def is_on(self) -> bool:
        c = self.coordinator.data.get("computed") or {}
        # Considerăm depășit dacă cheltuielile > venituri (cashflow negativ).
        return c.get("total_expense", 0) > c.get("total_income", 0)


class TalonShoppingExceedsBudgetBinary(_TalonBinaryBase):
    _attr_icon = "mdi:cart-off"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_name = "Lista de cumpărături depășește bugetul"
        self._attr_unique_id = f"{coordinator.entry.entry_id}_shopping_exceeds_budget"

    @property
    def is_on(self) -> bool:
        c = self.coordinator.data.get("computed") or {}
        return c.get("available_after_shopping", 0) < 0


class _VehicleBinaryBase(_TalonBinaryBase):
    def __init__(self, coordinator, vehicle_id: str) -> None:
        super().__init__(coordinator)
        self._vehicle_id = vehicle_id

    @property
    def _vehicle(self) -> dict[str, Any] | None:
        for v in self.coordinator.data.get("vehicles", []) or []:
            if v.get("id") == self._vehicle_id:
                return v
        return None

    @property
    def device_info(self) -> dict[str, Any]:
        v = self._vehicle or {}
        return {
            "identifiers": {(DOMAIN, f"{self._entry.entry_id}_vehicle_{self._vehicle_id}")},
            "name": f"Vehicul {v.get('plate', self._vehicle_id)}",
            "manufacturer": MANUFACTURER,
            "via_device": (DOMAIN, self._entry.entry_id),
        }


class TalonVehicleAvailableBinary(_VehicleBinaryBase):
    _attr_icon = "mdi:car-key"

    def __init__(self, coordinator, vehicle_id: str) -> None:
        super().__init__(coordinator, vehicle_id)
        self._attr_name = "Disponibil"
        self._attr_unique_id = (
            f"{coordinator.entry.entry_id}_vehicle_{vehicle_id}_available"
        )

    @property
    def is_on(self) -> bool:
        v = self._vehicle
        return bool(v and v.get("isAvailable", True))


class TalonVehicleHasAlertsBinary(_VehicleBinaryBase):
    _attr_icon = "mdi:alert"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, coordinator, vehicle_id: str) -> None:
        super().__init__(coordinator, vehicle_id)
        self._attr_name = "Are alerte"
        self._attr_unique_id = (
            f"{coordinator.entry.entry_id}_vehicle_{vehicle_id}_has_alerts"
        )

    @property
    def is_on(self) -> bool:
        from .coordinator import _days_until

        v = self._vehicle or {}
        for field in ("itpDate", "rcaDate", "cascoDate", "rovDate"):
            d = _days_until(v.get(field))
            # Alert dacă a expirat sau expiră în mai puțin de 14 zile
            if d is not None and d <= 14:
                return True
        return False
