"""Tests for the e-mail login-link config flow. All data is fictional."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

from aiobudgetthuis import BudgetThuisConnectionError, Contract, Tokens
from homeassistant import config_entries
from homeassistant.const import CONF_EMAIL
from homeassistant.data_entry_flow import FlowResultType
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.budget_thuis_tarieven.auth import BudgetThuisInvalidLinkError
from custom_components.budget_thuis_tarieven.const import (
    CONF_CONTRACT_ID,
    CONF_REFRESH_TOKEN,
    DOMAIN,
)

if TYPE_CHECKING:
    from collections.abc import Generator

    from homeassistant.core import HomeAssistant

EMAIL = "user@example.com"
LINK = "https://links.example/abc"
CONTRACT = Contract(id="222", status="Active", type="Variabel", label="Teststraat 1")


@pytest.fixture
def login() -> Generator[MagicMock]:
    with patch(
        "custom_components.budget_thuis_tarieven.config_flow.MagicLinkLogin"
    ) as cls:
        instance = cls.return_value
        instance.async_request_link = AsyncMock()
        instance.async_complete = AsyncMock(
            return_value=Tokens("acc", "refresh-1", 0.0)
        )
        yield instance


@pytest.fixture
def api() -> Generator[MagicMock]:
    with patch(
        "custom_components.budget_thuis_tarieven.config_flow.TarievenApi"
    ) as cls:
        instance = cls.return_value
        instance.async_active_contract = AsyncMock(return_value=CONTRACT)
        yield instance


@pytest.fixture(autouse=True)
def no_setup() -> Generator[None]:
    with patch(
        "custom_components.budget_thuis_tarieven.async_setup_entry",
        return_value=True,
    ):
        yield


async def _to_link_step(hass: HomeAssistant) -> str:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["step_id"] == "user"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_EMAIL: EMAIL}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "link"
    return result["flow_id"]


async def test_full_flow_creates_entry(
    hass: HomeAssistant, login: MagicMock, api: MagicMock
) -> None:
    flow_id = await _to_link_step(hass)
    login.async_request_link.assert_awaited_once_with(EMAIL)

    result = await hass.config_entries.flow.async_configure(flow_id, {"link": LINK})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Teststraat 1"
    assert result["data"] == {
        CONF_EMAIL: EMAIL,
        CONF_REFRESH_TOKEN: "refresh-1",
        CONF_CONTRACT_ID: "222",
    }
    assert result["result"].unique_id == "222"
    login.async_complete.assert_awaited_once_with(LINK)
    api.async_active_contract.assert_awaited_once_with("acc")


async def test_invalid_link_shows_error_and_allows_retry(
    hass: HomeAssistant, login: MagicMock, api: MagicMock
) -> None:
    flow_id = await _to_link_step(hass)
    login.async_complete.side_effect = BudgetThuisInvalidLinkError("expired")

    result = await hass.config_entries.flow.async_configure(flow_id, {"link": LINK})

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_link"}


async def test_link_request_failure_shows_error(
    hass: HomeAssistant, login: MagicMock, api: MagicMock
) -> None:
    login.async_request_link.side_effect = BudgetThuisConnectionError("down")
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_EMAIL: EMAIL}
    )

    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "cannot_connect"}


async def test_same_contract_twice_aborts(
    hass: HomeAssistant, login: MagicMock, api: MagicMock
) -> None:
    MockConfigEntry(domain=DOMAIN, unique_id="222").add_to_hass(hass)
    flow_id = await _to_link_step(hass)

    result = await hass.config_entries.flow.async_configure(flow_id, {"link": LINK})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reauth_updates_refresh_token(
    hass: HomeAssistant, login: MagicMock, api: MagicMock
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="222",
        data={CONF_EMAIL: EMAIL, CONF_REFRESH_TOKEN: "dead", CONF_CONTRACT_ID: "222"},
    )
    entry.add_to_hass(hass)

    result = await entry.start_reauth_flow(hass)
    assert result["step_id"] == "user"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_EMAIL: EMAIL}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"link": LINK}
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_REFRESH_TOKEN] == "refresh-1"
