from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import Scooter, SeatMoClient
from .const import DOMAIN, UPDATE_INTERVAL
from .errors import SeatMoError

_LOGGER = logging.getLogger(__name__)

type SeatMoConfigEntry = ConfigEntry[SeatMoCoordinator]


class SeatMoCoordinator(DataUpdateCoordinator[Scooter]):
    config_entry: SeatMoConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: SeatMoConfigEntry, client: SeatMoClient
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=UPDATE_INTERVAL,
        )
        self.client = client

    async def _async_update_data(self) -> Scooter:
        try:
            return await self.client.get_scooter()
        except SeatMoError as err:
            _LOGGER.debug("Update failed: %s", err, exc_info=True)
            error = ConfigEntryAuthFailed if err.needs_login else UpdateFailed
            raise error(**translated(err)) from err


def translated(err: SeatMoError) -> dict[str, Any]:
    return {
        "translation_domain": DOMAIN,
        "translation_key": err.reason.translation_key,
        "translation_placeholders": {"details": err.details},
    }
