"""Daily coordinator: refresh the token, fetch tariffs, persist the new token."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from aiobudgetthuis import BudgetThuisAuthError, BudgetThuisConnectionError
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import CONF_CONTRACT_ID, CONF_REFRESH_TOKEN, DOMAIN, UPDATE_INTERVAL

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

    from .api import TarievenApi
    from .tariffs import ContractTariffs

_LOGGER = logging.getLogger(__name__)


class TarievenCoordinator(DataUpdateCoordinator["ContractTariffs"]):
    """Fetch the contract's tariffs once a day."""

    config_entry: ConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, api: TarievenApi
    ) -> None:
        """Bind to one config entry."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self._api = api

    async def _async_update_data(self) -> ContractTariffs:
        entry = self.config_entry
        try:
            result = await self._api.async_fetch(
                entry.data[CONF_REFRESH_TOKEN],
                contract_id=entry.data[CONF_CONTRACT_ID],
            )
        except BudgetThuisAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except BudgetThuisConnectionError as err:
            raise UpdateFailed(str(err)) from err
        if result.refresh_token != entry.data[CONF_REFRESH_TOKEN]:
            self.hass.config_entries.async_update_entry(
                entry, data={**entry.data, CONF_REFRESH_TOKEN: result.refresh_token}
            )
        return result.tariffs
