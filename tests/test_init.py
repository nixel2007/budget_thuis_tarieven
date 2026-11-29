"""Tests for setup, daily updates and sensors. All data is fictional."""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, MagicMock, patch

from aiobudgetthuis import BudgetThuisAuthError, BudgetThuisConnectionError
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_EMAIL
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.budget_thuis_tarieven.api import FetchResult
from custom_components.budget_thuis_tarieven.const import (
    CONF_CONTRACT_ID,
    CONF_REFRESH_TOKEN,
    DOMAIN,
)
from custom_components.budget_thuis_tarieven.tariffs import parse_contract_info

if TYPE_CHECKING:
    from collections.abc import Generator

    from homeassistant.core import HomeAssistant

PAYLOAD = {
    "contractType": "Variabel",
    "contractStartDate": "2025-04-11T00:00:00",
    "contractEndDate": None,
    "fixedElecTariff": 7.99,
    "tariffs": {"normal": 0.37083},
}


def result(refresh_token: str = "refresh-1") -> FetchResult:
    return FetchResult(
        refresh_token=refresh_token,
        contract_id="222",
        tariffs=parse_contract_info(PAYLOAD),
    )


@pytest.fixture
def entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="222",
        title="Teststraat 1",
        data={
            CONF_EMAIL: "user@example.com",
            CONF_REFRESH_TOKEN: "refresh-0",
            CONF_CONTRACT_ID: "222",
        },
    )
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
def api() -> Generator[MagicMock]:
    with patch("custom_components.budget_thuis_tarieven.TarievenApi") as cls:
        instance = cls.return_value
        instance.async_fetch = AsyncMock(return_value=result())
        yield instance


def _entity_id(hass: HomeAssistant, key: str) -> str:
    entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"222_{key}")
    assert entity_id is not None, key
    return entity_id


async def test_setup_creates_known_tariff_sensor(
    hass: HomeAssistant, entry: MockConfigEntry, api: MagicMock
) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    state = hass.states.get(_entity_id(hass, "fixed_electricity"))
    assert state is not None
    assert float(state.state) == pytest.approx(7.99)
    assert state.attributes["unit_of_measurement"] == "EUR/month"
    api.async_fetch.assert_awaited_once_with("refresh-0", contract_id="222")


async def test_contract_type_and_raw_fields_sensors(
    hass: HomeAssistant, entry: MockConfigEntry, api: MagicMock
) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert hass.states.get(_entity_id(hass, "contract_type")).state == "Variabel"
    raw = hass.states.get(_entity_id(hass, "contract_info_fields"))
    assert raw.state == "2"
    assert raw.attributes["fields"] == {
        "fixedElecTariff": pytest.approx(7.99),
        "tariffs.normal": pytest.approx(0.37083),
    }
    assert raw.attributes["payload"] == PAYLOAD


async def test_contract_date_sensors(
    hass: HomeAssistant, entry: MockConfigEntry, api: MagicMock
) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    start = hass.states.get(_entity_id(hass, "contract_start"))
    assert start.state == "2025-04-11"
    assert start.attributes["device_class"] == "date"
    assert hass.states.get(_entity_id(hass, "contract_end")).state == "unknown"
    assert hass.states.get(_entity_id(hass, "fixed_price_end")).state == "unknown"


async def test_rotated_refresh_token_is_persisted(
    hass: HomeAssistant, entry: MockConfigEntry, api: MagicMock
) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.data[CONF_REFRESH_TOKEN] == "refresh-1"


async def test_updates_once_a_day_with_latest_token(
    hass: HomeAssistant, entry: MockConfigEntry, api: MagicMock
) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    api.async_fetch.return_value = result("refresh-2")

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(hours=23))
    await hass.async_block_till_done()
    assert api.async_fetch.await_count == 1

    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(hours=25))
    await hass.async_block_till_done()
    assert api.async_fetch.await_count == 2
    api.async_fetch.assert_awaited_with("refresh-1", contract_id="222")
    assert entry.data[CONF_REFRESH_TOKEN] == "refresh-2"


async def test_auth_error_starts_reauth(
    hass: HomeAssistant, entry: MockConfigEntry, api: MagicMock
) -> None:
    api.async_fetch.side_effect = BudgetThuisAuthError("revoked")

    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert [f["context"]["source"] for f in flows] == ["reauth"]


async def test_connection_error_retries_setup(
    hass: HomeAssistant, entry: MockConfigEntry, api: MagicMock
) -> None:
    api.async_fetch.side_effect = BudgetThuisConnectionError("down")

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_unload(
    hass: HomeAssistant, entry: MockConfigEntry, api: MagicMock
) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
