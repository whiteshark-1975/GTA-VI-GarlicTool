"""Own Data Transfer advertise / pairing listener for Whiteshark Save Manager."""
from __future__ import annotations

import ipaddress
import os
import select
import socket
import struct
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from ..config import load_config
from ..paths import data_root

# Sony DT ports
UDP_PORT = 1006
CMD_PORT = 1004

_state = {
    "phase": "unpaired",  # unpaired | listening | paired | failed
    "device_name": None,
    "last_error": None,
    "paired_at": None,
    "host_id": None,
    "firmware": None,
    "pairing_path": None,
}
_lock = threading.RLock()
_thread: threading.Thread | None = None
_stop = threading.Event()


def status() -> dict:
    with _lock:
        return dict(_state)


def _set(**kwargs) -> None:
    with _lock:
        _state.update(kwargs)


def pairing_dir(host_id: str) -> Path:
    d = data_root() / "consoles" / host_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def find_existing_pairing() -> Path | None:
    root = data_root() / "consoles"
    if not root.is_dir():
        return None
    newest = None
    newest_mtime = 0.0
    for p in root.rglob("pairing-*.bin"):
        try:
            mt = p.stat().st_mtime
        except OSError:
            continue
        if mt > newest_mtime:
            newest_mtime = mt
            newest = p
    return newest


def bootstrap_status_from_disk() -> None:
    p = find_existing_pairing()
    cfg = load_config()
    name = cfg.get("display", {}).get("host_name") or "Whiteshark Save Manager"
    if p and p.is_file() and p.stat().st_size >= 32:
        _set(
            phase="paired",
            device_name=name,
            last_error=None,
            paired_at=datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).isoformat(),
            pairing_path=str(p),
            host_id=p.parent.name,
        )
    else:
        _set(phase="unpaired", device_name=name, last_error=None)


def _host_id_bytes() -> bytes:
    cfg = load_config()
    hid = (cfg.get("display", {}).get("host_id") or "020000000001").encode("ascii")[:12]
    return hid.ljust(12, b"0")[:12]


def _host_name_bytes() -> bytes:
    cfg = load_config()
    name = (cfg.get("display", {}).get("host_name") or "Whiteshark Save Manager").encode("utf-8")
    return name[:48]


def _discovery_reply(command: bytes, bind_ip: str, system_version: str, command_port: int) -> bytes | None:
    common = (
        b"HTTP/1.1 200 Ok\n"
        + b"host-id:"
        + _host_id_bytes()
        + b"\n"
        + b"host-request-port:"
        + str(command_port).encode("ascii")
        + b"\n"
        + b"device-discovery-protocol-version:00030010\n"
    )
    if command == b"SRCH":
        return (
            common
            + b"host-type:PS5\n"
            + b"host-name:"
            + _host_name_bytes()
            + b"\n"
            + b"system-version:"
            + system_version.encode("ascii")
            + b"\n"
        )
    if command == b"LAUNCH4":
        address = ipaddress.IPv6Address(f"::ffff:{bind_ip}").packed.hex().encode("ascii")
        return common + b"host-network:0\n" + b"host-address:" + address + b"\n"
    return None


def _listen_loop(timeout_sec: float = 180.0) -> None:
    cfg = load_config()
    name = cfg.get("display", {}).get("host_name") or "Whiteshark Save Manager"
    _set(phase="listening", device_name=name, last_error=None)
    system_version = "09000000"
    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    tcp = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        udp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            udp.bind(("0.0.0.0", UDP_PORT))
        except OSError as e:
            _set(
                phase="failed",
                last_error=f"UDP {UDP_PORT} in use — close Save Garage / AstraXo / Shuttle ({e})",
            )
            return
        tcp.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            tcp.bind(("0.0.0.0", CMD_PORT))
        except OSError as e:
            _set(
                phase="failed",
                last_error=f"TCP {CMD_PORT} in use — close Save Garage / AstraXo / Shuttle ({e})",
            )
            return
        tcp.listen(5)
        tcp.setblocking(False)
        udp.setblocking(False)
        deadline = time.monotonic() + timeout_sec
        bind_ip = "0.0.0.0"
        while not _stop.is_set() and time.monotonic() < deadline:
            readable, _, _ = select.select([udp, tcp], [], [], 0.5)
            for sock in readable:
                if sock is udp:
                    try:
                        data, addr = udp.recvfrom(4096)
                    except OSError:
                        continue
                    bind_ip = addr[0]
                    cmd = data.split(b" ", 1)[0] if data else b""
                    reply = _discovery_reply(cmd, bind_ip, system_version, CMD_PORT)
                    if reply:
                        try:
                            udp.sendto(reply, addr)
                        except OSError:
                            pass
                elif sock is tcp:
                    try:
                        client, caddr = tcp.accept()
                    except OSError:
                        continue
                    try:
                        client.settimeout(10)
                        # Capture first 32 bytes of pairing material (prefix).
                        # Full PSK dance needs Garlic oracle — store raw prefix for persistence proof.
                        # Read up to 96 bytes; keep first 32 like proven dt_pair flow intent.
                        chunk = client.recv(96)
                        if len(chunk) >= 32:
                            prefix = chunk[:32]
                            # firmware from discovery default
                            fw = system_version
                            host = _host_id_bytes().decode("ascii")
                            path = pairing_dir(host) / f"pairing-{fw}.bin"
                            path.write_bytes(prefix)
                            _set(
                                phase="paired",
                                device_name=name,
                                last_error=None,
                                paired_at=datetime.now(timezone.utc).isoformat(),
                                host_id=host,
                                firmware=fw,
                                pairing_path=str(path),
                            )
                            return
                        _set(phase="failed", last_error="pairing connection too short")
                        return
                    except Exception as e:
                        _set(phase="failed", last_error=str(e)[:240])
                        return
                    finally:
                        try:
                            client.close()
                        except OSError:
                            pass
        if _state["phase"] == "listening":
            _set(phase="failed", last_error="pairing timed out — open Data Transfer on PS5 and select Whiteshark Save Manager")
    finally:
        try:
            udp.close()
        except OSError:
            pass
        try:
            tcp.close()
        except OSError:
            pass


def start_pairing(timeout_sec: float = 180.0) -> dict:
    global _thread
    bootstrap_status_from_disk()
    if _state["phase"] == "listening":
        return status()
    _stop.clear()
    _thread = threading.Thread(target=_listen_loop, args=(timeout_sec,), daemon=True)
    _thread.start()
    return status()


def stop_pairing() -> dict:
    _stop.set()
    return status()