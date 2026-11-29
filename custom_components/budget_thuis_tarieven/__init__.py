"""Budget Thuis Tarieven: contract tariffs of a Budget Thuis energy contract."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.const import Platform
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import TarievenApi
from .coordinator import TarievenCoordinator

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

PLATFORMS = [Platform.SENSOR]

type TarievenConfigEntry = ConfigEntry[TarievenCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: TarievenConfigEntry) -> bool:
    """Set up from a config entry."""
    coordinator = TarievenCoordinator(
        hass, entry, TarievenApi(async_get_clientsession(hass))
    )
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: TarievenConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
