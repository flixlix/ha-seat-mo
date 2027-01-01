import json
from pathlib import Path

from aiohttp import ClientConnectionError, ServerTimeoutError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import pytest

from custom_components.seat_mo.api import SeatMoClient
from custom_components.seat_mo.errors import Reason, SeatMoError

ROOT = Path(__file__).parents[1]


def seat(status, code=None):
    return (status, {"errors": [{"code": code}]} if code else None)


@pytest.mark.parametrize(
    ("setup", "reason", "details", "needs_login"),
    [
        (
            {"login_error": seat(400, "103")},
            "MO-11",
            "sign-in, HTTP 400, SEAT code 103",
            True,
        ),
        (
            {"login_error": seat(403, "2117")},
            "MO-12",
            "sign-in, HTTP 403, SEAT code 2117",
            True,
        ),
        (
            {"login_error": seat(403, "104")},
            "MO-13",
            "sign-in, HTTP 403, SEAT code 104",
            True,
        ),
        (
            {"login_error": seat(400, "110")},
            "MO-14",
            "sign-in, HTTP 400, SEAT code 110",
            False,
        ),
        (
            {"login_error": seat(401)},
            "MO-15",
            "sign-in, HTTP 401, SEAT code none",
            True,
        ),
        (
            {"login_error": seat(403, "014")},
            "MO-16",
            "sign-in, HTTP 403, SEAT code 014",
            False,
        ),
        (
            {"login_error": seat(400, "555")},
            "MO-17",
            "sign-in, HTTP 400, SEAT code 555",
            True,
        ),
        (
            {"scooter_error": seat(401, "008")},
            "MO-18",
            "scooter, HTTP 401, SEAT code 008",
            True,
        ),
        (
            {"scooter_error": seat(404, "337")},
            "MO-21",
            "scooter, HTTP 404, SEAT code 337",
            False,
        ),
        (
            {"offline": ClientConnectionError("10.0.0.1")},
            "MO-31",
            "sign-in, ClientConnectionError",
            False,
        ),
        ({"offline": TimeoutError()}, "MO-32", "sign-in", False),
        ({"offline": ServerTimeoutError()}, "MO-32", "sign-in", False),
        (
            {"login_error": seat(502)},
            "MO-33",
            "sign-in, HTTP 502, SEAT code none",
            False,
        ),
        ({"scooter": {"data": None}}, "MO-34", "scooter, missing data", False),
        (
            {"scooter_error": seat(429)},
            "MO-35",
            "scooter, HTTP 429, SEAT code none",
            False,
        ),
        (
            {"scooter_error": seat(403, "005")},
            "MO-36",
            "scooter, HTTP 403, SEAT code 005",
            False,
        ),
    ],
)
async def test_reasons(hass, backend, setup, reason, details, needs_login):
    for key, value in setup.items():
        setattr(backend, key, value)
    client = SeatMoClient(async_get_clientsession(hass), "APP", "me@example.com", "pw")
    with pytest.raises(SeatMoError) as err:
        await client.get_scooter()
    assert err.value.reason is Reason(reason)
    assert err.value.details == details
    assert err.value.needs_login is needs_login


def test_every_reason_is_documented():
    strings = json.loads(
        (ROOT / "custom_components/seat_mo/translations/en.json").read_text()
    )
    errors = strings["config"]["error"]
    exceptions = strings["exceptions"]
    readme = (ROOT / "README.md").read_text()
    assert set(errors) == {reason.translation_key for reason in Reason}
    for reason in Reason:
        text = errors[reason.translation_key]
        assert reason.value in text
        assert f"| {reason.value} |" in readme
        if "{details}" in text:
            assert exceptions.pop(reason.translation_key)["message"] == text
    assert not exceptions
