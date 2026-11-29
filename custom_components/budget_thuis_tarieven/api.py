"""Fetch a contract's tariffs from the Budget Thuis app API."""

from __future__ import annotations

from dataclasses import dataclass
import json
from typing import TYPE_CHECKING, Any
from urllib.parse import quote

from aiobudgetthuis import (
    BudgetThuisAuthError,
    BudgetThuisClient,
    BudgetThuisConnectionError,
)
from aiobudgetthuis.client import USER_AGENT
import aiohttp

from .const import API_URL
from .tariffs import ContractTariffs, parse_contract_info

if TYPE_CHECKING:
    from aiobudgetthuis import Contract

ACCOUNTS_URL = "https://accounts.budgetthuis.nl"

_HTTP_OK = 200
_TRANSPORT_ERRORS = (TimeoutError, aiohttp.ClientError, json.JSONDecodeError)


@dataclass(slots=True)
class FetchResult:
    """One successful fetch: tariffs plus the (possibly rotated) refresh token."""

    refresh_token: str
    contract_id: str
    tariffs: ContractTariffs


class TarievenApi:
    """Refresh the token, find the contract and read its contract-info."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        api_url: str = API_URL,
        accounts_url: str = ACCOUNTS_URL,
    ) -> None:
        """Wrap a caller-managed session."""
        self._session = session
        self._api = api_url.rstrip("/")
        self._client = BudgetThuisClient(
            session, accounts_url=accounts_url, api_url=api_url
        )

    async def async_fetch(
        self, refresh_token: str, contract_id: str | None = None
    ) -> FetchResult:
        """Fetch tariffs; without contract_id the only active contract is used."""
        tokens = await self._client.refresh(refresh_token)
        if contract_id is None:
            contract_id = (await self.async_active_contract(tokens.access_token)).id
        payload = await self.async_contract_info(tokens.access_token, contract_id)
        return FetchResult(
            refresh_token=tokens.refresh_token,
            contract_id=contract_id,
            tariffs=parse_contract_info(payload),
        )

    async def async_active_contract(self, access_token: str) -> Contract:
        """Return the account's only active contract."""
        active = [
            c
            for c in await self._client.async_get_contracts(access_token)
            if c.is_active
        ]
        if len(active) != 1:
            raise BudgetThuisConnectionError(
                f"expected one active contract, found {len(active)}"
            )
        return active[0]

    async def async_contract_info(
        self, access_token: str, contract_id: str
    ) -> dict[str, Any]:
        """Return the raw contract-info payload."""
        url = f"{self._api}/energy/v1/customer/{quote(contract_id, safe='')}/contract-info"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        }
        try:
            async with self._session.get(url, headers=headers) as response:
                if response.status in (401, 403):
                    raise BudgetThuisAuthError(
                        f"contract-info: status {response.status}"
                    )
                if response.status != _HTTP_OK:
                    raise BudgetThuisConnectionError(
                        f"contract-info: status {response.status}"
                    )
                data = await response.json()
        except _TRANSPORT_ERRORS as err:
            raise BudgetThuisConnectionError(str(err)) from err
        if not isinstance(data, dict):
            raise BudgetThuisConnectionError("contract-info: unexpected payload shape")
        return data
