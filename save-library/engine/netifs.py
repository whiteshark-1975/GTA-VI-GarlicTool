# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""This device's network interfaces and their addresses, from the C library's getifaddrs() through ctypes: no psutil,
no ifconfig, no /proc. Written for Save Garage for Android and for iPhone, where psutil isn't available,
gethostbyname_ex(hostname) only knows 127.0.0.1 and /proc/net is closed to apps, but it works on any Linux, macOS or BSD.
The engine uses it only when asked (app.NETIFS: SAVEGARAGE_NETIFS=1, or Python on Android or iOS).

addresses() -> {interface name: [Address(family, address, netmask, broadcast), ...]}, IPv4 and IPv6 only. An IPv6
link-local address carries its zone ('fe80::1%wlan0') as psutil gives it. Raises OSError when getifaddrs() can't be
reached or fails."""
import ctypes
import ctypes.util
import ipaddress
import socket
import sys
from collections import namedtuple

Address = namedtuple('Address', 'family address netmask broadcast')


class _ifaddrs(ctypes.Structure):
    pass


_ifaddrs._fields_ = [('ifa_next', ctypes.POINTER(_ifaddrs)), ('ifa_name', ctypes.c_char_p), ('ifa_flags', ctypes.c_uint),
                     ('ifa_addr', ctypes.c_void_p), ('ifa_netmask', ctypes.c_void_p), ('ifa_broadaddr', ctypes.c_void_p),
                     ('ifa_data', ctypes.c_void_p)]

IFF_BROADCAST = 0x2
BSD = sys.platform in ('darwin', 'ios') or 'bsd' in sys.platform     # sockaddr starts with a length byte there
_LIBC = []


def _libc():
    if not _LIBC:
        names = [None, 'libc.so', ctypes.util.find_library('c'), 'libc.so.6']
        for name in names:
            try:
                lib = ctypes.CDLL(name, use_errno=True)
                lib.getifaddrs, lib.freeifaddrs     # both there
            except (OSError, AttributeError, TypeError):
                continue
            lib.getifaddrs.argtypes = [ctypes.POINTER(ctypes.POINTER(_ifaddrs))]
            lib.getifaddrs.restype = ctypes.c_int
            lib.freeifaddrs.argtypes = [ctypes.POINTER(_ifaddrs)]
            lib.freeifaddrs.restype = None
            _LIBC.append(lib)
            break
        else:
            raise OSError('getifaddrs() is not available')
    return _LIBC[0]


def _family(ptr):
    if not ptr:
        return None
    raw = ctypes.string_at(ptr, 2)
    return raw[1] if BSD else int.from_bytes(raw, sys.byteorder)


def _sockaddr(ptr, family, name):
    """(text) of a sockaddr_in / sockaddr_in6 at ptr, or None."""
    if not ptr:
        return None
    if family == socket.AF_INET:
        return socket.inet_ntop(socket.AF_INET, ctypes.string_at(ptr + 4, 4))
    if family == socket.AF_INET6:
        raw = ctypes.string_at(ptr + 8, 16)
        text = socket.inet_ntop(socket.AF_INET6, raw)
        if raw[:2] == b'\xfe\x80' and name:
            text += '%' + name
        return text
    return None


def addresses():
    lib = _libc()
    head = ctypes.POINTER(_ifaddrs)()
    if lib.getifaddrs(ctypes.byref(head)) != 0:
        err = ctypes.get_errno()
        raise OSError(err, 'getifaddrs() failed')
    out = {}
    try:
        node = head
        while node:
            item = node.contents
            name = (item.ifa_name or b'').decode('utf-8', 'replace')
            fam = _family(item.ifa_addr)
            if fam in (socket.AF_INET, socket.AF_INET6):
                addr = _sockaddr(item.ifa_addr, fam, name)
                mask = _sockaddr(item.ifa_netmask, fam, None)      # its own family field isn't always set
                bcast = (_sockaddr(item.ifa_broadaddr, fam, None)
                         if fam == socket.AF_INET and item.ifa_flags & IFF_BROADCAST and item.ifa_broadaddr else None)
                out.setdefault(name, []).append(Address(fam, addr, mask, bcast))
            node = item.ifa_next
    finally:
        lib.freeifaddrs(head)
    return out


def ipv4_with_broadcast():
    """[(IPv4, its broadcast address)] for each interface that has one, loopback left out; the broadcast is worked out
    from the netmask when the interface doesn't give it."""
    found = []
    for rows in addresses().values():
        for a in rows:
            if a.family != socket.AF_INET or a.address.startswith('127.'):
                continue
            bcast = a.broadcast
            if not bcast and a.netmask:
                try:
                    bcast = str(ipaddress.ip_network('%s/%s' % (a.address, a.netmask), strict=False).broadcast_address)
                except ValueError:
                    bcast = None
            found.append((a.address, bcast or a.address.rsplit('.', 1)[0] + '.255'))
    return found


if __name__ == '__main__':
    for nic, rows in addresses().items():
        for row in rows:
            print(nic, row)
