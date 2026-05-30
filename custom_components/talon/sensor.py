"""Sensor entities pentru TALON.

Acoperă:
 - Buget: total, venituri, cheltuieli, rămas, cash/card, sold după shopping
 - Shopping: cost estimat, cost real, număr produse pe stări
 - Deadlines: next deadline, overdue count, expiring documents count
 - Per-vehicul: status, kilometraj, scadențe RCA/ITP/CASCO/Rovinietă, total cheltuieli
"""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CURRENCY_LEU
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER, MODULE_BUDGET, MODULE_SHOPPING, MODULE_VEHICLES, MODULE_EVENTS
from .coordinator import TalonCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: TalonCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[SensorEntity] = []

    if coordinator.is_enabled(MODULE_BUDGET):
        entities.extend(
            [
                TalonComputedSensor(coordinator, "total_budget", "Buget total", icon="mdi:scale-balance"),
                TalonComputedSensor(coordinator, "total_income", "Venituri luna", icon="mdi:cash-plus"),
                TalonComputedSensor(coordinator, "total_expense", "Cheltuieli luna", icon="mdi:cash-minus"),
                TalonComputedSensor(coordinator, "remaining_budget", "Buget rămas", icon="mdi:wallet"),
                TalonComputedSensor(coordinator, "available_after_shopping", "Disponibil după cumpărături", icon="mdi:cart-arrow-down"),
                TalonComputedSensor(coordinator, "cash_balance", "Sold cash", icon="mdi:cash"),
                TalonComputedSensor(coordinator, "card_balance", "Sold card", icon="mdi:credit-card"),
                TalonCashFlowSensor(coordinator),
                TalonSavingsSensor(coordinator),
            ]
        )

    if coordinator.is_enabled(MODULE_SHOPPING):
        entities.extend(
            [
                TalonShoppingSensor(coordinator, "estimatedCost", "Cost estimat listă cumpărături", "mdi:cart"),
                TalonShoppingSensor(coordinator, "actualCost", "Cost real cumpărături", "mdi:cart-check"),
                TalonShoppingCountSensor(coordinator, "plannedCount", "Produse planificate", "mdi:format-list-checks"),
                TalonShoppingCountSensor(coordinator, "boughtCount", "Produse cumpărate", "mdi:check-circle"),
            ]
        )

    if coordinator.is_enabled(MODULE_EVENTS):
        entities.extend(
            [
                TalonNextDeadlineSensor(coordinator),
                TalonOverdueCountSensor(coordinator),
                TalonUpcomingEventsSensor(coordinator),
                TalonExpiringDocsCountSensor(coordinator),
            ]
        )

    if coordinator.is_enabled(MODULE_VEHICLES):
        for vehicle in coordinator.data.get("vehicles", []) or []:
            vid = vehicle.get("id")
            if not vid:
                continue
            entities.extend(
                [
                    TalonVehicleStatusSensor(coordinator, vid),
                    TalonVehicleMileageSensor(coordinator, vid),
                    TalonVehicleDeadlineSensor(coordinator, vid, "itpDate", "ITP"),
                    TalonVehicleDeadlineSensor(coordinator, vid, "rcaDate", "RCA"),
                    TalonVehicleDeadlineSensor(coordinator, vid, "cascoDate", "CASCO"),
                    TalonVehicleDeadlineSensor(coordinator, vid, "rovDate", "Rovinietă"),
                    TalonVehicleExpensesSensor(coordinator, vid),
                ]
            )

    async_add_entities(entities)


# ---------- base ----------

