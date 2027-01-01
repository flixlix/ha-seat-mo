from copy import deepcopy
import json

from aiohttp import ClientConnectionError
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMockResponse,
)

from custom_components.seat_mo.api import HOST
from custom_components.seat_mo.const import CONF_APP_TOKEN, DOMAIN

CONFIG = {CONF_EMAIL: "me@example.com", CONF_PASSWORD: "pw", CONF_APP_TOKEN: "APP"}
SCOOTER = {
    "data": {
        "type": "motorcycles",
        "id": "77",
        "attributes": {
            "vehicleIdentificationNumber": "UCYS01S0000000001",
            "ownerId": "owner-1",
            "licensePlate": "B 1234",
            "model": "MÓ 125",
            "energyGauge": 80,
            "range": 90,
            "odometer": 1234,
            "co2": 45600,
            "chargingBattery": True,
            "batteryOut": False,
            "inUse": False,
            "status": {"name": "operational", "reason": None},
            "location": {"latitude": 50.9, "longitude": 6.9},
            "lastConnectionTime": "2026-12-31T10:00:00.000Z",
        },
    }
}


class Backend:
    def __init__(self):
        self.scooter = deepcopy(SCOOTER)
        self.password = "pw"
        self.valid_tokens = set()
        self.refresh_valid = True
        self.offline = False
        self.scooter_error = None
        self.login_error = None
        self.auth_calls = []
        self.scooter_headers = None

    def _reply(self, method, url, status, payload=None):
        return AiohttpClientMockResponse(
            method, url, status, text="" if payload is None else json.dumps(payload)
        )

    def _issue(self):
        token = f"USER{len(self.auth_calls)}"
        self.valid_tokens = {token}
        return token

    def respond(self, method, url, headers, data):
        if self.offline:
            raise self.offline if self.offline is not True else ClientConnectionError
        token = headers["Authorization"].removeprefix("Bearer ")
        assert headers["Accept-Version"] == "v2"
        if url.path == "/api/auth/commands":
            body = json.loads(data)["data"]
            self.auth_calls.append(body["type"])
            assert token == "APP"
            if self.login_error:
                return self._reply(method, url, *self.login_error)
            if body["type"] == "refresh-token":
                if not self.refresh_valid:
                    return self._reply(method, url, 403, {"errors": [{"code": "009"}]})
                attributes = {"accessToken": self._issue()}
            elif body["attributes"]["password"] != self.password:
                return self._reply(method, url, 400, {"errors": [{"code": "103"}]})
            else:
                attributes = {"accessToken": self._issue(), "refreshToken": "R"}
            return self._reply(
                method, url, 200, {"data": {"id": "me", "attributes": attributes}}
            )
        if token not in self.valid_tokens:
            return self._reply(method, url, 401, {"errors": [{"code": "008"}]})
        if url.path == "/api/auth/services":
            services = [
                {"id": "other", "attributes": {"default": False}},
                {"id": "main", "attributes": {"default": True}},
            ]
            return self._reply(method, url, 200, {"data": services})
        self.scooter_headers = headers
        if self.scooter_error:
            return self._reply(method, url, *self.scooter_error)
        return self._reply(method, url, 200, self.scooter)


@pytest.fixture(autouse=True)
def _custom_integrations(enable_custom_integrations):
    return


@pytest.fixture
def backend(aioclient_mock):
    fake = Backend()

    def register(method, path):
        async def side_effect(called_method, url, data):
            headers = aioclient_mock.mock_calls[-1][3]
            return fake.respond(called_method.upper(), url, headers, data)

        aioclient_mock.request(method, HOST + path, side_effect=side_effect)

    register("post", "/api/auth/commands")
    register("get", "/api/auth/services")
    register("get", "/api/vehicles/me?type=motorcycles")
    return fake


@pytest.fixture
def entry(hass):
    config_entry = MockConfigEntry(
        domain=DOMAIN, title="SEAT MÓ", data=CONFIG, unique_id="77"
    )
    config_entry.add_to_hass(hass)
    return config_entry


@pytest.fixture
async def loaded(hass, backend, entry):
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry
