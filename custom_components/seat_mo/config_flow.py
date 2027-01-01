from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

from homeassistant.components.file_upload import process_uploaded_file
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    FileSelector,
    FileSelectorConfig,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
import voluptuous as vol

from .api import Scooter, SeatMoClient
from .apk import read_app_token
from .const import CONF_APP_FILE, CONF_APP_TOKEN, DOMAIN
from .errors import Reason, SeatMoError

_LOGGER = logging.getLogger(__name__)

APP_FILE_GUIDE = "https://github.com/flixlix/ha-seat-mo#app-file"

PASSWORD_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
REAUTH_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_PASSWORD): PASSWORD_SELECTOR,
        vol.Optional(CONF_APP_FILE): FileSelector(
            FileSelectorConfig(accept=".apk,.apks,.apkm,.xapk,.zip")
        ),
        vol.Optional(CONF_APP_TOKEN): PASSWORD_SELECTOR,
    }
)
USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_EMAIL): TextSelector(
            TextSelectorConfig(type=TextSelectorType.EMAIL)
        ),
    }
).extend(REAUTH_SCHEMA.schema)


class SeatMoConfigFlow(ConfigFlow, domain=DOMAIN):
    _details = ""

    async def _resolve_token(
        self, user_input: dict[str, Any]
    ) -> tuple[dict[str, Any], dict[str, str]]:
        data = {**user_input}
        if file_id := data.pop(CONF_APP_FILE, None):
            try:
                data[CONF_APP_TOKEN] = await self.hass.async_add_executor_job(
                    _read_upload, self.hass, file_id
                )
            except SeatMoError as err:
                return data, self._error(err, CONF_APP_FILE)
            return data, {}
        token = data.get(CONF_APP_TOKEN, "").strip().removeprefix("MO_APP_TOKEN=")
        data[CONF_APP_TOKEN] = token
        if token:
            return data, {}
        return data, {"base": Reason.TOKEN_REQUIRED.translation_key}

    def _error(self, err: SeatMoError, field: str = "base") -> dict[str, str]:
        _LOGGER.warning("Setup failed: %s", err)
        self._details = err.details
        return {field: err.reason.translation_key}

    async def _validate(
        self, data: Mapping[str, Any]
    ) -> tuple[Scooter | None, dict[str, str]]:
        client = SeatMoClient(
            async_get_clientsession(self.hass),
            data[CONF_APP_TOKEN],
            data[CONF_EMAIL],
            data[CONF_PASSWORD],
        )
        try:
            return await client.get_scooter(), {}
        except SeatMoError as err:
            return None, self._error(err)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input, errors = await self._resolve_token(user_input)
            scooter = None
            if not errors:
                scooter, errors = await self._validate(user_input)
            if scooter:
                await self.async_set_unique_id(scooter.id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title="SEAT MÓ", data=user_input)
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, user_input),
            description_placeholders={
                "guide": APP_FILE_GUIDE,
                "details": self._details,
            },
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        token = entry.data[CONF_APP_TOKEN]
        if user_input is not None:
            user_input, errors = await self._resolve_token(user_input)
            token = user_input.get(CONF_APP_TOKEN) or token
            scooter = None
            if not errors:
                scooter, errors = await self._validate({**entry.data, **user_input})
            if scooter:
                await self.async_set_unique_id(scooter.id)
                self._abort_if_unique_id_mismatch(reason="wrong_scooter")
                return self.async_update_reload_and_abort(
                    entry, data_updates=user_input
                )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=self.add_suggested_values_to_schema(
                REAUTH_SCHEMA, {CONF_APP_TOKEN: token}
            ),
            description_placeholders={
                "email": entry.data[CONF_EMAIL],
                "guide": APP_FILE_GUIDE,
                "details": self._details,
            },
            errors=errors,
        )


def _read_upload(hass: HomeAssistant, file_id: str) -> str:
    try:
        with process_uploaded_file(hass, file_id) as path:
            return read_app_token(path)
    except ValueError as err:
        raise SeatMoError(Reason.APP_FILE_MISSING, str(err)) from err
