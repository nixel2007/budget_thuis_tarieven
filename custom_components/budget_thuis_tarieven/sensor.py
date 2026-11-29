"""Sensors for the contract's tariffs."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, override

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_CONTRACT_ID, DOMAIN
from .coordinator import TarievenCoordinator
from .tariffs import DATE_FIELDS, KNOWN_FIELDS

if TYPE_CHECKING:
    from datetime import date

    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from . import TarievenConfigEntry


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TarievenConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add one sensor per known tariff plus two diagnostic sensors."""
    coordinator = entry.runtime_data
    entities: list[SensorEntity] = [
        KnownTariffSensor(coordinator, name) for name in KNOWN_FIELDS
    ]
    entities += [ContractDateSensor(coordinator, name) for name in DATE_FIELDS]
    entities += [ContractTypeSensor(coordinator), RawFieldsSensor(coordinator)]
    async_add_entities(entities)


class _Base(CoordinatorEntity[TarievenCoordinator], SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator: TarievenCoordinator, key: str) -> None:
        super().__init__(coordinator)
        contract_id = coordinator.config_entry.data[CONF_CONTRACT_ID]
        self._attr_unique_id = f"{contract_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, contract_id)},
            name=coordinator.config_entry.title,
            manufacturer="Budget Thuis",
            entry_type=DeviceEntryType.SERVICE,
        )


class KnownTariffSensor(_Base):
    """A tariff whose contract-info field is confirmed."""

    def __init__(self, coordinator: TarievenCoordinator, name: str) -> None:
        """Bind to one KNOWN_FIELDS entry."""
        super().__init__(coordinator, name)
        self._name = name
        self._attr_native_unit_of_measurement = KNOWN_FIELDS[name].unit

    @property
    @override
    def native_value(self) -> float | None:
        return self.coordinator.data.known.get(self._name)


class ContractDateSensor(_Base):
    """A contract date (start, end, end of the fixed-price period)."""

    _attr_device_class = SensorDeviceClass.DATE
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: TarievenCoordinator, name: str) -> None:
        """Bind to one DATE_FIELDS entry."""
        super().__init__(coordinator, name)
        self._name = name

    @property
    @override
    def native_value(self) -> date | None:
        return self.coordinator.data.dates.get(self._name)


class ContractTypeSensor(_Base):
    """Contract type as reported by the API."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: TarievenCoordinator) -> None:
        """Create the sensor."""
        super().__init__(coordinator, "contract_type")

    @property
    @override
    def native_value(self) -> str | None:
        return self.coordinator.data.contract_type


class RawFieldsSensor(_Base):
    """All numeric contract-info fields, to map the remaining tariffs."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: TarievenCoordinator) -> None:
        """Create the sensor."""
        super().__init__(coordinator, "contract_info_fields")

    @property
    @override
    def native_value(self) -> int:
        return len(self.coordinator.data.numeric_fields)

    @property
    @override
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "fields": dict(self.coordinator.data.numeric_fields),
            "payload": self.coordinator.data.payload,
        }
