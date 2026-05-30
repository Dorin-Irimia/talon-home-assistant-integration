"""Config flow pentru TALON.

User flow:
  1. URL server + email + parolă → încercăm login → primim accessToken + refreshToken
  2. (opțional) alegem locuința implicită + modulele active
  3. salvăm tokens + URL în entry.data, opțiuni în entry.options
"""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import TalonApiClient, TalonAuthError, TalonConnectionError
from .const import (
    DOMAIN,
    DEFAULT_API_URL,
    DEFAULT_REFRESH_INTERVAL,
    DEFAULT_MODULES,
    MIN_REFRESH_INTERVAL,
    CONF_API_URL,
    CONF_ACCESS_TOKEN,
    CONF_REFRESH_TOKEN,
    CONF_USER_ID,
    CONF_HOUSEHOLD_ID,
    CONF_REFRESH_INTERVAL,
    CONF_MODULES,
    MODULE_BUDGET,
    MODULE_SHOPPING,
    MODULE_VEHICLES,
    MODULE_DOCUMENTS,
    MODULE_EVENTS,
    MODULE_BILLS,
    MODULE_REMINDERS,
)

_LOGGER = logging.getLogger(__name__)

STEP_USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_API_URL, default=DEFAULT_API_URL): str,
        vol.Required(CONF_EMAIL): str,
        vol.Required(CONF_PASSWORD): str,
    }
)


class TalonConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Initial config flow."""

    VERSION = 1

    def __init__(self) -> None:
        self._api_url: str | None = None
        self._email: str | None = None
        self._tokens: dict[str, Any] | None = None
        self._user: dict[str, Any] | None = None
        self._households: list[dict[str, Any]] = []

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            session = async_get_clientsession(self.hass)
            client = TalonApiClient(session, user_input[CONF_API_URL])
            try:
                data = await client.login(
                    user_input[CONF_EMAIL], user_input[CONF_PASSWORD]
                )
            except TalonAuthError:
                errors["base"] = "invalid_auth"
            except TalonConnectionError:
                errors["base"] = "cannot_connect"
            except Exception:  # pylint: disable=broad-except
                _LOGGER.exception("Eroare neașteptată la login")
                errors["base"] = "unknown"
            else:
                self._api_url = user_input[CONF_API_URL].rstrip("/")
                self._email = user_input[CONF_EMAIL]
                self._tokens = {
                    CONF_ACCESS_TOKEN: data.get("accessToken"),
                    CONF_REFRESH_TOKEN: data.get("refreshToken"),
                }
                self._user = data.get("user", {})
                user_id = self._user.get("id")

                # Asigurăm o singură instanță per (api_url, user)
                await self.async_set_unique_id(f"{self._api_url}::{user_id}")
                self._abort_if_unique_id_configured()

                # Încărcăm locuințele user-ului ca să le poată alege
                try:
                    client_authed = TalonApiClient(
                        session,
                        self._api_url,
                        access_token=self._tokens[CONF_ACCESS_TOKEN],
                        refresh_token=self._tokens[CONF_REFRESH_TOKEN],
                    )
                    self._households = await client_authed.list_households() or []
                except Exception:  # pylint: disable=broad-except
                    self._households = []

                return await self.async_step_options()

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_SCHEMA,
            errors=errors,
            description_placeholders={"api_url_hint": DEFAULT_API_URL},
        )

    async def async_step_options(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Alege locuința implicită + modulele active."""
        if user_input is not None:
            entry_data = {
                CONF_API_URL: self._api_url,
                CONF_EMAIL: self._email,
                CONF_USER_ID: self._user.get("id") if self._user else None,
                "user": self._user or {},
                **self._tokens,
            }
            options = {
                CONF_HOUSEHOLD_ID: user_input.get(CONF_HOUSEHOLD_ID),
                CONF_REFRESH_INTERVAL: int(
                    user_input.get(CONF_REFRESH_INTERVAL, DEFAULT_REFRESH_INTERVAL)
                ),
                CONF_MODULES: {
                    MODULE_BUDGET: user_input.get(MODULE_BUDGET, True),
                    MODULE_SHOPPING: user_input.get(MODULE_SHOPPING, True),
                    MODULE_VEHICLES: user_input.get(MODULE_VEHICLES, True),
                    MODULE_DOCUMENTS: user_input.get(MODULE_DOCUMENTS, True),
                    MODULE_EVENTS: user_input.get(MODULE_EVENTS, True),
                    MODULE_BILLS: user_input.get(MODULE_BILLS, True),
                    MODULE_REMINDERS: user_input.get(MODULE_REMINDERS, True),
                },
            }
            return self.async_create_entry(
                title=f"TALON ({self._email})",
                data=entry_data,
                options=options,
            )

        household_choices = {h["id"]: h.get("name", h["id"]) for h in self._households}
        schema_dict: dict[Any, Any] = {}
        if household_choices:
            schema_dict[
                vol.Optional(
                    CONF_HOUSEHOLD_ID,
                    default=next(iter(household_choices.keys())),
                )
            ] = vol.In(household_choices)
        schema_dict[
            vol.Optional(CONF_REFRESH_INTERVAL, default=DEFAULT_REFRESH_INTERVAL)
        ] = vol.All(int, vol.Range(min=MIN_REFRESH_INTERVAL, max=3600))
        for mod, default in DEFAULT_MODULES.items():
            schema_dict[vol.Optional(mod, default=default)] = bool

        return self.async_show_form(
            step_id="options",
            data_schema=vol.Schema(schema_dict),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return TalonOptionsFlow(config_entry)


class TalonOptionsFlow(config_entries.OptionsFlow):
    """Permite schimbarea opțiunilor post-setup."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self.config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            modules = {
                mod: user_input.get(mod, True) for mod in DEFAULT_MODULES.keys()
            }
            return self.async_create_entry(
                title="",
                data={
                    CONF_HOUSEHOLD_ID: user_input.get(CONF_HOUSEHOLD_ID),
                    CONF_REFRESH_INTERVAL: int(
                        user_input.get(CONF_REFRESH_INTERVAL, DEFAULT_REFRESH_INTERVAL)
                    ),
                    CONF_MODULES: modules,
                },
            )

        opts = self.config_entry.options or {}
        cur_modules = opts.get(CONF_MODULES, DEFAULT_MODULES)

        # Reîncărcăm locuințele pentru selector
        session = async_get_clientsession(self.hass)
        client = TalonApiClient(
            session,
            self.config_entry.data[CONF_API_URL],
            access_token=self.config_entry.data.get(CONF_ACCESS_TOKEN),
            refresh_token=self.config_entry.data.get(CONF_REFRESH_TOKEN),
        )
        try:
            households = await client.list_households() or []
        except Exception:  # pylint: disable=broad-except
            households = []

        schema_dict: dict[Any, Any] = {}
        if households:
            choices = {h["id"]: h.get("name", h["id"]) for h in households}
            current = opts.get(CONF_HOUSEHOLD_ID) or next(iter(choices.keys()))
            schema_dict[vol.Optional(CONF_HOUSEHOLD_ID, default=current)] = vol.In(choices)
        schema_dict[
            vol.Optional(
                CONF_REFRESH_INTERVAL,
                default=opts.get(CONF_REFRESH_INTERVAL, DEFAULT_REFRESH_INTERVAL),
            )
        ] = vol.All(int, vol.Range(min=MIN_REFRESH_INTERVAL, max=3600))
        for mod, default in DEFAULT_MODULES.items():
            schema_dict[
                vol.Optional(mod, default=cur_modules.get(mod, default))
            ] = bool

        return self.async_show_form(step_id="init", data_schema=vol.Schema(schema_dict))
