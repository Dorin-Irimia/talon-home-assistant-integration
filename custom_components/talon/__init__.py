"""TALON — integrare Home Assistant.

Punctul de intrare. Setează coordinatorul, înregistrează serviciile, dispune
platformele (sensor / binary_sensor / etc.).
"""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import TalonApiClient
from .const import (
    DOMAIN,
    PLATFORMS,
    CONF_API_URL,
    CONF_ACCESS_TOKEN,
    CONF_REFRESH_TOKEN,
)
from .coordinator import TalonCoordinator
from .services import async_register_services, async_unregister_services

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Setup pentru un singur entry (poate fi o singură instanță TALON)."""
    session = async_get_clientsession(hass)

    async def _save_tokens(access: str, refresh: str, user: dict | None) -> None:
        """Callback de la API client când rotește tokenurile."""
        new_data = {**entry.data, CONF_ACCESS_TOKEN: access, CONF_REFRESH_TOKEN: refresh}
        if user:
            new_data["user"] = user
        hass.config_entries.async_update_entry(entry, data=new_data)

    client = TalonApiClient(
        session=session,
        api_url=entry.data[CONF_API_URL],
        access_token=entry.data.get(CONF_ACCESS_TOKEN),
        refresh_token=entry.data.get(CONF_REFRESH_TOKEN),
        on_tokens_refreshed=_save_tokens,
    )

    coordinator = TalonCoordinator(hass, entry, client)
    # Primul refresh sincron — dacă pică, raise ConfigEntryNotReady deja prin UpdateFailed.
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await async_register_services(hass)

    # Ascultă schimbări de opțiuni (modules, interval, household) și reaplică.
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))

    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload integration la schimbare de opțiuni."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Cleanup la dezinstalarea integrării."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
        # Dezînregistrăm serviciile doar dacă nu mai există nicio instanță.
        if not hass.data.get(DOMAIN):
            await async_unregister_services(hass)
    return unload_ok
