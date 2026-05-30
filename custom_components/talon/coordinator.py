"""DataUpdateCoordinator pentru TALON.

Face un singur fetch periodic (interval configurabil) pentru toate domeniile
activate, expune `data` sub formă de dict cu cheile vehicles/expenses/incomes/
events/bills/documents/shopping/budget. Entitățile (sensor, binary_sensor, ...)
citesc din acest dict.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .api import TalonApiClient, TalonApiError, TalonAuthError, TalonConnectionError
from .const import (
    DOMAIN,
    CONF_HOUSEHOLD_ID,
    CONF_MODULES,
    CONF_REFRESH_INTERVAL,
    DEFAULT_MODULES,
    DEFAULT_REFRESH_INTERVAL,
    MODULE_BUDGET,
    MODULE_SHOPPING,
    MODULE_VEHICLES,
    MODULE_DOCUMENTS,
    MODULE_EVENTS,
    MODULE_BILLS,
    MODULE_REMINDERS,
)

_LOGGER = logging.getLogger(__name__)


def _days_until(date_str: str | None) -> int | None:
    """Returnează zile rămase până la o dată YYYY-MM-DD (poate fi negativ)."""
    if not date_str:
        return None
    try:
        target = datetime.strptime(str(date_str)[:10], "%Y-%m-%d").date()
        return (target - datetime.now().date()).days
    except (ValueError, TypeError):
        return None


class TalonCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinator central pentru toate datele TALON."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: TalonApiClient,
    ) -> None:
        self.entry = entry
        self.client = client
        self.modules: dict[str, bool] = {
            **DEFAULT_MODULES,
            **entry.options.get(CONF_MODULES, {}),
        }
        self.household_id: str | None = entry.options.get(CONF_HOUSEHOLD_ID)
        interval = entry.options.get(CONF_REFRESH_INTERVAL, DEFAULT_REFRESH_INTERVAL)
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=int(interval)),
        )

    def is_enabled(self, module: str) -> bool:
        return bool(self.modules.get(module, True))

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch toate datele relevante. Erorile parțiale nu doboară coordinatorul."""
        result: dict[str, Any] = {
            "vehicles": [],
            "expenses": [],
            "incomes": [],
            "events": [],
            "bills": [],
            "documents": [],
            "reminders": [],
            "shopping": [],
            "shopping_summary": {},
            "budget_categories": [],
            "households": [],
            "notifications": [],
            "computed": {},
        }

        try:
            result["households"] = await self.client.list_households() or []
            # Dacă nu s-a configurat încă o locuință, alegem prima.
            if not self.household_id and result["households"]:
                self.household_id = result["households"][0].get("id")
        except (TalonApiError, TalonConnectionError) as err:
            raise UpdateFailed(str(err)) from err
        except TalonAuthError as err:
            raise UpdateFailed(f"Auth: {err}") from err

        async def safe(coro, key: str):
            try:
                result[key] = await coro
            except (TalonApiError, TalonConnectionError) as err:
                _LOGGER.warning("TALON %s fetch failed: %s", key, err)

        if self.is_enabled(MODULE_VEHICLES):
            await safe(self.client.list_vehicles(), "vehicles")
        if self.is_enabled(MODULE_BUDGET):
            await safe(self.client.list_expenses(self.household_id), "expenses")
            await safe(self.client.list_incomes(self.household_id), "incomes")
            await safe(
                self.client.list_budget_categories(self.household_id),
                "budget_categories",
            )
        if self.is_enabled(MODULE_EVENTS):
            await safe(self.client.list_events(self.household_id), "events")
        if self.is_enabled(MODULE_BILLS):
            await safe(self.client.list_bills(self.household_id), "bills")
        if self.is_enabled(MODULE_REMINDERS):
            await safe(self.client.list_reminders(), "reminders")
        if self.is_enabled(MODULE_DOCUMENTS):
            await safe(self.client.list_documents(), "documents")
        if self.is_enabled(MODULE_SHOPPING):
            await safe(self.client.list_shopping(), "shopping")
            await safe(self.client.shopping_summary(), "shopping_summary")

        result["computed"] = self._compute_aggregates(result)
        return result

    # --- agregări ---

    def _compute_aggregates(self, data: dict[str, Any]) -> dict[str, Any]:
        """Calcule derivate folosite de mai multe sensor-uri."""
        month_prefix = datetime.now().strftime("%Y-%m")
        exps = [e for e in data["expenses"] if str(e.get("date", "")).startswith(month_prefix)]
        incs = [i for i in data["incomes"] if str(i.get("date", "")).startswith(month_prefix)]

        total_income = sum(float(i.get("amount") or 0) for i in incs)
        total_expense = sum(float(e.get("amount") or 0) for e in exps)
        cash_in = sum(float(i.get("amount") or 0) for i in incs if i.get("paymentMethod") == "cash")
        cash_out = sum(float(e.get("amount") or 0) for e in exps if e.get("paymentMethod") == "cash")
        card_in = sum(float(i.get("amount") or 0) for i in incs if i.get("paymentMethod") == "card")
        card_out = sum(float(e.get("amount") or 0) for e in exps if e.get("paymentMethod") == "card")

        # Bugetul "total" = suma limitelor lunare ale BudgetCategory din locuință.
        total_budget = sum(
            float(c.get("monthlyLimit") or 0)
            for c in data.get("budget_categories", [])
            if not self.household_id or c.get("householdId") == self.household_id
        )

        # Deadlines: scadențe vehicul + documente + bill-uri neplătite + events.
        upcoming = []
        overdue = []
        for v in data.get("vehicles", []):
            for field, label in (
                ("itpDate", "ITP"),
                ("rcaDate", "RCA"),
                ("cascoDate", "CASCO"),
                ("rovDate", "Rovinietă"),
            ):
                d = _days_until(v.get(field))
                if d is None:
                    continue
                entry = {
                    "kind": "vehicle",
                    "label": f"{v.get('plate', '?')} · {label}",
                    "date": v.get(field),
                    "days": d,
                    "id": v.get("id"),
                }
                (overdue if d < 0 else upcoming).append(entry)
        for doc in data.get("documents", []):
            d = _days_until(doc.get("expiryDate"))
            if d is None:
                continue
            entry = {
                "kind": "document",
                "label": doc.get("name", "Document"),
                "date": doc.get("expiryDate"),
                "days": d,
                "id": doc.get("id"),
            }
            (overdue if d < 0 else upcoming).append(entry)
        for b in data.get("bills", []):
            if b.get("status") == "paid":
                continue
            d = _days_until(b.get("dueDate"))
            if d is None:
                continue
            entry = {
                "kind": "bill",
                "label": f"{b.get('name', 'Factură')} · {b.get('amount')} {b.get('currency', 'RON')}",
                "date": b.get("dueDate"),
                "days": d,
                "id": b.get("id"),
            }
            (overdue if d < 0 else upcoming).append(entry)
        for ev in data.get("events", []):
            if ev.get("isDone"):
                continue
            d = _days_until(ev.get("startDate"))
            if d is None:
                continue
            entry = {
                "kind": "event",
                "label": ev.get("title", "Eveniment"),
                "date": ev.get("startDate"),
                "days": d,
                "id": ev.get("id"),
            }
            (overdue if d < 0 else upcoming).append(entry)

        upcoming.sort(key=lambda x: x["days"])
        overdue.sort(key=lambda x: x["days"])

        # Documente care expiră în 30 zile
        expiring_docs = [
            d
            for d in data.get("documents", [])
            if (_days_until(d.get("expiryDate")) or 999) <= 30
            and (_days_until(d.get("expiryDate")) or -1) >= 0
        ]

        # Buget rămas după listă de cumpărături nepulsată
        shopping_pending = float(
            (data.get("shopping_summary") or {}).get("estimatedCost", 0) or 0
        )
        remaining_budget = total_income - total_expense
        available_after_shopping = remaining_budget - shopping_pending

        return {
            "month": month_prefix,
            "total_income": total_income,
            "total_expense": total_expense,
            "remaining_budget": remaining_budget,
            "available_after_shopping": available_after_shopping,
            "total_budget": total_budget,
            "cash_in": cash_in,
            "cash_out": cash_out,
            "card_in": card_in,
            "card_out": card_out,
            "cash_balance": cash_in - cash_out,
            "card_balance": card_in - card_out,
            "upcoming": upcoming,
            "overdue": overdue,
            "overdue_count": len(overdue),
            "next_deadline": upcoming[0] if upcoming else None,
            "expiring_documents": expiring_docs,
            "expiring_documents_count": len(expiring_docs),
        }
