from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import Scooter
from .coordinator import SeatMoConfigEntry, SeatMoCoordinator
from .entity import SeatMoEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class SeatMoBinarySensorDescription(BinarySensorEntityDescription):
    value_fn: Callable[[Scooter], bool | None]


BINARY_SENSORS = (
    SeatMoBinarySensorDescription(
        key="charging",
        device_class=BinarySensorDeviceClass.BATTERY_CHARGING,
        value_fn=lambda scooter: scooter.charging,
    ),
    SeatMoBinarySensorDescription(
        key="battery_removed",
        value_fn=lambda scooter: scooter.battery_out,
    ),
    SeatMoBinarySensorDescription(
        key="in_use",
        value_fn=lambda scooter: scooter.in_use,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SeatMoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities(
        SeatMoBinarySensor(entry.runtime_data, description)
        for description in BINARY_SENSORS
    )


class SeatMoBinarySensor(SeatMoEntity, BinarySensorEntity):
    entity_description: SeatMoBinarySensorDescription

    def __init__(
        self,
        coordinator: SeatMoCoordinator,
        description: SeatMoBinarySensorDescription,
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        return self.entity_description.value_fn(self.coordinator.data)
