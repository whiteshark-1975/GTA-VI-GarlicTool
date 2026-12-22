#!/usr/bin/env python3
import argparse
import os
import select
import socket
import struct
import time

from poc.dt_psk_client import command_header, recv_exact, recv_record, send_record


ORACLE_WAIT = 30          # seconds the oracle has for one set of keys, unless DT_ORACLE_WAIT says more


class KeysAbandoned(TimeoutError):
    """The PS5 closed its connection while its transfer keys were still being worked out (Save Garage, GitHub #253)."""


def oracle_wait():
    """Seconds to wait for the oracle's keys: DT_ORACLE_WAIT (Save Garage sets it while it waits in GarlicSaves'
    queue), at least ORACLE_WAIT, at most a day."""
    try:
        v = float(os.environ.get("DT_ORACLE_WAIT") or ORACLE_WAIT)
    except ValueError:
        v = ORACLE_WAIT
    return min(max(v if v == v else ORACLE_WAIT, ORACLE_WAIT), 86400)


def _peer_closed(peer):
    """Whether the PS5's connection, readable now, was closed (rather than sending something)."""
    try:
        return peer.recv(1, socket.MSG_PEEK) == b""
    except (BlockingIOError, InterruptedError):
        return False
    except (OSError, ValueError):
        return True


def recv_keys(sock, deadline, peer=None):
    """The oracle's 40 bytes by `deadline` (a time.monotonic() value). With `peer` (the PS5's connection), a PS5 that
    closes its connection meanwhile ends the wait at once (KeysAbandoned): its keys could no longer be used."""
    out = bytearray()
    watch = peer is not None
    while len(out) < 40:
        left = deadline - time.monotonic()
        if left <= 0:
            raise socket.timeout("timed out")
        ready, _, _ = select.select([sock, peer] if watch else [sock], [], [], min(1.0, left))
        if sock in ready:
            chunk = sock.recv(40 - len(out))
            if not chunk:
                raise EOFError(f"connection closed after {len(out)}/40 bytes")
            out.extend(chunk)
        elif watch and peer in ready:
            if _peer_closed(peer):
                raise KeysAbandoned("timed out: the PS5 closed the connection while waiting for its transfer keys")
            watch = False       # the PS5 sent something: it is left for the transfer to read
    return bytes(out)


def derive_with_oracle(host, port, client_value, server_value, peer=None):
    """The four session values for one handshake from the key oracle. Save Garage (GitHub #253): the oracle gets
    oracle_wait() seconds in all (30 unless DT_ORACLE_WAIT says more), and with `peer`, the wait ends as soon as the PS5
    closes that connection."""
    with socket.create_connection((host, port), timeout=5) as sock:
        # Volunteer workers can take longer than the TCP connect timeout.
        sock.settimeout(30)
        sock.sendall(client_value + server_value)
        response = recv_keys(sock, time.monotonic() + oracle_wait(), peer)
    return response[:16], response[16:32], response[32:36], response[36:40]


def main():
    parser = argparse.ArgumentParser(description="PS5 Data Transfer PPR/ncdt client")
    parser.add_argument("host", nargs="?", default="192.168.0.125")
    parser.add_argument("--port", type=int, default=1004)
    parser.add_argument("--oracle-host", default="192.168.0.125")
    parser.add_argument("--oracle-port", type=int, default=9022)
    parser.add_argument("--message", default="HELLO-DT-PPR")
    args = parser.parse_args()

    with socket.create_connection((args.host, args.port), timeout=10) as sock:
        print("[*] connected; performing 64-byte AE handshake")
        client_value = os.urandom(16)
        sock.sendall(client_value + bytes(48))
        server_value = recv_exact(sock, 64)[:16]
        send_key, recv_key, send_nonce, recv_nonce = derive_with_oracle(
            args.oracle_host, args.oracle_port, client_value, server_value
        )

        print("[*] sending encrypted completion record")
        send_record(sock, send_key, send_nonce, 0, b"")

        body = args.message.encode()
        print("[*] sending Echo header and body in separate records")
        send_record(sock, send_key, send_nonce, 1, command_header(0x92, len(body)))
        send_record(sock, send_key, send_nonce, 2, body)

        print("[*] waiting for Echo response")
        response = recv_record(sock, recv_key, recv_nonce, 0)
        print("[+] response header:", response.hex())
        if len(response) != 16:
            raise ValueError(f"unexpected response length: {len(response)}")
        cmd, sub, version, flags, size = struct.unpack("<BBHIQ", response)
        print(f"[+] cmd={cmd:#x} sub={sub:#x} version={version:#x} flags={flags:#x} size={size}")
        if size:
            response_body = recv_record(sock, recv_key, recv_nonce, 1)
            print("[+] response body:", response_body)


if __name__ == "__main__":
    main()
