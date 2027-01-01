from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import SeatMoCoordinator


class SeatMoEntity(CoordinatorEntity[SeatMoCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: SeatMoCoordinator, key: str) -> None:
        super().__init__(coordinator)
        scooter = coordinator.data
        self._attr_unique_id = f"{scooter.id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, scooter.id)},
            manufacturer="SEAT",
            model=scooter.model,
            name="SEAT MÓ",
            serial_number=scooter.vin,
        )
