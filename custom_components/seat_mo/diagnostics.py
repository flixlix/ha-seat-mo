from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .coordinator import SeatMoConfigEntry

TO_REDACT = {
    "id",
    "image",
    "label",
    "latitude",
    "licensePlate",
    "links",
    "longitude",
    "ownerId",
    "vehicleIdentificationNumber",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: SeatMoConfigEntry
) -> dict[str, Any]:
    result: dict[str, Any] = {"state": entry.state.value, "reason": entry.reason}
    if coordinator := getattr(entry, "runtime_data", None):
        result["last_update_success"] = coordinator.last_update_success
        result["last_error"] = (
            str(coordinator.last_exception) if coordinator.last_exception else None
        )
        result["scooter"] = async_redact_data(coordinator.data.raw, TO_REDACT)
    return result
