from __future__ import annotations

from enum import Enum


class Reason(Enum):
    WRONG_CREDENTIALS = "MO-11"
    PASSWORD_EXPIRED = "MO-12"
    ACCOUNT_NOT_CONFIRMED = "MO-13"
    TOO_MANY_ATTEMPTS = "MO-14"
    APP_TOKEN_REJECTED = "MO-15"
    APP_VERSION_BLOCKED = "MO-16"
    LOGIN_REJECTED = "MO-17"
    SESSION_REJECTED = "MO-18"
    NO_SCOOTER = "MO-21"
    CANNOT_CONNECT = "MO-31"
    TIMEOUT = "MO-32"
    SERVER_ERROR = "MO-33"
    UNEXPECTED_RESPONSE = "MO-34"
    RATE_LIMITED = "MO-35"
    REQUEST_REFUSED = "MO-36"
    APP_FILE_UNREADABLE = "MO-41"
    APP_FILE_WITHOUT_TOKEN = "MO-42"
    APP_FILE_MISSING = "MO-43"
    TOKEN_REQUIRED = "MO-44"

    @property
    def translation_key(self) -> str:
        return self.name.lower()


NEEDS_LOGIN = {
    Reason.WRONG_CREDENTIALS,
    Reason.PASSWORD_EXPIRED,
    Reason.ACCOUNT_NOT_CONFIRMED,
    Reason.APP_TOKEN_REJECTED,
    Reason.LOGIN_REJECTED,
    Reason.SESSION_REJECTED,
}


class SeatMoError(Exception):
    def __init__(self, reason: Reason, details: str) -> None:
        super().__init__(f"{reason.value} {reason.translation_key} ({details})")
        self.reason = reason
        self.details = details

    @property
    def needs_login(self) -> bool:
        return self.reason in NEEDS_LOGIN


class SeatMoResponseError(SeatMoError):
    def __init__(
        self, reason: Reason, details: str, status: int, code: str | None
    ) -> None:
        super().__init__(reason, details)
        self.status = status
        self.code = code
