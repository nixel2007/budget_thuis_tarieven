"""Tests for parsing the contract-info payload."""

from __future__ import annotations

from datetime import date

import pytest

from custom_components.budget_thuis_tarieven.tariffs import (
    KNOWN_FIELDS,
    parse_contract_info,
)

PAYLOAD = {
    "contractType": "Variabel",
    "contractStartDate": "2025-03-01T00:00:00",
    "fixedElecTariff": 7.99,
    "someTariffs": {"normal": 0.37083, "low": "0,36640", "label": "x"},
    "items": [{"price": 1.75062}],
    "isActive": True,
}


def test_contract_type() -> None:
    assert parse_contract_info(PAYLOAD).contract_type == "Variabel"


def test_fixed_electricity_cost_is_a_known_field() -> None:
    known = parse_contract_info(PAYLOAD).known
    assert known["fixed_electricity"] == pytest.approx(7.99)
    assert KNOWN_FIELDS["fixed_electricity"].key == "fixedElecTariff"
    assert KNOWN_FIELDS["fixed_electricity"].unit == "EUR/month"


def test_all_numeric_fields_are_collected_with_dotted_paths() -> None:
    fields = parse_contract_info(PAYLOAD).numeric_fields
    assert fields == {
        "fixedElecTariff": pytest.approx(7.99),
        "someTariffs.normal": pytest.approx(0.37083),
        "someTariffs.low": pytest.approx(0.3664),
        "items.0.price": pytest.approx(1.75062),
    }


REAL_SHAPE = {
    "contractType": "Variable",
    "normalElecTariff": 0.4,
    "offPeakElecTariff": 0.3,
    "normalElecReturnTariff": 0.02,
    "normalGasTariff": 1.5,
    "fixedElecTariff": 6.5,
    "fixedGasTariff": 5.5,
}


@pytest.mark.parametrize(
    ("name", "value", "unit"),
    [
        ("electricity_normal", 0.4, "EUR/kWh"),
        ("electricity_low", 0.3, "EUR/kWh"),
        ("electricity_return", 0.02, "EUR/kWh"),
        ("gas", 1.5, "EUR/m³"),
        ("fixed_electricity", 6.5, "EUR/month"),
        ("fixed_gas", 5.5, "EUR/month"),
    ],
)
def test_contract_info_tariff_fields_are_known(
    name: str, value: float, unit: str
) -> None:
    assert parse_contract_info(REAL_SHAPE).known[name] == pytest.approx(value)
    assert KNOWN_FIELDS[name].unit == unit


def test_payload_is_kept_whole_with_personal_data_redacted() -> None:
    payload = {
        "contractType": "Variable",
        "startDate": "2025-03-01T00:00:00",
        "normalElecTariff": 0.4,
        "supplyAddress": {"street": "Teststraat", "houseNumber": 1},
        "tariffs": [
            {"id": 0, "validFrom": "2026-11-01", "customerEmail": "a@example.com"}
        ],
        "contactPerson": {"firstName": "Test", "lastName": "Persoon"},
        "iban": "NL00TEST0123456789",
    }

    assert parse_contract_info(payload).payload == {
        "contractType": "Variable",
        "startDate": "2025-03-01T00:00:00",
        "normalElecTariff": 0.4,
        "supplyAddress": "**REDACTED**",
        "tariffs": [
            {"id": 0, "validFrom": "2026-11-01", "customerEmail": "**REDACTED**"}
        ],
        "contactPerson": {"firstName": "**REDACTED**", "lastName": "**REDACTED**"},
        "iban": "**REDACTED**",
    }


def test_contract_dates_are_parsed() -> None:
    parsed = parse_contract_info(
        {
            "contractStartDate": "2025-04-11T00:00:00",
            "contractEndDate": "2027-04-10T00:00:00",
            "contractFixedPricePeriodEndDate": None,
        }
    )
    assert parsed.dates == {
        "contract_start": date(2025, 4, 11),
        "contract_end": date(2027, 4, 10),
        "fixed_price_end": None,
    }


def test_unparseable_or_missing_dates_are_none() -> None:
    parsed = parse_contract_info({"contractStartDate": "soon"})
    assert parsed.dates == {
        "contract_start": None,
        "contract_end": None,
        "fixed_price_end": None,
    }


def test_booleans_are_not_numbers() -> None:
    assert "isActive" not in parse_contract_info(PAYLOAD).numeric_fields


def test_missing_known_field_is_absent_not_zero() -> None:
    parsed = parse_contract_info({"contractType": "Dynamisch"})
    assert parsed.known == {}
    assert parsed.numeric_fields == {}
