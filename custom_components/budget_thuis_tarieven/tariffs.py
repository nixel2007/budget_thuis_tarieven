"""Parse the contract-info payload of the Budget Thuis app API.

Only ``fixedElecTariff`` is confirmed (aiobudgetthuis reads it as the fixed
supply cost). The names of the other tariff fields are not documented, so
every numeric field is also collected under its dotted path; once a real
payload shows which path holds which tariff, it goes into KNOWN_FIELDS.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True, frozen=True)
class KnownField:
    """A contract-info field whose meaning is confirmed."""

    key: str
    unit: str


KNOWN_FIELDS: dict[str, KnownField] = {
    "fixed_electricity": KnownField(key="fixedElecTariff", unit="EUR/month"),
}


@dataclass(slots=True)
class ContractTariffs:
    """Tariffs of one contract, as far as contract-info exposes them."""

    contract_type: str | None
    known: dict[str, float] = field(default_factory=dict)
    numeric_fields: dict[str, float] = field(default_factory=dict)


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
    )
