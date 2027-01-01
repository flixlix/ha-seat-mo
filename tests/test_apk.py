import pytest

from custom_components.seat_mo.apk import read_app_token
from custom_components.seat_mo.errors import Reason, SeatMoError

from .app_file import apk, archive, resources

TOKEN = "release." + "x" * 300
STRINGS = {
    "app_name": "My SEAT MÓ",
    "public_token_debug": "debug",
    "public_token_release": TOKEN,
}


def read(tmp_path, data):
    path = tmp_path / "app.apk"
    path.write_bytes(data)
    return read_app_token(path)


@pytest.mark.parametrize("utf8", [True, False])
@pytest.mark.parametrize("layout", ["plain", "sparse", "offset16", "compact"])
def test_reads_release_token(tmp_path, utf8, layout):
    assert read(tmp_path, apk(STRINGS, utf8=utf8, layout=layout)) == TOKEN


def test_reads_older_app(tmp_path):
    strings = {
        "anonymous_access_token_debug": "debug",
        "anonymous_access_token_release": TOKEN,
    }
    assert read(tmp_path, apk(strings)) == TOKEN


def test_reads_split_app(tmp_path):
    bundle = archive(
        {
            "manifest.json": b"{}",
            "app/config.apk": apk({"a": "b"}),
            "app/base.apk": apk(STRINGS),
        }
    )
    assert read(tmp_path, bundle) == TOKEN


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        (b"", Reason.APP_FILE_UNREADABLE),
        (b"not a zip", Reason.APP_FILE_UNREADABLE),
        (archive({"readme.txt": b"hi"}), Reason.APP_FILE_WITHOUT_TOKEN),
        (archive({"base.apk": b"not a zip"}), Reason.APP_FILE_UNREADABLE),
        (archive({"resources.arsc": b""}), Reason.APP_FILE_UNREADABLE),
        (
            archive({"resources.arsc": resources(STRINGS)[:-40]}),
            Reason.APP_FILE_UNREADABLE,
        ),
        (
            archive({"resources.arsc": b"\2\0\x0c\0" + b"\0" * 40}),
            Reason.APP_FILE_UNREADABLE,
        ),
        (
            apk({"app_name": "Other app", "public_token_debug": "debug"}),
            Reason.APP_FILE_WITHOUT_TOKEN,
        ),
    ],
)
def test_rejects_other_files(tmp_path, data, reason):
    with pytest.raises(SeatMoError) as err:
        read(tmp_path, data)
    assert err.value.reason is reason


def test_rejects_huge_resources(tmp_path, monkeypatch):
    monkeypatch.setattr("custom_components.seat_mo.apk.MAX_RESOURCES_SIZE", 10)
    with pytest.raises(SeatMoError):
        read(tmp_path, apk(STRINGS))
