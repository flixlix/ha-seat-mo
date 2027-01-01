from collections.abc import Iterator
from pathlib import Path
from struct import Struct
from struct import error as StructError
from typing import IO
import zipfile
import zlib

from .errors import Reason, SeatMoError

TOKEN_NAMES = ("public_token_release", "anonymous_access_token_release")
RESOURCES = "resources.arsc"
MAX_RESOURCES_SIZE = 32 * 1024 * 1024

STRING_POOL = 0x0001
PACKAGE = 0x0200
TYPE = 0x0201
UTF8_POOL = 0x100
SPARSE = 0x01
OFFSET16 = 0x02
COMPLEX = 0x0001
COMPACT = 0x0008
STRING_VALUE = 0x03
NO_ENTRY = 0xFFFFFFFF
NO_ENTRY16 = 0xFFFF

U8 = Struct("<B")
U16 = Struct("<H")
U32 = Struct("<I")
CHUNK = Struct("<HHI")


def read_app_token(path: Path) -> str:
    try:
        token = _token_from_archive(path)
    except (
        OSError,
        EOFError,
        IndexError,
        RuntimeError,
        StructError,
        ValueError,
        zipfile.BadZipFile,
        zlib.error,
    ) as err:
        raise SeatMoError(Reason.APP_FILE_UNREADABLE, str(err)) from err
    if not token:
        raise SeatMoError(Reason.APP_FILE_WITHOUT_TOKEN, "no known token name")
    return token


def _token_from_archive(file: Path | IO[bytes], nested: bool = False) -> str | None:
    with zipfile.ZipFile(file) as archive:
        names = archive.namelist()
        if RESOURCES in names:
            with archive.open(RESOURCES) as resources:
                data = resources.read(MAX_RESOURCES_SIZE + 1)
            if len(data) > MAX_RESOURCES_SIZE:
                raise ValueError("resource table is too large")
            return next(
                (token for name in TOKEN_NAMES if (token := _find_string(data, name))),
                None,
            )
        if nested:
            return None
        for name in names:
            if name.endswith(".apk"):
                with archive.open(name) as apk:
                    if token := _token_from_archive(apk, nested=True):
                        return token
    return None


def _find_string(data: bytes, name: str) -> str | None:
    values: int | None = None
    for kind, start, end in _chunks(data, U16.unpack_from(data, 2)[0], len(data)):
        if kind == STRING_POOL:
            values = start
        elif kind == PACKAGE and values is not None:
            index = _find_in_package(data, start, end, name)
            if index is not None:
                return _pool_string(data, values, index)
    return None


def _find_in_package(data: bytes, start: int, end: int, name: str) -> int | None:
    keys = start + U32.unpack_from(data, start + 276)[0]
    key = next(
        (
            index
            for index in range(U32.unpack_from(data, keys + 8)[0])
            if _pool_string(data, keys, index) == name
        ),
        None,
    )
    if key is None:
        return None
    header = U16.unpack_from(data, start + 2)[0]
    for kind, type_start, _ in _chunks(data, start + header, end):
        if kind != TYPE:
            continue
        for entry in _entries(data, type_start):
            if (value := _entry_string(data, entry, key)) is not None:
                return value
    return None


def _chunks(data: bytes, position: int, end: int) -> Iterator[tuple[int, int, int]]:
    while position + CHUNK.size <= end:
        kind, header, size = CHUNK.unpack_from(data, position)
        if size < max(header, CHUNK.size) or position + size > end:
            raise ValueError("resource table is damaged")
        yield kind, position, position + size
        position += size


def _entries(data: bytes, start: int) -> Iterator[int]:
    header = U16.unpack_from(data, start + 2)[0]
    flags = U8.unpack_from(data, start + 9)[0]
    count = U32.unpack_from(data, start + 12)[0]
    first = start + U32.unpack_from(data, start + 16)[0]
    for index in range(count):
        if flags & SPARSE:
            yield first + U16.unpack_from(data, start + header + index * 4 + 2)[0] * 4
        elif flags & OFFSET16:
            offset = U16.unpack_from(data, start + header + index * 2)[0]
            if offset != NO_ENTRY16:
                yield first + offset * 4
        else:
            offset = U32.unpack_from(data, start + header + index * 4)[0]
            if offset != NO_ENTRY:
                yield first + offset


def _entry_string(data: bytes, entry: int, key: int) -> int | None:
    size, flags, entry_key = CHUNK.unpack_from(data, entry)
    if flags & COMPACT:
        if size == key and flags >> 8 == STRING_VALUE:
            return entry_key
        return None
    if entry_key != key or flags & COMPLEX:
        return None
    if U8.unpack_from(data, entry + size + 3)[0] != STRING_VALUE:
        return None
    return U32.unpack_from(data, entry + size + 4)[0]


def _pool_string(data: bytes, pool: int, index: int) -> str:
    header = U16.unpack_from(data, pool + 2)[0]
    flags = U32.unpack_from(data, pool + 16)[0]
    strings = U32.unpack_from(data, pool + 20)[0]
    position = pool + strings + U32.unpack_from(data, pool + header + index * 4)[0]
    if flags & UTF8_POOL:
        position += 2 if data[position] & 0x80 else 1
        length = data[position]
        position += 1
        if length & 0x80:
            length = (length & 0x7F) << 8 | data[position]
            position += 1
        return data[position : position + length].decode()
    length = U16.unpack_from(data, position)[0]
    position += 2
    if length & 0x8000:
        length = (length & 0x7FFF) << 16 | U16.unpack_from(data, position)[0]
        position += 2
    return data[position : position + length * 2].decode("utf-16-le")
