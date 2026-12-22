"""Stage decrypted saves and their menu subtitles in a fresh session copy."""

import re
import shutil
import struct
from pathlib import Path
from uuid import uuid4


_HEADER = struct.Struct("<4sIIII")
_ENTRY = struct.Struct("<HHIII")
_SLOT = re.compile(r"SARC[0-9]{4}")
_SESSION_DIRS = ("dec", "lib", "orig")
_DOWNLOAD_ENTRY = "download-entry.txt"


def _subtitle_span(data: bytes) -> tuple[int, int, int, int]:
    """Return the length field offset, value offset, used size and capacity."""
    if len(data) < _HEADER.size:
        raise ValueError("Invalid param.sfo header")
    magic, _, keys, values, count = _HEADER.unpack_from(data)
    if magic != b"\x00PSF" or not _HEADER.size + count * _ENTRY.size <= keys <= values <= len(data):
        raise ValueError("Invalid param.sfo index")

    matches = []
    spans = []
    for offset in range(_HEADER.size, _HEADER.size + count * _ENTRY.size, _ENTRY.size):
        key, kind, length, capacity, relative_value = _ENTRY.unpack_from(data, offset)
        end = data.find(b"\x00", keys + key, values)
        pos = values + relative_value
        if end == -1 or length > capacity or pos + capacity > len(data):
            raise ValueError("Invalid param.sfo entry")
        if capacity:
            spans.append((pos, pos + capacity))
        if data[keys + key:end] == b"SUBTITLE":
            if kind != 0x0204 or not length or data[pos + length - 1] != 0:
                raise ValueError("Invalid param.sfo SUBTITLE entry")
            matches.append((offset + 4, pos, length, capacity))

    spans.sort()
    if any(left[1] > right[0] for left, right in zip(spans, spans[1:])):
        raise ValueError("Overlapping param.sfo values")
    if len(matches) != 1:
        raise ValueError("Expected one param.sfo SUBTITLE entry")
    return matches[0]


def read_subtitle(path: Path) -> str:
    """Read only the SUBTITLE value from a param.sfo file."""
    data = path.read_bytes()
    _, pos, length, _ = _subtitle_span(data)
    return data[pos:pos + length - 1].decode("utf-8")


def _with_subtitle(data: bytes, subtitle: str) -> bytes:
    if not isinstance(subtitle, str) or "\x00" in subtitle:
        raise ValueError("SUBTITLE must be text without embedded NULs")
    length_at, pos, length, capacity = _subtitle_span(data)
    encoded = subtitle.encode("utf-8") + b"\x00"
    if len(encoded) > capacity:
        raise ValueError(f"SUBTITLE exceeds its {capacity - 1}-byte UTF-8 limit")
    end = pos + max(length, len(encoded))
    return (data[:length_at] + struct.pack("<I", len(encoded)) + data[length_at + 4:pos]
            + encoded.ljust(end - pos, b"\x00") + data[end:])


def _reject_links(directory: str, names: list[str]) -> list[str]:
    for name in names:
        path = Path(directory) / name
        if path.is_symlink() or path.is_junction():
            raise ValueError("Session source contains a link or junction")
    return []


def stage(session: Path, destination: Path, assignments: dict[str, tuple[Path, str]]) -> Path:
    """Copy dec, lib, orig and download metadata, then stage assigned inner slots.

    Use uppercase SARC filenames such as SARC0000 as keys. The destination
    must be fresh and outside the source session. A failed stage is discarded.
    """
    session = session.resolve(strict=True)
    destination = destination.parent.resolve() / destination.name
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    if destination.is_relative_to(session):
        raise ValueError("Stage the session outside the source directory")
    if not assignments:
        raise ValueError("No slot assignments")

    _reject_links(str(session), [*_SESSION_DIRS, _DOWNLOAD_ENTRY])
    plans = []
    for slot, (replacement, subtitle) in sorted(assignments.items()):
        if not _SLOT.fullmatch(slot):
            raise ValueError("Expected an uppercase SARC slot with four digits")
        rel = Path("dec") / ("sdimg_SAVEDATA" + slot)
        sarc, sfo = rel / slot, rel / "sce_sys/param.sfo"
        with (session / sarc).open("rb") as stream:
            if stream.read(4) != b"JSAV":
                raise ValueError(f"{slot} is missing a decrypted JSAV")
        payload = replacement.read_bytes()
        if not payload.startswith(b"JSAV"):
            raise ValueError(f"Replacement for {slot} must be a decrypted JSAV")
        original_sfo = (session / sfo).read_bytes()
        plans.append((sarc, payload, sfo, original_sfo, _with_subtitle(original_sfo, subtitle), subtitle))

    destination.parent.mkdir(parents=True, exist_ok=True)
    working = destination.parent / f".batch15-{uuid4().hex}"
    working.mkdir()
    try:
        for directory in _SESSION_DIRS:
            shutil.copytree(session / directory, working / directory, ignore=_reject_links, copy_function=shutil.copyfile)
        shutil.copyfile(session / _DOWNLOAD_ENTRY, working / _DOWNLOAD_ENTRY)
        for sarc, payload, sfo, original_sfo, patched_sfo, _ in plans:
            if (working / sfo).read_bytes() != original_sfo:
                raise ValueError(f"Source subtitle metadata changed during copy for {sarc.name}")
            (working / sarc).write_bytes(payload)
            (working / sfo).write_bytes(patched_sfo)
        for sarc, payload, sfo, _, patched_sfo, subtitle in plans:
            if ((working / sarc).read_bytes() != payload or (working / sfo).read_bytes() != patched_sfo
                    or read_subtitle(working / sfo) != subtitle):
                raise OSError(f"Staged data did not verify for {sarc.name}")
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(destination)
        working.rename(destination)
    finally:
        if working.exists():
            shutil.rmtree(working)
    return destination
