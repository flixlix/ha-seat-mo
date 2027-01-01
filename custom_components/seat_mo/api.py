from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime
from http import HTTPStatus
import json
import logging
from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout

from .errors import Reason, SeatMoError, SeatMoResponseError

_LOGGER = logging.getLogger(__name__)

HOST = "https://api.giravolta.io"
AUTH_PATH = "/api/auth/commands"
SERVICES_PATH = "/api/auth/services"
SCOOTER_PATH = "/api/vehicles/me"
APP_BUILD = "2107000"
TIMEOUT = ClientTimeout(total=30)


LOGIN_REASONS = {
    "008": Reason.APP_TOKEN_REJECTED,
    "014": Reason.APP_VERSION_BLOCKED,
    "021": Reason.APP_TOKEN_REJECTED,
    "103": Reason.WRONG_CREDENTIALS,
    "104": Reason.ACCOUNT_NOT_CONFIRMED,
    "110": Reason.TOO_MANY_ATTEMPTS,
    "117": Reason.WRONG_CREDENTIALS,
    "128": Reason.WRONG_CREDENTIALS,
    "131": Reason.TOO_MANY_ATTEMPTS,
    "137": Reason.WRONG_CREDENTIALS,
    "138": Reason.WRONG_CREDENTIALS,
    "2117": Reason.PASSWORD_EXPIRED,
}
LOGIN_STATUSES = (
    HTTPStatus.BAD_REQUEST,
    HTTPStatus.UNAUTHORIZED,
    HTTPStatus.FORBIDDEN,
)


@dataclass(frozen=True, slots=True)
class Scooter:
    id: str
    vin: str | None
    model: str | None
    battery_level: int | None
    range_km: int | None
    odometer_km: int | None
    co2_saved_g: int | None
    charging: bool | None
    battery_out: bool | None
    in_use: bool | None
    status: str | None
    status_reason: str | None
    latitude: float | None
    longitude: float | None
    last_connection: datetime | None
    raw: dict[str, Any]

    @classmethod
    def from_response(cls, payload: Any) -> Scooter:
        try:
            data = payload["data"]
            scooter_id = str(data["id"])
            attributes = data["attributes"]
            location = attributes.get("location") or {}
            status = attributes.get("status") or {}
            latitude = location.get("latitude")
            longitude = location.get("longitude")
        except (AttributeError, KeyError, TypeError) as err:
            raise SeatMoError(
                Reason.UNEXPECTED_RESPONSE, "scooter, missing data"
            ) from err
        if not latitude and not longitude:
            latitude = longitude = None
        return cls(
            id=scooter_id,
            vin=attributes.get("vehicleIdentificationNumber") or None,
            model=attributes.get("model") or None,
            battery_level=_known(attributes.get("energyGauge")),
            range_km=_known(attributes.get("range")),
            odometer_km=_known(attributes.get("odometer")),
            co2_saved_g=attributes.get("co2"),
            charging=attributes.get("chargingBattery"),
            battery_out=attributes.get("batteryOut"),
            in_use=attributes.get("inUse"),
            status=status.get("name") or None,
            status_reason=status.get("reason") or None,
            latitude=latitude,
            longitude=longitude,
            last_connection=_parse_datetime(attributes.get("lastConnectionTime")),
            raw=payload,
        )


def _known(value: int | None) -> int | None:
    return None if value is None or value < 0 else value


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _error_code(payload: Any) -> str | None:
    try:
        code = payload["errors"][0]["code"]
    except (IndexError, KeyError, TypeError):
        return None
    return None if code is None else str(code)


def _status_reason(status: int) -> Reason:
    if status == HTTPStatus.TOO_MANY_REQUESTS:
        return Reason.RATE_LIMITED
    if status >= HTTPStatus.INTERNAL_SERVER_ERROR:
        return Reason.SERVER_ERROR
    return Reason.REQUEST_REFUSED


def _login_reason(err: SeatMoResponseError) -> Reason | None:
    if err.status not in LOGIN_STATUSES:
        return None
    if err.code is not None:
        return LOGIN_REASONS.get(err.code, Reason.LOGIN_REJECTED)
    if err.status == HTTPStatus.UNAUTHORIZED:
        return Reason.APP_TOKEN_REJECTED
    return None


