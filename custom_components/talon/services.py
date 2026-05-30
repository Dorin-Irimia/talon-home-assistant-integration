"""Implementarea serviciilor Home Assistant pentru TALON.

Serviciile sunt înregistrate global la primul setup și păstrate cât timp
există măcar un config entry activ. Toate apelează API-ul TALON prin clientul
din coordinator-ul primului entry găsit.
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

import voluptuous as vol
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.helpers import config_validation as cv

from .const import (
    DOMAIN,
    SERVICE_ADD_SHOPPING_ITEM,
    SERVICE_UPDATE_SHOPPING_ITEM,
    SERVICE_REMOVE_SHOPPING_ITEM,
    SERVICE_MARK_ITEM_BOUGHT,
    SERVICE_CLEAR_SHOPPING_LIST,
    SERVICE_SYNC_SHOPPING_LIST,
    SERVICE_ADD_EXPENSE,
    SERVICE_ADD_INCOME,
    SERVICE_UPDATE_TRANSACTION,
    SERVICE_DELETE_TRANSACTION,
    SERVICE_ADD_EVENT,
    SERVICE_MARK_EVENT_DONE,
    SERVICE_DELETE_EVENT,
    SERVICE_ADD_VEHICLE,
    SERVICE_SET_VEHICLE_AVAILABLE,
    SERVICE_SET_VEHICLE_UNAVAILABLE,
    SERVICE_ADD_VEHICLE_EXPENSE,
    SERVICE_UPDATE_VEHICLE_MILEAGE,
    SERVICE_PAY_BILL,
    SERVICE_REFRESH,
)
from .coordinator import TalonCoordinator

_LOGGER = logging.getLogger(__name__)


def _today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _get_coordinator(hass: HomeAssistant) -> TalonCoordinator | None:
    """Returnează primul coordinator TALON disponibil."""
    domain_data = hass.data.get(DOMAIN) or {}
    for coord in domain_data.values():
        return coord
    return None


# ---------- schema validators ----------

SCHEMA_ADD_SHOPPING = vol.Schema(
    {
        vol.Required("name"): cv.string,
        vol.Optional("quantity", default=1): vol.All(vol.Coerce(float), vol.Range(min=0.0)),
        vol.Optional("estimated_price"): vol.Coerce(float),
        vol.Optional("category"): cv.string,
        vol.Optional("store"): cv.string,
        vol.Optional("notes"): cv.string,
        vol.Optional("unit", default="buc"): cv.string,
        vol.Optional("linked_budget_category_key"): cv.string,
    }
)
SCHEMA_UPDATE_SHOPPING = vol.Schema(
    {
        vol.Required("item_id"): cv.string,
        vol.Optional("name"): cv.string,
        vol.Optional("quantity"): vol.Coerce(float),
        vol.Optional("estimated_price"): vol.Coerce(float),
        vol.Optional("actual_price"): vol.Coerce(float),
        vol.Optional("notes"): cv.string,
        vol.Optional("category"): cv.string,
        vol.Optional("store"): cv.string,
    }
)
SCHEMA_ITEM_ID = vol.Schema({vol.Required("item_id"): cv.string})
SCHEMA_MARK_BOUGHT = vol.Schema(
    {
        vol.Required("item_id"): cv.string,
        vol.Optional("actual_price"): vol.Coerce(float),
        vol.Optional("store"): cv.string,
        vol.Optional("payment_method"): vol.In(["cash", "card"]),
    }
)
SCHEMA_CLEAR = vol.Schema(
    {vol.Optional("status"): vol.In(["planned", "bought", "cancelled"])}
)
SCHEMA_ADD_EXPENSE = vol.Schema(
    {
        vol.Required("amount"): vol.Coerce(float),
        vol.Required("category"): cv.string,
        vol.Optional("description"): cv.string,
        vol.Optional("date"): cv.string,
        vol.Optional("vehicle_id"): cv.string,
        vol.Optional("payment_method"): vol.In(["cash", "card"]),
        vol.Optional("from_income_id"): cv.string,
    }
)
SCHEMA_ADD_INCOME = vol.Schema(
    {
        vol.Required("amount"): vol.Coerce(float),
        vol.Required("category"): cv.string,
        vol.Optional("description"): cv.string,
        vol.Optional("date"): cv.string,
        vol.Optional("payment_method"): vol.In(["cash", "card"]),
        vol.Optional("source"): cv.string,
    }
)
SCHEMA_UPDATE_TX = vol.Schema(
    {
        vol.Required("transaction_id"): cv.string,
        vol.Required("kind"): vol.In(["expense", "income"]),
        vol.Optional("amount"): vol.Coerce(float),
        vol.Optional("category"): cv.string,
        vol.Optional("description"): cv.string,
    }
)
SCHEMA_DELETE_TX = vol.Schema(
    {
        vol.Required("transaction_id"): cv.string,
        vol.Required("kind"): vol.In(["expense", "income"]),
    }
)
SCHEMA_ADD_EVENT = vol.Schema(
    {
        vol.Required("title"): cv.string,
        vol.Required("start_date"): cv.string,
        vol.Optional("start_time"): cv.string,
        vol.Optional("location"): cv.string,
        vol.Optional("notes"): cv.string,
        vol.Optional("type"): cv.string,
        vol.Optional("lead_minutes"): [vol.Coerce(int)],
    }
)
SCHEMA_EVENT_ID = vol.Schema({vol.Required("event_id"): cv.string})
SCHEMA_ADD_VEHICLE = vol.Schema(
    {
        vol.Required("plate"): cv.string,
        vol.Required("brand"): cv.string,
        vol.Required("model"): cv.string,
        vol.Required("year"): vol.Coerce(int),
        vol.Optional("fuel", default="Benzina"): cv.string,
        vol.Optional("km", default=0): vol.Coerce(int),
    }
)
SCHEMA_VEHICLE_ID = vol.Schema({vol.Required("vehicle_id"): cv.string})
SCHEMA_VEHICLE_UNAVAIL = vol.Schema(
    {
        vol.Required("vehicle_id"): cv.string,
        vol.Optional("reason"): cv.string,
    }
)
SCHEMA_ADD_VEHICLE_EXPENSE = vol.Schema(
    {
        vol.Required("vehicle_id"): cv.string,
        vol.Required("amount"): vol.Coerce(float),
        vol.Required("category"): cv.string,
        vol.Optional("description"): cv.string,
        vol.Optional("merchant"): cv.string,
        vol.Optional("date"): cv.string,
    }
)
SCHEMA_UPDATE_MILEAGE = vol.Schema(
    {
        vol.Required("vehicle_id"): cv.string,
        vol.Required("mileage"): vol.Coerce(int),
    }
)
SCHEMA_BILL_ID = vol.Schema({vol.Required("bill_id"): cv.string})


# ---------- handlers ----------


async def async_register_services(hass: HomeAssistant) -> None:
    """Înregistrează toate serviciile TALON. Idempotent."""
    if hass.services.has_service(DOMAIN, SERVICE_REFRESH):
        return  # deja înregistrate

    def _require_coord() -> TalonCoordinator:
        coord = _get_coordinator(hass)
        if coord is None:
            raise RuntimeError("TALON nu este configurat în Home Assistant.")
        return coord

    # ----- shopping -----

    async def _add_shopping_item(call: ServiceCall) -> None:
        coord = _require_coord()
        payload = {
            "name": call.data["name"],
            "quantity": call.data.get("quantity", 1),
            "unit": call.data.get("unit", "buc"),
            "estimatedPrice": call.data.get("estimated_price"),
            "category": call.data.get("category"),
            "store": call.data.get("store"),
            "notes": call.data.get("notes"),
            "linkedBudgetCategoryKey": call.data.get("linked_budget_category_key"),
            "householdId": coord.household_id,
        }
        await coord.client.add_shopping_item(payload)
        await coord.async_request_refresh()

    async def _update_shopping_item(call: ServiceCall) -> None:
        coord = _require_coord()
        item_id = call.data["item_id"]
        patch: dict[str, Any] = {}
        for key_in, key_out in [
            ("name", "name"),
            ("quantity", "quantity"),
            ("estimated_price", "estimatedPrice"),
            ("actual_price", "actualPrice"),
            ("notes", "notes"),
            ("category", "category"),
            ("store", "store"),
        ]:
            if key_in in call.data:
                patch[key_out] = call.data[key_in]
        await coord.client.update_shopping_item(item_id, patch)
        await coord.async_request_refresh()

    async def _remove_shopping_item(call: ServiceCall) -> None:
        coord = _require_coord()
        await coord.client.delete_shopping_item(call.data["item_id"])
        await coord.async_request_refresh()

    async def _mark_item_bought(call: ServiceCall) -> None:
        coord = _require_coord()
        payload = {
            "actualPrice": call.data.get("actual_price"),
            "store": call.data.get("store"),
            "paymentMethod": call.data.get("payment_method"),
            "createExpense": True,
        }
        await coord.client.buy_shopping_item(call.data["item_id"], payload)
        await coord.async_request_refresh()

    async def _clear_shopping_list(call: ServiceCall) -> None:
        coord = _require_coord()
        await coord.client.clear_shopping_list(call.data.get("status"))
        await coord.async_request_refresh()

    async def _sync_shopping_list(_call: ServiceCall) -> None:
        coord = _require_coord()
        await coord.async_request_refresh()

    # ----- expenses + incomes -----

    async def _add_expense(call: ServiceCall) -> None:
        coord = _require_coord()
        if not coord.household_id:
            raise RuntimeError("Nicio locuință configurată în TALON.")
        payload = {
            "householdId": coord.household_id,
            "title": call.data.get("description") or call.data["category"],
            "amount": call.data["amount"],
            "currency": "RON",
            "category": call.data["category"],
            "date": call.data.get("date") or _today(),
            "paymentMethod": call.data.get("payment_method") or "card",
            "fromIncomeId": call.data.get("from_income_id"),
            "splitMode": "single",
        }
        await coord.client.add_expense(payload)
        await coord.async_request_refresh()

    async def _add_income(call: ServiceCall) -> None:
        coord = _require_coord()
        if not coord.household_id:
            raise RuntimeError("Nicio locuință configurată în TALON.")
        payload = {
            "householdId": coord.household_id,
            "title": call.data.get("description") or call.data["category"],
            "amount": call.data["amount"],
            "currency": "RON",
            "category": call.data["category"],
            "date": call.data.get("date") or _today(),
            "paymentMethod": call.data.get("payment_method") or "card",
            "source": call.data.get("source"),
            "recurring": "none",
        }
        await coord.client.add_income(payload)
        await coord.async_request_refresh()

    async def _update_transaction(call: ServiceCall) -> None:
        coord = _require_coord()
        patch: dict[str, Any] = {}
        for k in ("amount", "category", "description"):
            if k in call.data:
                patch["title" if k == "description" else k] = call.data[k]
        await coord.client.update_transaction(
            call.data["kind"], call.data["transaction_id"], patch
        )
        await coord.async_request_refresh()

    async def _delete_transaction(call: ServiceCall) -> None:
        coord = _require_coord()
        await coord.client.delete_transaction(
            call.data["kind"], call.data["transaction_id"]
        )
        await coord.async_request_refresh()

    # ----- events -----

    async def _add_event(call: ServiceCall) -> None:
        coord = _require_coord()
        if not coord.household_id:
            raise RuntimeError("Nicio locuință configurată în TALON.")
        payload = {
            "householdId": coord.household_id,
            "title": call.data["title"],
            "type": call.data.get("type") or "altele",
            "startDate": call.data["start_date"],
            "startTime": call.data.get("start_time"),
            "location": call.data.get("location"),
            "notes": call.data.get("notes"),
            "leadMinutes": call.data.get("lead_minutes"),
        }
        await coord.client.add_event(payload)
        await coord.async_request_refresh()

    async def _mark_event_done(call: ServiceCall) -> None:
        coord = _require_coord()
        await coord.client.update_event(call.data["event_id"], {"isDone": True})
        await coord.async_request_refresh()

    async def _delete_event(call: ServiceCall) -> None:
        coord = _require_coord()
        await coord.client.delete_event(call.data["event_id"])
        await coord.async_request_refresh()

    # ----- vehicles -----

    async def _add_vehicle(call: ServiceCall) -> None:
        coord = _require_coord()
        payload = {
            "plate": call.data["plate"],
            "brand": call.data["brand"],
            "model": call.data["model"],
            "year": call.data["year"],
            "fuel": call.data.get("fuel", "Benzina"),
            "km": call.data.get("km", 0),
            "category": "masina",
        }
        await coord.client.add_vehicle(payload)
        await coord.async_request_refresh()

    async def _set_vehicle_available(call: ServiceCall) -> None:
        coord = _require_coord()
        await coord.client.update_vehicle(
            call.data["vehicle_id"],
            {"isAvailable": True, "unavailableReason": None,
             "unavailableFrom": None, "unavailableUntil": None},
        )
        await coord.async_request_refresh()

    async def _set_vehicle_unavailable(call: ServiceCall) -> None:
        coord = _require_coord()
        await coord.client.update_vehicle(
            call.data["vehicle_id"],
            {
                "isAvailable": False,
                "unavailableReason": call.data.get("reason") or "Indisponibil",
                "unavailableFrom": _today(),
            },
        )
        await coord.async_request_refresh()

    async def _add_vehicle_expense(call: ServiceCall) -> None:
        coord = _require_coord()
        if not coord.household_id:
            raise RuntimeError("Nicio locuință configurată în TALON.")
        payload = {
            "householdId": coord.household_id,
            "title": call.data.get("description") or call.data["category"],
            "amount": call.data["amount"],
            "currency": "RON",
            "category": call.data["category"],
            "date": call.data.get("date") or _today(),
            "merchant": call.data.get("merchant"),
            "paymentMethod": "card",
            "splitMode": "single",
            "source": "vehicle",
            "sourceId": call.data["vehicle_id"],
        }
        await coord.client.add_expense(payload)
        await coord.async_request_refresh()

    async def _update_vehicle_mileage(call: ServiceCall) -> None:
        coord = _require_coord()
        await coord.client.update_vehicle(
            call.data["vehicle_id"], {"km": call.data["mileage"]}
        )
        await coord.async_request_refresh()

    # ----- bills + misc -----

    async def _pay_bill(call: ServiceCall) -> None:
        coord = _require_coord()
        await coord.client.pay_bill(call.data["bill_id"])
        await coord.async_request_refresh()

    async def _refresh(_call: ServiceCall) -> None:
        coord = _require_coord()
        await coord.async_request_refresh()

    # ----- register -----

    hass.services.async_register(DOMAIN, SERVICE_ADD_SHOPPING_ITEM, _add_shopping_item, schema=SCHEMA_ADD_SHOPPING)
    hass.services.async_register(DOMAIN, SERVICE_UPDATE_SHOPPING_ITEM, _update_shopping_item, schema=SCHEMA_UPDATE_SHOPPING)
    hass.services.async_register(DOMAIN, SERVICE_REMOVE_SHOPPING_ITEM, _remove_shopping_item, schema=SCHEMA_ITEM_ID)
    hass.services.async_register(DOMAIN, SERVICE_MARK_ITEM_BOUGHT, _mark_item_bought, schema=SCHEMA_MARK_BOUGHT)
    hass.services.async_register(DOMAIN, SERVICE_CLEAR_SHOPPING_LIST, _clear_shopping_list, schema=SCHEMA_CLEAR)
    hass.services.async_register(DOMAIN, SERVICE_SYNC_SHOPPING_LIST, _sync_shopping_list)

    hass.services.async_register(DOMAIN, SERVICE_ADD_EXPENSE, _add_expense, schema=SCHEMA_ADD_EXPENSE)
    hass.services.async_register(DOMAIN, SERVICE_ADD_INCOME, _add_income, schema=SCHEMA_ADD_INCOME)
    hass.services.async_register(DOMAIN, SERVICE_UPDATE_TRANSACTION, _update_transaction, schema=SCHEMA_UPDATE_TX)
    hass.services.async_register(DOMAIN, SERVICE_DELETE_TRANSACTION, _delete_transaction, schema=SCHEMA_DELETE_TX)

    hass.services.async_register(DOMAIN, SERVICE_ADD_EVENT, _add_event, schema=SCHEMA_ADD_EVENT)
    hass.services.async_register(DOMAIN, SERVICE_MARK_EVENT_DONE, _mark_event_done, schema=SCHEMA_EVENT_ID)
    hass.services.async_register(DOMAIN, SERVICE_DELETE_EVENT, _delete_event, schema=SCHEMA_EVENT_ID)

    hass.services.async_register(DOMAIN, SERVICE_ADD_VEHICLE, _add_vehicle, schema=SCHEMA_ADD_VEHICLE)
    hass.services.async_register(DOMAIN, SERVICE_SET_VEHICLE_AVAILABLE, _set_vehicle_available, schema=SCHEMA_VEHICLE_ID)
    hass.services.async_register(DOMAIN, SERVICE_SET_VEHICLE_UNAVAILABLE, _set_vehicle_unavailable, schema=SCHEMA_VEHICLE_UNAVAIL)
    hass.services.async_register(DOMAIN, SERVICE_ADD_VEHICLE_EXPENSE, _add_vehicle_expense, schema=SCHEMA_ADD_VEHICLE_EXPENSE)
    hass.services.async_register(DOMAIN, SERVICE_UPDATE_VEHICLE_MILEAGE, _update_vehicle_mileage, schema=SCHEMA_UPDATE_MILEAGE)

    hass.services.async_register(DOMAIN, SERVICE_PAY_BILL, _pay_bill, schema=SCHEMA_BILL_ID)
    hass.services.async_register(DOMAIN, SERVICE_REFRESH, _refresh)


@callback
async def async_unregister_services(hass: HomeAssistant) -> None:
    for srv in [
        SERVICE_ADD_SHOPPING_ITEM, SERVICE_UPDATE_SHOPPING_ITEM,
        SERVICE_REMOVE_SHOPPING_ITEM, SERVICE_MARK_ITEM_BOUGHT,
        SERVICE_CLEAR_SHOPPING_LIST, SERVICE_SYNC_SHOPPING_LIST,
        SERVICE_ADD_EXPENSE, SERVICE_ADD_INCOME,
        SERVICE_UPDATE_TRANSACTION, SERVICE_DELETE_TRANSACTION,
        SERVICE_ADD_EVENT, SERVICE_MARK_EVENT_DONE, SERVICE_DELETE_EVENT,
        SERVICE_ADD_VEHICLE, SERVICE_SET_VEHICLE_AVAILABLE,
        SERVICE_SET_VEHICLE_UNAVAILABLE, SERVICE_ADD_VEHICLE_EXPENSE,
        SERVICE_UPDATE_VEHICLE_MILEAGE,
        SERVICE_PAY_BILL, SERVICE_REFRESH,
    ]:
        if hass.services.has_service(DOMAIN, srv):
            hass.services.async_remove(DOMAIN, srv)
