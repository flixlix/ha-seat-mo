from aiohttp import FormData
from homeassistant.components.file_upload import DOMAIN as FILE_UPLOAD
from homeassistant.config_entries import SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.setup import async_setup_component
import pytest

from custom_components.seat_mo.const import DOMAIN

from .app_file import apk
from .conftest import CONFIG

LOGIN = {"email": "me@example.com", "password": "pw"}


async def submit(hass, data):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    return await hass.config_entries.flow.async_configure(result["flow_id"], data)


async def test_user_flow(hass, backend):
    result = await submit(hass, {**CONFIG, "app_token": " MO_APP_TOKEN=APP\n"})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == CONFIG
    assert result["result"].unique_id == "77"


@pytest.mark.parametrize(
    ("setup", "error"),
    [
        ({"password": "other"}, "wrong_credentials"),
        ({"offline": True}, "cannot_connect"),
        ({"scooter_error": (404, {"errors": [{"code": "300"}]})}, "no_scooter"),
        ({"scooter_error": (404, {"error": "Not Found"})}, "request_refused"),
        ({"scooter": {"data": None}}, "unexpected_response"),
    ],
)
async def test_errors_can_be_corrected(hass, backend, setup, error):
    original = {key: getattr(backend, key) for key in setup}
    for key, value in setup.items():
        setattr(backend, key, value)
    result = await submit(hass, CONFIG)
    assert result["errors"] == {"base": error}
    for key, value in original.items():
        setattr(backend, key, value)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], CONFIG)
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_already_configured(hass, backend, entry):
    result = await submit(hass, CONFIG)
    assert result["reason"] == "already_configured"


@pytest.mark.parametrize(
    ("scooter_id", "reason", "password"),
    [("77", "reauth_successful", "new"), ("88", "wrong_scooter", "pw")],
)
async def test_reauth(hass, backend, entry, scooter_id, reason, password):
    backend.password = "new"
    backend.scooter["data"]["id"] = scooter_id
    result = await entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"password": "new", "app_token": "APP"}
    )
    await hass.async_block_till_done()
    assert result["reason"] == reason
    assert entry.data["password"] == password


@pytest.fixture
async def upload(hass, hass_client):
    assert await async_setup_component(hass, FILE_UPLOAD, {})
    client = await hass_client()

    async def send(data):
        form = FormData()
        form.add_field("file", data, filename="base.apk")
        response = await client.post("/api/file_upload", data=form)
        assert response.status == 200
        return (await response.json())["file_id"]

    return send


def uploads_left(hass):
    return list(hass.data[FILE_UPLOAD].temp_dir.iterdir())


async def test_user_flow_with_app_file(hass, upload, backend):
    file_id = await upload(apk({"public_token_release": "APP"}))
    result = await submit(hass, {**LOGIN, "app_token": "OLD", "app_file": file_id})
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == CONFIG
    assert not uploads_left(hass)


async def test_app_file_is_not_needed_twice(hass, upload, backend):
    file_id = await upload(apk({"public_token_release": "APP"}))
    result = await submit(hass, {**LOGIN, "password": "typo", "app_file": file_id})
    assert result["errors"] == {"base": "wrong_credentials"}
    suggested = {
        str(key): (key.description or {}).get("suggested_value")
        for key in result["data_schema"].schema
    }
    assert suggested["app_token"] == "APP"
    assert suggested["app_file"] is None


async def test_wrong_app_file(hass, upload, backend):
    file_id = await upload(b"not an app")
    result = await submit(hass, {**LOGIN, "app_file": file_id})
    assert result["errors"] == {"app_file": "app_file_unreadable"}
    assert not uploads_left(hass)
    assert not backend.auth_calls
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {**LOGIN, "app_file": file_id}
    )
    assert result["errors"] == {"app_file": "app_file_missing"}


async def test_token_or_app_file_is_required(hass, backend):
    result = await submit(hass, LOGIN)
    assert result["errors"] == {"base": "token_required"}
    assert not backend.auth_calls


async def test_reauth_with_app_file(hass, upload, backend, entry):
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, "app_token": "OLD"}
    )
    file_id = await upload(apk({"public_token_release": "APP"}))
    result = await entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"password": "pw", "app_token": "OLD", "app_file": file_id},
    )
    await hass.async_block_till_done()
    assert result["reason"] == "reauth_successful"
    assert entry.data == CONFIG
