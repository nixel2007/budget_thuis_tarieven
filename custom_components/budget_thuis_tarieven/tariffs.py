"""Parse the contract-info payload of the Budget Thuis app API.

KNOWN_FIELDS holds the fields confirmed against the MijnBudget portal's
"Jouw tarieven per periode" for a variable contract (amounts incl. btw).
Every numeric field is also collected under its dotted path, so fields of
other contract types can be mapped from a real payload.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any


@dataclass(slots=True, frozen=True)
class KnownField:
    """A contract-info field whose meaning is confirmed."""

    key: str
    unit: str


KNOWN_FIELDS: dict[str, KnownField] = {
    "electricity_normal": KnownField(key="normalElecTariff", unit="EUR/kWh"),
    "electricity_low": KnownField(key="offPeakElecTariff", unit="EUR/kWh"),
    "electricity_return": KnownField(key="normalElecReturnTariff", unit="EUR/kWh"),
    "gas": KnownField(key="normalGasTariff", unit="EUR/m³"),
    "fixed_electricity": KnownField(key="fixedElecTariff", unit="EUR/month"),
    "fixed_gas": KnownField(key="fixedGasTariff", unit="EUR/month"),
}


@dataclass(slots=True)
class ContractTariffs:
    """Tariffs of one contract, as far as contract-info exposes them."""

    contract_type: str | None
    known: dict[str, float] = field(default_factory=dict)
    numeric_fields: dict[str, float] = field(default_factory=dict)
    payload: dict[str, Any] = field(default_factory=dict)
    dates: dict[str, date | None] = field(default_factory=dict)


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip().replace(",", "."))
        except ValueError:
            return None
    return None


DATE_FIELDS: dict[str, str] = {
    "contract_start": "contractStartDate",
    "contract_end": "contractEndDate",
    "fixed_price_end": "contractFixedPricePeriodEndDate",
}


def _date(value: Any) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


REDACTED = "**REDACTED**"
_PERSONAL_KEY_PARTS = (
    "address",
    "street",
    "housenumber",
    "zipcode",
    "postalcode",
    "city",
    "email",
    "phone",
    "iban",
    "firstname",
    "lastname",
    "initials",
)


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: REDACTED
            if any(part in str(key).casefold() for part in _PERSONAL_KEY_PARTS)
            else _redact(child)
            for key, child in value.items()
        }
    if isinstance(value, list):
        return [_redact(child) for child in value]
    return value


def _collect(value: Any, path: str, out: dict[str, float]) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            _collect(child, f"{path}.{key}" if path else str(key), out)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _collect(child, f"{path}.{index}", out)
    elif path and (number := _number(value)) is not None:
        out[path] = number


def parse_contract_info(payload: dict[str, Any]) -> ContractTariffs:
    """Extract tariffs from a contract-info response."""
    numeric: dict[str, float] = {}
    _collect(payload, "", numeric)
    known = {
        name: numeric[spec.key]
        for name, spec in KNOWN_FIELDS.items()
        if spec.key in numeric
    }
    contract_type = payload.get("contractType")
    return ContractTariffs(
        contract_type=contract_type if isinstance(contract_type, str) else None,
        known=known,
        numeric_fields=numeric,
        payload=_redact(payload),
        dates={name: _date(payload.get(key)) for name, key in DATE_FIELDS.items()},
    )
