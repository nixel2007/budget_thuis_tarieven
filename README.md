# Budget Thuis Tarieven

Unofficial Home Assistant integration that reads the tariffs of your
Budget Thuis (formerly Budget Energie) energy contract once a day.

**Status: prototype**, verified with a variable contract.

| Sensor | contract-info field | Unit |
|---|---|---|
| Normaaltarief stroom | `normalElecTariff` | EUR/kWh |
| Daltarief stroom | `offPeakElecTariff` | EUR/kWh |
| Terugleververgoeding stroom | `normalElecReturnTariff` | EUR/kWh |
| Gastarief | `normalGasTariff` | EUR/m³ |
| Vaste kosten stroom | `fixedElecTariff` | EUR/month |
| Vaste kosten gas | `fixedGasTariff` | EUR/month |

Amounts include btw. The API returns only the current tariffs, not those
of the next period.

Diagnostic sensors: *Contract type*, *Contract start*, *Contract end* and
*End of fixed-price period* (dates, unknown when the contract has none). The
diagnostic sensor *Contract-info fields* lists every
numeric field the API returns, to map fields of other contract types.

## How it works

1. Enter the e-mail address of your MijnBudget account. Budget Thuis e-mails
   a login link.
2. Copy the address of the *Direct inloggen* button (do not click it) and
   paste it into the form.
3. Only the OAuth refresh token is stored. Once a day the integration
   refreshes it, reads `contract-info` of your active contract from the
   Budget Thuis app API and updates the sensors.

If Budget Thuis revokes the session, Home Assistant asks you to log in again.

## Installation (HACS)

Add this repository as a custom repository of type *Integration*, install
*Budget Thuis Tarieven*, restart Home Assistant and add the integration under
Settings → Devices & services.

## Development

```sh
uv venv -p 3.14 .venv
uv pip install -p .venv pytest-homeassistant-custom-component==0.13.357 aiobudgetthuis==0.1.1 ruff==0.16.4
.venv/bin/pytest
.venv/bin/ruff check . && .venv/bin/ruff format --check .
```

## Credits

The login-link flow (`auth.py` and its tests) is taken from
[B0bWa/ha-budget-thuis](https://github.com/B0bWa/ha-budget-thuis), a fork of
[jdolieslager/ha-budget-thuis](https://github.com/jdolieslager/ha-budget-thuis),
MIT License, see `LICENSE-ha-budget-thuis`.

Not affiliated with or endorsed by Budget Thuis.
