from datetime import timedelta

from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.seat_mo.diagnostics import async_get_config_entry_diagnostics


async def poll(hass):
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=6))
    await hass.async_block_till_done(wait_background_tasks=True)


async def test_entities(hass, backend, loaded):
    expected = {
        "sensor.seat_mo_battery": "80",
        "sensor.seat_mo_range": "90",
        "sensor.seat_mo_odometer": "1234",
        "sensor.seat_mo_co2_saved": "45.6",
        "sensor.seat_mo_last_connection": "2026-12-31T10:00:00+00:00",
        "sensor.seat_mo_status": "operational",
        "binary_sensor.seat_mo_charging": "on",
        "binary_sensor.seat_mo_battery_removed": "off",
        "binary_sensor.seat_mo_in_use": "off",
    }
    assert {key: hass.states.get(key).state for key in expected} == expected
    tracker = hass.states.get("device_tracker.seat_mo_location")
    assert (tracker.attributes["latitude"], tracker.attributes["longitude"]) == (
        50.9,
        6.9,
    )
    assert backend.scooter_headers["service-id"] == "main"


async def test_unknown_values(hass, backend, entry):
    attributes = backend.scooter["data"]["attributes"]
    attributes.update(
        energyGauge=-1, range=-1, location=None, status=None, lastConnectionTime=None
    )
    del attributes["chargingBattery"]
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    for entity_id in (
        "sensor.seat_mo_battery",
        "sensor.seat_mo_range",
        "sensor.seat_mo_last_connection",
        "binary_sensor.seat_mo_charging",
        "device_tracker.seat_mo_location",
    ):
        assert hass.states.get(entity_id).state == "unknown"


async def test_no_controls(hass, loaded):
    entries = er.async_entries_for_config_entry(er.async_get(hass), loaded.entry_id)
    assert {entry.domain for entry in entries} == {
        "binary_sensor",
        "device_tracker",
        "sensor",
    }


async def test_expired_token_is_refreshed(hass, backend, loaded):
    backend.valid_tokens.clear()
    backend.scooter["data"]["attributes"]["energyGauge"] = 42
    await poll(hass)
    assert backend.auth_calls == ["sign-in", "refresh-token"]
    assert hass.states.get("sensor.seat_mo_battery").state == "42"


async def test_rejected_refresh_signs_in_again(hass, backend, loaded):
    backend.valid_tokens.clear()
    backend.refresh_valid = False
    await poll(hass)
    assert backend.auth_calls == ["sign-in", "refresh-token", "sign-in"]
    assert hass.states.get("sensor.seat_mo_battery").state == "80"


async def test_changed_password_starts_reauth(hass, backend, loaded):
    backend.valid_tokens.clear()
    backend.refresh_valid = False
    backend.password = "changed"
    await poll(hass)
    flows = hass.config_entries.flow.async_progress()
    assert [flow["step_id"] for flow in flows] == ["reauth_confirm"]


async def test_offline_recovers(hass, backend, loaded):
    backend.offline = True
    await poll(hass)
    assert hass.states.get("sensor.seat_mo_battery").state == "unavailable"
    backend.offline = False
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=15))
    await hass.async_block_till_done(wait_background_tasks=True)
    assert hass.states.get("sensor.seat_mo_battery").state == "80"
    assert backend.auth_calls == ["sign-in"]


async def test_setup_retries_and_unloads(hass, backend, entry):
    backend.offline = True
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    backend.offline = False
    await hass.config_entries.async_reload(entry.entry_id)
    assert entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_diagnostics_hide_private_data(hass, backend, loaded):
    dump = str(await async_get_config_entry_diagnostics(hass, loaded))
    for secret in ("UCYS01S", "B 1234", "50.9", "6.9", "'77'", "owner-1"):
        assert secret not in dump
    assert "energyGauge" in dump


async def test_diagnostics_explain_failed_setup(hass, backend, entry):
    backend.login_error = (503,)
    await hass.config_entries.async_setup(entry.entry_id)
    dump = await async_get_config_entry_diagnostics(hass, entry)
    assert dump["state"] == "setup_retry"
    assert "MO-33: sign-in, HTTP 503, SEAT code none" in dump["reason"]
    assert "scooter" not in dump


async def test_diagnostics_show_last_error(hass, backend, loaded):
    backend.offline = True
    await poll(hass)
    dump = await async_get_config_entry_diagnostics(hass, loaded)
    assert dump["last_update_success"] is False
    assert "MO-31: scooter, ClientConnectionError" in dump["last_error"]
