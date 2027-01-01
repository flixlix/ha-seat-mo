from __future__ import annotations

from homeassistant.components.device_tracker import TrackerEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import SeatMoConfigEntry
from .entity import SeatMoEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SeatMoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([SeatMoTracker(entry.runtime_data, "location")])


class SeatMoTracker(SeatMoEntity, TrackerEntity):
    @property
    def latitude(self) -> float | None:
        return self.coordinator.data.latitude

    @property
    def longitude(self) -> float | None:
        return self.coordinator.data.longitude