class SeatMoClient:
    def __init__(
        self, session: ClientSession, app_token: str, email: str, password: str
    ) -> None:
        self._session = session
        self._app_token = app_token
        self._email = email
        self._password = password
        self._access_token: str | None = None
        self._refresh_token: str | None = None
        self._service_id: str | None = None
        self._auth_lock = asyncio.Lock()

    async def get_scooter(self) -> Scooter:
        try:
            payload = await self._user_request(
                "scooter", "GET", SCOOTER_PATH, params={"type": "motorcycles"}
            )
        except SeatMoResponseError as err:
            if err.status == HTTPStatus.NOT_FOUND and err.code is not None:
                raise SeatMoError(Reason.NO_SCOOTER, err.details) from err
            raise
        return Scooter.from_response(payload)

    async def _user_request(
        self, action: str, method: str, path: str, **kwargs: Any
    ) -> Any:
        token = self._access_token or await self._renew(None)
        try:
            return await self._request(action, method, path, token, **kwargs)
        except SeatMoResponseError as err:
            if err.status != HTTPStatus.UNAUTHORIZED:
                raise
        token = await self._renew(token)
        try:
            return await self._request(action, method, path, token, **kwargs)
        except SeatMoResponseError as err:
            if err.status == HTTPStatus.UNAUTHORIZED:
                raise SeatMoError(Reason.SESSION_REJECTED, err.details) from err
            raise

    async def _renew(self, rejected_token: str | None) -> str:
        async with self._auth_lock:
            if self._access_token and self._access_token != rejected_token:
                return self._access_token
            if self._refresh_token:
                try:
                    return await self._authenticate(
                        "refresh-token", {"refreshToken": self._refresh_token}
                    )
                except SeatMoError as err:
                    if not err.needs_login:
                        raise
                    self._refresh_token = None
            token = await self._authenticate(
                "sign-in", {"email": self._email, "password": self._password}
            )
            self._service_id = await self._default_service(token)
            return token

    async def _authenticate(self, kind: str, attributes: dict[str, str]) -> str:
        self._access_token = None
        body = {"data": {"type": kind, "id": "me", "attributes": attributes}}
        try:
            payload = await self._request(
                kind, "POST", AUTH_PATH, self._app_token, body=body
            )
        except SeatMoResponseError as err:
            if reason := _login_reason(err):
                raise SeatMoError(reason, err.details) from err
            raise
        try:
            result = payload["data"]["attributes"]
            token = result["accessToken"]
        except (KeyError, TypeError) as err:
            raise SeatMoError(
                Reason.UNEXPECTED_RESPONSE, f"{kind}, missing data"
            ) from err
        self._refresh_token = result.get("refreshToken") or self._refresh_token
        self._access_token = token
        return token

    async def _default_service(self, token: str) -> str | None:
        try:
            services = (await self._request("services", "GET", SERVICES_PATH, token))[
                "data"
            ]
            default = next(
                (s for s in services if s.get("attributes", {}).get("default")),
                services[0] if services else None,
            )
            return default["id"] if default else None
        except (SeatMoError, AttributeError, KeyError, TypeError) as err:
            _LOGGER.debug("Continuing without a service id: %s", err)
            return None

    async def _request(
        self,
        action: str,
        method: str,
        path: str,
        token: str,
        *,
        body: dict[str, Any] | None = None,
        params: dict[str, str] | None = None,
    ) -> Any:
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept-Version": "v2",
            "Content-Type": "application/vnd.api+json",
            "mobile-os": "android",
            "mobile-app-name": "myseatmo",
            "mobile-build-number": APP_BUILD,
        }
        if self._service_id and path not in (AUTH_PATH, SERVICES_PATH):
            headers["service-id"] = self._service_id
        try:
            async with self._session.request(
                method,
                HOST + path,
                headers=headers,
                params=params,
                data=None if body is None else json.dumps(body),
                timeout=TIMEOUT,
            ) as response:
                status = response.status
                text = await response.text()
        except TimeoutError as err:
            raise SeatMoError(Reason.TIMEOUT, action) from err
        except ClientError as err:
            raise SeatMoError(
                Reason.CANNOT_CONNECT, f"{action}, {type(err).__name__}"
            ) from err
        except UnicodeDecodeError as err:
            raise SeatMoError(
                Reason.UNEXPECTED_RESPONSE, f"{action}, unreadable text"
            ) from err
        try:
            payload = json.loads(text) if text else None
        except ValueError as err:
            if status < HTTPStatus.BAD_REQUEST:
                raise SeatMoError(
                    Reason.UNEXPECTED_RESPONSE, f"{action}, HTTP {status}, no JSON"
                ) from err
            payload = None
        if status >= HTTPStatus.BAD_REQUEST:
            code = _error_code(payload)
            raise SeatMoResponseError(
                _status_reason(status),
                f"{action}, HTTP {status}, SEAT code {code or 'none'}",
                status,
                code,
            )
        return payload
