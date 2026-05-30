"""Client async pentru API-ul TALON.

Gestionează autentificare cu JWT (access 15min + refresh 1 an), rotația
refresh-token-ului, reconectarea automată și erorile uzuale (401/5xx/timeout).

Folosit din `coordinator.py` și `services.py`.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any

import aiohttp
from aiohttp import ClientError, ClientResponseError, ClientTimeout

_LOGGER = logging.getLogger(__name__)

DEFAULT_TIMEOUT = ClientTimeout(total=30, connect=10)
UPLOAD_TIMEOUT = ClientTimeout(total=120, connect=10)


class TalonApiError(Exception):
    """Eroare generică TALON API."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class TalonAuthError(TalonApiError):
    """Eroare de autentificare — token expirat sau credentiale greșite."""


class TalonConnectionError(TalonApiError):
    """Eroare de conexiune — server indisponibil / DNS / firewall."""


class TalonApiClient:
    """Async client pentru TALON, cu refresh-token automat."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        api_url: str,
        access_token: str | None = None,
        refresh_token: str | None = None,
        on_tokens_refreshed=None,
    ) -> None:
        self._session = session
        self._api_url = api_url.rstrip("/")
        self._access_token = access_token
        self._refresh_token = refresh_token
        # Callback (async) apelat când tokenurile sunt rotite — folosit ca să
        # le salvăm înapoi în config_entry.
        self._on_tokens_refreshed = on_tokens_refreshed
        self._refresh_lock = asyncio.Lock()

    # ---------- auth ----------

    async def login(self, email: str, password: str) -> dict[str, Any]:
        """Login cu email/parolă. Întoarce {accessToken, refreshToken, user}."""
        try:
            async with self._session.post(
                f"{self._api_url}/api/auth/login",
                json={"email": email.strip().lower(), "password": password},
                timeout=DEFAULT_TIMEOUT,
            ) as resp:
                data = await resp.json()
                if resp.status >= 400:
                    raise TalonAuthError(
                        data.get("error", "Login eșuat"), status=resp.status
                    )
                self._access_token = data.get("accessToken")
                self._refresh_token = data.get("refreshToken")
                if self._on_tokens_refreshed:
                    await self._on_tokens_refreshed(
                        self._access_token, self._refresh_token, data.get("user", {})
                    )
                return data
        except asyncio.TimeoutError as err:
            raise TalonConnectionError("Timeout la conectare") from err
        except ClientError as err:
            raise TalonConnectionError(f"Eroare conexiune: {err}") from err

    async def _refresh_access_token(self) -> None:
        """Rotește access + refresh token. Folosit transparent de _request."""
        async with self._refresh_lock:
            # Cineva poate să fi făcut refresh între timp.
            if not self._refresh_token:
                raise TalonAuthError("Refresh token lipsă", status=401)
            try:
                async with self._session.post(
                    f"{self._api_url}/api/auth/refresh",
                    json={"refreshToken": self._refresh_token},
                    timeout=DEFAULT_TIMEOUT,
                ) as resp:
                    if resp.status >= 400:
                        raise TalonAuthError(
                            "Refresh eșuat — reconectare necesară",
                            status=resp.status,
                        )
                    data = await resp.json()
                    self._access_token = data.get("accessToken")
                    self._refresh_token = data.get("refreshToken")
                    if self._on_tokens_refreshed:
                        await self._on_tokens_refreshed(
                            self._access_token, self._refresh_token, None
                        )
            except asyncio.TimeoutError as err:
                raise TalonConnectionError("Timeout la refresh") from err
            except ClientError as err:
                raise TalonConnectionError(f"Eroare refresh: {err}") from err

    # ---------- core HTTP ----------

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict | None = None,
        json: Any = None,
        retry_on_401: bool = True,
        timeout: ClientTimeout | None = None,
    ) -> Any:
        """Wrapper HTTP cu Bearer header + retry o singură dată la 401.

        Întoarce JSON-ul parse-uit sau ridică TalonApiError.
        """
        headers = {}
        if self._access_token:
            headers["Authorization"] = f"Bearer {self._access_token}"
        url = f"{self._api_url}/api{path}"
        try:
            async with self._session.request(
                method,
                url,
                params=params,
                json=json,
                headers=headers,
                timeout=timeout or DEFAULT_TIMEOUT,
            ) as resp:
                if resp.status == 401 and retry_on_401 and self._refresh_token:
                    _LOGGER.debug("Token expirat, încerc refresh + retry")
                    await self._refresh_access_token()
                    return await self._request(
                        method,
                        path,
                        params=params,
                        json=json,
                        retry_on_401=False,
                        timeout=timeout,
                    )
                # 401 fără refresh sau după retry → reauth obligatorie
                if resp.status == 401:
                    raise TalonAuthError(
                        "Sesiune expirată — reconectare necesară", status=401
                    )
                # Citim întotdeauna body-ul ca să avem context la eroare
                try:
                    data = await resp.json()
                except (aiohttp.ContentTypeError, ValueError):
                    data = await resp.text()
                if resp.status >= 400:
                    msg = (
                        data.get("error")
                        if isinstance(data, dict)
                        else str(data)
                    ) or f"HTTP {resp.status}"
                    raise TalonApiError(msg, status=resp.status)
                return data
        except asyncio.TimeoutError as err:
            raise TalonConnectionError(f"Timeout pe {method} {path}") from err
        except ClientResponseError as err:
            raise TalonApiError(
                f"Eroare server: {err.message}", status=err.status
            ) from err
        except ClientError as err:
            raise TalonConnectionError(f"Eroare conexiune: {err}") from err

    # ---------- vehicles ----------

    async def list_vehicles(self):
        return await self._request("GET", "/vehicles")

    async def add_vehicle(self, payload: dict):
        return await self._request("POST", "/vehicles", json=payload)

    async def update_vehicle(self, vehicle_id: str, patch: dict):
        return await self._request("PUT", f"/vehicles/{vehicle_id}", json=patch)

    async def delete_vehicle(self, vehicle_id: str):
        return await self._request("DELETE", f"/vehicles/{vehicle_id}")

    # ---------- households ----------

    async def list_households(self):
        return await self._request("GET", "/households")

    # ---------- expenses + incomes ----------

    async def list_expenses(self, household_id: str | None = None):
        return await self._request(
            "GET",
            "/household-expenses",
            params={"householdId": household_id} if household_id else None,
        )

    async def list_incomes(self, household_id: str | None = None):
        return await self._request(
            "GET",
            "/household-incomes",
            params={"householdId": household_id} if household_id else None,
        )

    async def add_income(self, payload: dict):
        return await self._request("POST", "/household-incomes", json=payload)

    async def add_expense(self, payload: dict):
        """Adaugă cheltuială fără atașamente (varianta JSON, nu multipart)."""
        # Backend-ul așteaptă multipart pentru expenses; trimitem ca JSON aici
        # și backend-ul îl tratează prin Object.assign în lipsa fișierelor.
        # Folosim un POST simplu — multer permite request fără files.
        return await self._request("POST", "/household-expenses", json=payload)

    async def update_transaction(self, kind: str, tx_id: str, patch: dict):
        path = (
            f"/household-expenses/{tx_id}"
            if kind == "expense"
            else f"/household-incomes/{tx_id}"
        )
        return await self._request("PUT", path, json=patch)

    async def delete_transaction(self, kind: str, tx_id: str):
        path = (
            f"/household-expenses/{tx_id}"
            if kind == "expense"
            else f"/household-incomes/{tx_id}"
        )
        return await self._request("DELETE", path)

    # ---------- bills + budgets ----------

    async def list_bills(self, household_id: str | None = None):
        return await self._request(
            "GET",
            "/household-bills",
            params={"householdId": household_id} if household_id else None,
        )

    async def pay_bill(self, bill_id: str):
        return await self._request("POST", f"/household-bills/{bill_id}/pay")

    async def list_budget_categories(self, household_id: str | None = None):
        return await self._request(
            "GET",
            "/budgets/categories",
            params={"householdId": household_id} if household_id else None,
        )

    async def budget_summary(self, household_id: str | None = None):
        return await self._request(
            "GET",
            "/budgets/summary",
            params={"householdId": household_id} if household_id else None,
        )

    # ---------- events + reminders ----------

    async def list_events(self, household_id: str | None = None):
        return await self._request(
            "GET",
            "/household-events",
            params={"householdId": household_id} if household_id else None,
        )

    async def add_event(self, payload: dict):
        return await self._request("POST", "/household-events", json=payload)

    async def update_event(self, event_id: str, patch: dict):
        return await self._request("PUT", f"/household-events/{event_id}", json=patch)

    async def delete_event(self, event_id: str):
        return await self._request("DELETE", f"/household-events/{event_id}")

    async def list_reminders(self):
        return await self._request("GET", "/reminders")

    # ---------- documents ----------

    async def list_documents(self):
        return await self._request("GET", "/documents")

    # ---------- shopping list ----------

    async def list_shopping(self, status: str | None = None):
        return await self._request(
            "GET",
            "/shopping-items",
            params={"status": status} if status else None,
        )

    async def shopping_summary(self):
        return await self._request("GET", "/shopping-items/summary")

    async def add_shopping_item(self, payload: dict):
        return await self._request("POST", "/shopping-items", json=payload)

    async def update_shopping_item(self, item_id: str, patch: dict):
        return await self._request("PUT", f"/shopping-items/{item_id}", json=patch)

    async def buy_shopping_item(self, item_id: str, payload: dict | None = None):
        return await self._request(
            "POST", f"/shopping-items/{item_id}/buy", json=payload or {}
        )

    async def delete_shopping_item(self, item_id: str):
        return await self._request("DELETE", f"/shopping-items/{item_id}")

    async def clear_shopping_list(self, status: str | None = None):
        return await self._request(
            "POST", "/shopping-items/clear", json={"status": status} if status else {}
        )

    # ---------- notifications ----------

    async def list_notifications(self):
        return await self._request("GET", "/notifications")

    # ---------- health ----------

    async def health(self) -> bool:
        try:
            await self._request("GET", "/health", retry_on_401=False)
            return True
        except TalonApiError:
            return False
