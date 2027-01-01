import io
from struct import pack
import zipfile


def _pool(strings, utf8):
    offsets, body = b"", b""
    for string in strings:
        offsets += pack("<I", len(body))
        if utf8:
            raw = string.encode()
            size = (
                bytes([len(raw)])
                if len(raw) < 0x80
                else bytes([0x80 | len(raw) >> 8, len(raw) & 0xFF])
            )
            body += size + size + raw + b"\0"
        else:
            body += pack("<H", len(string)) + string.encode("utf-16-le") + b"\0\0"
    body += b"\0" * (-len(body) % 4)
    start = 28 + len(offsets)
    return (
        pack("<HHI", 0x0001, 28, start + len(body))
        + pack("<5I", len(strings), 0, 0x100 if utf8 else 0, start, 0)
        + offsets
        + body
    )


def _type(count, layout):
    if layout == "compact":
        entries = [pack("<HHI", i, 0x0308, i) for i in range(count)]
    else:
        entries = [pack("<HHIHBBI", 8, 0, i, 8, 0, 3, i) for i in range(count)]
    starts = [sum(map(len, entries[:i])) for i in range(count)]
    flags = {"sparse": 1, "offset16": 2}.get(layout, 0)
    if layout == "sparse":
        offsets = b"".join(pack("<HH", i, s // 4) for i, s in enumerate(starts))
    elif layout == "offset16":
        starts = [s // 4 for s in starts] + [0xFFFF] * (1 + count % 2)
        count = len(starts)
        offsets = pack(f"<{count}H", *starts)
    else:
        offsets = pack(f"<{count + 1}I", 0xFFFFFFFF, *starts)
        count += 1
    offsets += b"\0" * (-len(offsets) % 4)
    body = offsets + b"".join(entries)
    header = pack("<BBHII", 1, flags, 0, count, 84 + len(offsets)) + pack("<I60x", 64)
    return pack("<HHI", 0x0201, 84, 84 + len(body)) + header + body


def resources(strings, utf8=True, layout="plain"):
    keys = _pool(list(strings), utf8)
    types = _pool(["string"], utf8)
    body = types + keys + _type(len(strings), layout)
    package = (
        pack("<HHI", 0x0200, 288, 288 + len(body))
        + pack("<I256x", 0x7F)
        + pack("<5I", 288, 0, 288 + len(types), 0, 0)
        + body
    )
    values = _pool(list(strings.values()), utf8)
    return (
        pack("<HHII", 0x0002, 12, 12 + len(values) + len(package), 1) + values + package
    )


def archive(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as file:
        for name, data in files.items():
            file.writestr(name, data)
    return buffer.getvalue()


def apk(strings, **kwargs):
    return archive({"resources.arsc": resources(strings, **kwargs)})