class TalonEntity(CoordinatorEntity[TalonCoordinator]):
    """Bază — device unic pentru toate entitățile TALON."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: TalonCoordinator) -> None:
        super().__init__(coordinator)
        self._entry = coordinator.entry

    @property
    def device_info(self) -> dict[str, Any]:
        return {
            "identifiers": {(DOMAIN, self._entry.entry_id)},
            "name": "TALON",
            "manufacturer": MANUFACTURER,
            "model": "Cloud",
            "configuration_url": self._entry.data.get("api_url"),
        }


# ---------- generic computed ----------

class TalonComputedSensor(TalonEntity, SensorEntity):
    """Sensor care citește o cheie din coordinator.data['computed']."""

    _attr_native_unit_of_measurement = CURRENCY_LEU
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_device_class = SensorDeviceClass.MONETARY

    def __init__(self, coordinator, key: str, name: str, *, icon: str | None = None) -> None:
        super().__init__(coordinator)
        self._key = key
        self._attr_name = name
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{key}"
        if icon:
            self._attr_icon = icon

    @property
    def native_value(self):
        val = (self.coordinator.data.get("computed") or {}).get(self._key)
        return round(float(val), 2) if val is not None else None


class TalonCashFlowSensor(TalonComputedSensor):
    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "cash_flow", "Cashflow luna", icon="mdi:swap-vertical")

    @property
    def native_value(self):
        c = self.coordinator.data.get("computed") or {}
        return round(c.get("total_income", 0) - c.get("total_expense", 0), 2)


class TalonSavingsSensor(TalonComputedSensor):
    """Economii = max(0, venituri - cheltuieli) luna curentă."""

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator, "savings", "Economii luna", icon="mdi:piggy-bank")

    @property
    def native_value(self):
        c = self.coordinator.data.get("computed") or {}
        diff = c.get("total_income", 0) - c.get("total_expense", 0)
        return round(max(0.0, diff), 2)


# ---------- shopping ----------

class TalonShoppingSensor(TalonEntity, SensorEntity):
    _attr_native_unit_of_measurement = CURRENCY_LEU
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_device_class = SensorDeviceClass.MONETARY

    def __init__(self, coordinator, key: str, name: str, icon: str) -> None:
        super().__init__(coordinator)
        self._key = key
        self._attr_name = name
        self._attr_unique_id = f"{coordinator.entry.entry_id}_shopping_{key}"
        self._attr_icon = icon

    @property
    def native_value(self):
        s = self.coordinator.data.get("shopping_summary") or {}
        return round(float(s.get(self._key, 0) or 0), 2)


class TalonShoppingCountSensor(TalonEntity, SensorEntity):
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "buc"

    def __init__(self, coordinator, key: str, name: str, icon: str) -> None:
        super().__init__(coordinator)
        self._key = key
        self._attr_name = name
        self._attr_unique_id = f"{coordinator.entry.entry_id}_shopping_{key}_count"
        self._attr_icon = icon

    @property
    def native_value(self):
        s = self.coordinator.data.get("shopping_summary") or {}
        return int(s.get(self._key, 0) or 0)


# ---------- deadlines ----------

class TalonNextDeadlineSensor(TalonEntity, SensorEntity):
    _attr_icon = "mdi:calendar-clock"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_name = "Următoarea scadență"
        self._attr_unique_id = f"{coordinator.entry.entry_id}_next_deadline"

    @property
    def native_value(self):
        nxt = (self.coordinator.data.get("computed") or {}).get("next_deadline")
        if not nxt:
            return "Nimic în următoarele 60 zile"
        return f"{nxt['label']} (în {nxt['days']} zile)"

    @property
    def extra_state_attributes(self):
        nxt = (self.coordinator.data.get("computed") or {}).get("next_deadline")
        if not nxt:
            return {}
        return {
            "kind": nxt.get("kind"),
            "label": nxt.get("label"),
            "date": nxt.get("date"),
            "days_until": nxt.get("days"),
            "id": nxt.get("id"),
        }


class TalonOverdueCountSensor(TalonEntity, SensorEntity):
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:alert-circle"
    _attr_native_unit_of_measurement = "buc"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_name = "Restante"
        self._attr_unique_id = f"{coordinator.entry.entry_id}_overdue_count"

    @property
    def native_value(self):
        return int((self.coordinator.data.get("computed") or {}).get("overdue_count", 0))

    @property
    def extra_state_attributes(self):
        return {"items": (self.coordinator.data.get("computed") or {}).get("overdue", [])}


class TalonUpcomingEventsSensor(TalonEntity, SensorEntity):
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:calendar-multiple"
    _attr_native_unit_of_measurement = "buc"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_name = "Evenimente apropiate"
        self._attr_unique_id = f"{coordinator.entry.entry_id}_upcoming_events"

    @property
    def native_value(self):
        upcoming = (self.coordinator.data.get("computed") or {}).get("upcoming", [])
        return len([u for u in upcoming if u["days"] <= 30])

    @property
    def extra_state_attributes(self):
        upcoming = (self.coordinator.data.get("computed") or {}).get("upcoming", [])
        return {"items": [u for u in upcoming if u["days"] <= 30]}


class TalonExpiringDocsCountSensor(TalonEntity, SensorEntity):
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:file-alert"
    _attr_native_unit_of_measurement = "buc"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_name = "Documente care expiră"
        self._attr_unique_id = f"{coordinator.entry.entry_id}_expiring_documents"

    @property
    def native_value(self):
        return int(
            (self.coordinator.data.get("computed") or {}).get(
                "expiring_documents_count", 0
            )
        )

    @property
    def extra_state_attributes(self):
        c = self.coordinator.data.get("computed") or {}
        docs = c.get("expiring_documents", [])
        return {"documents": docs}


# ---------- per-vehicle ----------

class _VehicleEntityBase(TalonEntity):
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
            "model": f"{v.get('brand', '')} {v.get('model', '')}".strip(),
            "via_device": (DOMAIN, self._entry.entry_id),
        }


class TalonVehicleStatusSensor(_VehicleEntityBase, SensorEntity):
    _attr_icon = "mdi:car"

    def __init__(self, coordinator, vehicle_id: str) -> None:
        super().__init__(coordinator, vehicle_id)
        self._attr_name = "Status"
        self._attr_unique_id = f"{coordinator.entry.entry_id}_vehicle_{vehicle_id}_status"

    @property
    def native_value(self):
        v = self._vehicle
        if not v:
            return None
        if v.get("isAvailable") is False:
            return v.get("unavailableReason") or "Indisponibil"
        return "Disponibil"

    @property
    def extra_state_attributes(self):
        return self._vehicle or {}


class TalonVehicleMileageSensor(_VehicleEntityBase, SensorEntity):
    _attr_icon = "mdi:speedometer"
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = "km"

    def __init__(self, coordinator, vehicle_id: str) -> None:
        super().__init__(coordinator, vehicle_id)
        self._attr_name = "Kilometraj"
        self._attr_unique_id = f"{coordinator.entry.entry_id}_vehicle_{vehicle_id}_mileage"

    @property
    def native_value(self):
        return (self._vehicle or {}).get("km")


class TalonVehicleDeadlineSensor(_VehicleEntityBase, SensorEntity):
    """Sensor pe o singură scadență (ITP/RCA/CASCO/Rov).

    state-ul e numărul de zile rămase; data exactă e în attribute.
    """

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "zile"

    def __init__(self, coordinator, vehicle_id: str, field: str, label: str) -> None:
        super().__init__(coordinator, vehicle_id)
        self._field = field
        self._label = label
        self._attr_name = label
        self._attr_unique_id = (
            f"{coordinator.entry.entry_id}_vehicle_{vehicle_id}_{field}"
        )
        self._attr_icon = "mdi:calendar-alert"

    @property
    def native_value(self):
        from .coordinator import _days_until  # local import pentru a evita ciclul

        v = self._vehicle or {}
        return _days_until(v.get(self._field))

    @property
    def extra_state_attributes(self):
        v = self._vehicle or {}
        return {"due_date": v.get(self._field), "label": self._label}


class TalonVehicleExpensesSensor(_VehicleEntityBase, SensorEntity):
    _attr_icon = "mdi:cash-multiple"
    _attr_state_class = SensorStateClass.TOTAL
    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_native_unit_of_measurement = CURRENCY_LEU

    def __init__(self, coordinator, vehicle_id: str) -> None:
        super().__init__(coordinator, vehicle_id)
        self._attr_name = "Cheltuieli totale"
        self._attr_unique_id = (
            f"{coordinator.entry.entry_id}_vehicle_{vehicle_id}_total_expenses"
        )

    @property
    def native_value(self):
        # Aici am putea fetch-ui /api/invoices?vehicleId=, dar pentru simplitate
        # contabilizăm din coordinator.data["expenses"] doar dacă vehicleId
        # este setat pe cheltuială (caz rar). Lăsăm 0 dacă lipsește.
        total = 0.0
        for e in self.coordinator.data.get("expenses", []) or []:
            if e.get("vehicleId") == self._vehicle_id:
                total += float(e.get("amount") or 0)
        return round(total, 2)
