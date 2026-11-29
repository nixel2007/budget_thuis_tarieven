"""Config flow: e-mail address, then the pasted login link."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from aiobudgetthuis import BudgetThuisAuthError, BudgetThuisConnectionError
from homeassistant.config_entries import SOURCE_REAUTH, ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_EMAIL
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import voluptuous as vol

from .api import TarievenApi
from .auth import BudgetThuisInvalidLinkError, MagicLinkLogin
from .const import CONF_CONTRACT_ID, CONF_REFRESH_TOKEN, DOMAIN

if TYPE_CHECKING:
    from collections.abc import Mapping

_LOGGER = logging.getLogger(__name__)

CONF_LINK = "link"


class TarievenConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the login-link flow."""

    VERSION = 1

    def __init__(self) -> None:
        """Start without a login attempt."""
        self._login: MagicLinkLogin | None = None
        self._email: str | None = None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the e-mail address and have Budget Thuis mail a link."""
        errors: dict[str, str] = {}
        if user_input is not None:
            login = MagicLinkLogin()
            try:
                await login.async_request_link(user_input[CONF_EMAIL])
            except BudgetThuisAuthError:
                errors["base"] = "invalid_email"
            except BudgetThuisConnectionError:
                errors["base"] = "cannot_connect"
            else:
                self._login = login
                self._email = user_input[CONF_EMAIL]
                return await self.async_step_link()
        default = (
            self._get_reauth_entry().data.get(CONF_EMAIL, "")
            if self.source == SOURCE_REAUTH
            else ""
        )
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_EMAIL, default=default): str}),
            errors=errors,
        )

    async def async_step_link(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Take the pasted login link and finish the login."""
        errors: dict[str, str] = {}
        if user_input is not None and self._login is not None:
            try:
                tokens = await self._login.async_complete(user_input[CONF_LINK])
                contract = await TarievenApi(
                    async_get_clientsession(self.hass)
                ).async_active_contract(tokens.access_token)
            except BudgetThuisInvalidLinkError:
                errors["base"] = "invalid_link"
            except BudgetThuisAuthError:
                errors["base"] = "invalid_auth"
            except BudgetThuisConnectionError:
                errors["base"] = "cannot_connect"
            else:
                data = {
                    CONF_EMAIL: self._email,
                    CONF_REFRESH_TOKEN: tokens.refresh_token,
                    CONF_CONTRACT_ID: contract.id,
                }
                await self.async_set_unique_id(contract.id)
                if self.source == SOURCE_REAUTH:
                    self._abort_if_unique_id_mismatch(reason="wrong_contract")
                    return self.async_update_reload_and_abort(
                        self._get_reauth_entry(), data_updates=data
                    )
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=contract.label, data=data)
        return self.async_show_form(
            step_id="link",
            data_schema=vol.Schema({vol.Required(CONF_LINK): str}),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Start over with a new login link."""
        return await self.async_step_user()
