from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfLength, UnitOfMass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import Scooter
from .coordinator import SeatMoConfigEntry, SeatMoCoordinator
from .entity import SeatMoEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class SeatMoSensorDescription(SensorEntityDescription):
    value_fn: Callable[[Scooter], int | str | datetime | None]


SENSORS = (
    SeatMoSensorDescription(
        key="battery",
        device_class=SensorDeviceClass.BATTERY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda scooter: scooter.battery_level,
    ),
    SeatMoSensorDescription(
        key="range",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda scooter: scooter.range_km,
    ),
    SeatMoSensorDescription(
        key="odometer",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda scooter: scooter.odometer_km,
    ),
    SeatMoSensorDescription(
        key="co2_saved",
        device_class=SensorDeviceClass.WEIGHT,
        native_unit_of_measurement=UnitOfMass.GRAMS,
        suggested_unit_of_measurement=UnitOfMass.KILOGRAMS,
        suggested_display_precision=1,
        value_fn=lambda scooter: scooter.co2_saved_g,
    ),
    SeatMoSensorDescription(
        key="last_connection",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda scooter: scooter.last_connection,
    ),
    SeatMoSensorDescription(
        key="status",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda scooter: scooter.status,
    ),
    SeatMoSensorDescription(
        key="status_reason",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda scooter: scooter.status_reason,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SeatMoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities(
        SeatMoSensor(entry.runtime_data, description) for description in SENSORS
    )


class SeatMoSensor(SeatMoEntity, SensorEntity):
    entity_description: SeatMoSensorDescription

    def __init__(
        self, coordinator: SeatMoCoordinator, description: SeatMoSensorDescription
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> int | str | datetime | None:
        return self.entity_description.value_fn(self.coordinator.data)
