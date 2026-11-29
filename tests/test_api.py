"""Tests for the API client against mocked HTTP. All data is fictional."""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiobudgetthuis import BudgetThuisAuthError, BudgetThuisConnectionError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import pytest

from custom_components.budget_thuis_tarieven.api import TarievenApi

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from pytest_homeassistant_custom_component.test_util.aiohttp import (
        AiohttpClientMocker,
    )

ACCOUNTS = "https://accounts.example"
API = "https://api.example"
TOKEN_URL = f"{ACCOUNTS}/connect/token"
CONTACT_URL = f"{API}/home/v1/contactPerson"
PICKER_URL = f"{API}/energy/v2/customer/productPicker"


def info_url(contract_id: str) -> str:
    return f"{API}/energy/v1/customer/{contract_id}/contract-info"


TOKENS = {"access_token": "acc", "refresh_token": "new-refresh", "expires_in": 3600}
CONTACT = {
    "contactPerson": {
        "customers": [{"productCustomers": [{"productCustomerId": 4242}]}]
    }
}
PICKER = {
    "contractsInfo": [
        {"contractId": 111, "contractStatus": "Ended", "contractType": "Vast"},
        {"contractId": 222, "contractStatus": "Active", "contractType": "Variabel"},
    ]
}
INFO = {"contractType": "Variabel", "fixedElecTariff": 7.99}


@pytest.fixture
async def api(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> TarievenApi:
    return TarievenApi(
        async_get_clientsession(hass), api_url=API, accounts_url=ACCOUNTS
    )


async def test_fetch_discovers_active_contract(
    api: TarievenApi, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.post(TOKEN_URL, json=TOKENS)
    aioclient_mock.get(CONTACT_URL, json=CONTACT)
    aioclient_mock.post(PICKER_URL, json=PICKER)
    aioclient_mock.get(info_url("222"), json=INFO)

    result = await api.async_fetch("old-refresh")

    assert result.contract_id == "222"
    assert result.refresh_token == "new-refresh"
    assert result.tariffs.contract_type == "Variabel"
    assert result.tariffs.known["fixed_electricity"] == pytest.approx(7.99)


async def test_fetch_with_known_contract_skips_discovery(
    api: TarievenApi, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.post(TOKEN_URL, json=TOKENS)
    aioclient_mock.get(info_url("222"), json=INFO)

    result = await api.async_fetch("old-refresh", contract_id="222")

    assert result.contract_id == "222"
    called = [str(url) for _method, url, _data, _headers in aioclient_mock.mock_calls]
    assert CONTACT_URL not in called


async def test_contract_info_sends_bearer_token(
    api: TarievenApi, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.post(TOKEN_URL, json=TOKENS)
    aioclient_mock.get(info_url("222"), json=INFO)

    await api.async_fetch("old-refresh", contract_id="222")

    _method, _url, _data, headers = aioclient_mock.mock_calls[-1]
    assert headers["Authorization"] == "Bearer acc"


async def test_refresh_token_kept_when_server_does_not_rotate(
    api: TarievenApi, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.post(TOKEN_URL, json={"access_token": "acc", "expires_in": 60})
    aioclient_mock.get(info_url("222"), json=INFO)

    result = await api.async_fetch("old-refresh", contract_id="222")

    assert result.refresh_token == "old-refresh"


async def test_rejected_refresh_token_is_auth_error(
    api: TarievenApi, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.post(TOKEN_URL, status=400)

    with pytest.raises(BudgetThuisAuthError):
        await api.async_fetch("old-refresh", contract_id="222")


async def test_contract_info_401_is_auth_error(
    api: TarievenApi, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.post(TOKEN_URL, json=TOKENS)
    aioclient_mock.get(info_url("222"), status=401)

    with pytest.raises(BudgetThuisAuthError):
        await api.async_fetch("old-refresh", contract_id="222")


async def test_contract_info_500_is_connection_error(
    api: TarievenApi, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.post(TOKEN_URL, json=TOKENS)
    aioclient_mock.get(info_url("222"), status=500)

    with pytest.raises(BudgetThuisConnectionError):
        await api.async_fetch("old-refresh", contract_id="222")


async def test_no_single_active_contract_is_connection_error(
    api: TarievenApi, aioclient_mock: AiohttpClientMocker
) -> None:
    aioclient_mock.post(TOKEN_URL, json=TOKENS)
    aioclient_mock.get(CONTACT_URL, json=CONTACT)
    aioclient_mock.post(
        PICKER_URL,
        json={"contractsInfo": [{"contractId": 1, "contractStatus": "Ended"}]},
    )

    with pytest.raises(BudgetThuisConnectionError, match="active contract"):
        await api.async_fetch("old-refresh")
