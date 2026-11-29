"""Constants for the Budget Thuis Tarieven integration."""

from datetime import timedelta
from typing import Final

DOMAIN: Final = "budget_thuis_tarieven"

CONF_CONTRACT_ID: Final = "contract_id"
CONF_REFRESH_TOKEN: Final = "refresh_token"

API_URL: Final = "https://app.api.nutsservices.nl"
UPDATE_INTERVAL: Final = timedelta(hours=24)
