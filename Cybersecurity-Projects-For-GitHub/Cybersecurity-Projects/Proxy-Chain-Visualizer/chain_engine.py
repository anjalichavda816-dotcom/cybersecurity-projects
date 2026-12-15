"""
chain_engine.py
----------------
Core networking logic for the Proxy Chain Visualizer.

Concepts demonstrated (good talking points for an exam/viva):
1. What a proxy is, and the difference between HTTP and SOCKS5 proxies.
2. Connectivity / latency testing of a single hop (plain TCP connect timing).
3. True multi-hop SOCKS5 chaining implemented at the protocol level:
   we open a TCP socket to hop 1, perform the SOCKS5 handshake and ask
   it to CONNECT to hop 2's address, then -- reusing that same tunnel --
   perform another SOCKS5 handshake asking hop 2 to CONNECT to hop 3,
   and so on, until the final hop is asked to CONNECT to the real
   target server. This is conceptually identical to what tools like
   "proxychains" do, just implemented directly in Python sockets
   instead of intercepting syscalls.
4. Why each extra hop increases latency and increases anonymity
   (each proxy only ever sees its immediate neighbour, never the full
   path) -- this is the "onion-like" idea behind chaining, though a
   SOCKS5 chain is not encrypted hop-to-hop the way Tor is.

No illegitimate functionality (no traffic obfuscation, no fingerprint
spoofing, no bypassing of access controls) is implemented -- this is a
plain educational demonstration of chained TCP forwarding.
"""

import socket
import struct
import time


class Proxy:
    def __init__(self, label, ptype, host, port):
        self.label = label
        self.ptype = ptype.upper()  # "HTTP" or "SOCKS5"
        self.host = host
        self.port = int(port)

    def __repr__(self):
        return f"{self.label} [{self.ptype}] {self.host}:{self.port}"

    def as_dict(self):
        return {"label": self.label, "type": self.ptype, "host": self.host, "port": self.port}


class HopResult:
    """Result of testing a single proxy hop."""
    def __init__(self, proxy, reachable, latency_ms, error=None):
        self.proxy = proxy
        self.reachable = reachable
        self.latency_ms = latency_ms
        self.error = error


def test_proxy_connectivity(proxy: Proxy, timeout=3.0) -> HopResult:
    """
    Plain TCP-level reachability test: can we open a socket to this
    proxy's host:port within `timeout` seconds? This does not yet
    speak the proxy protocol, it just measures basic reachability and
    round-trip latency for the connection handshake.
    """
    start = time.perf_counter()
    try:
        with socket.create_connection((proxy.host, proxy.port), timeout=timeout):
            elapsed_ms = (time.perf_counter() - start) * 1000
            return HopResult(proxy, True, round(elapsed_ms, 1))
    except Exception as e:
        elapsed_ms = (time.perf_counter() - start) * 1000
        return HopResult(proxy, False, round(elapsed_ms, 1), error=str(e))


def test_chain_connectivity(proxies, timeout=3.0):
    """Test every hop in the chain independently. Returns list[HopResult]."""
    return [test_proxy_connectivity(p, timeout=timeout) for p in proxies]


# ---------------------------------------------------------------------
# SOCKS5 protocol helpers (RFC 1928) -- minimal client implementation
# ---------------------------------------------------------------------

SOCKS5_VERSION = 0x05


def _socks5_handshake_no_auth(sock):
    """Send the SOCKS5 greeting requesting 'no authentication'."""
    sock.sendall(bytes([SOCKS5_VERSION, 1, 0x00]))  # ver, nmethods, no-auth
    resp = sock.recv(2)
    if len(resp) != 2 or resp[0] != SOCKS5_VERSION:
        raise ConnectionError("Invalid SOCKS5 handshake response")
    if resp[1] != 0x00:
        raise ConnectionError("SOCKS5 proxy requires authentication we don't support")


def _socks5_connect(sock, dest_host, dest_port):
    """
    Ask the proxy at the other end of `sock` to CONNECT to
    (dest_host, dest_port). After this returns, `sock` behaves like a
    direct connection to dest_host:dest_port, forwarded through the
    proxy.
    """
    try:
        dest_addr = socket.inet_aton(dest_host)
        atyp = 0x01  # IPv4
    except OSError:
        dest_addr = bytes([len(dest_host)]) + dest_host.encode()
        atyp = 0x03  # domain name

    req = bytes([SOCKS5_VERSION, 0x01, 0x00, atyp]) + dest_addr + struct.pack(">H", dest_port)
    sock.sendall(req)
    resp = sock.recv(10)
    if len(resp) < 2 or resp[0] != SOCKS5_VERSION:
        raise ConnectionError("Invalid SOCKS5 CONNECT response")
    if resp[1] != 0x00:
        raise ConnectionError(f"SOCKS5 CONNECT failed, status code {resp[1]}")


def build_socks5_chain(proxies, target_host, target_port, timeout=5.0):
    """
    Build a real multi-hop tunnel through a list of SOCKS5 proxies and
    finally CONNECT to (target_host, target_port).

    proxies: list[Proxy], all must be type SOCKS5, in hop order
             (proxies[0] is the one we connect to directly).
    Returns an open, connected socket tunnelled through every hop, or
    raises an exception describing which hop failed.
    """
    if not proxies:
        raise ValueError("Proxy chain is empty")
    for p in proxies:
        if p.ptype != "SOCKS5":
            raise ValueError(f"{p.label} is not a SOCKS5 proxy; only SOCKS5 can be chained this way")

    sock = socket.create_connection((proxies[0].host, proxies[0].port), timeout=timeout)
    sock.settimeout(timeout)
    _socks5_handshake_no_auth(sock)

    # Chain through the remaining hops: ask current tunnel endpoint to
    # CONNECT to the next proxy, then re-handshake through that tunnel.
    for next_hop in proxies[1:]:
        _socks5_connect(sock, next_hop.host, next_hop.port)
        _socks5_handshake_no_auth(sock)

    # Finally, ask the last hop to connect to the real target.
    _socks5_connect(sock, target_host, target_port)
    return sock


def get_exit_ip_via_chain(proxies, timeout=6.0):
    """
    Routes a minimal HTTP GET request for api.ipify.org/?format=text
    through the full SOCKS5 chain, to show which IP the final target
    sees as the source -- i.e. the chain's effective "exit identity".
    Returns (ip_string, elapsed_ms) or raises on failure.
    """
    target_host = "api.ipify.org"
    target_port = 80
    start = time.perf_counter()
    sock = build_socks5_chain(proxies, target_host, target_port, timeout=timeout)
    try:
        request = (
            f"GET /?format=text HTTP/1.1\r\n"
            f"Host: {target_host}\r\n"
            f"Connection: close\r\n\r\n"
        ).encode()
        sock.sendall(request)
        response = b""
        while True:
            chunk = sock.recv(4096)
            if not chunk:
                break
            response += chunk
        elapsed_ms = (time.perf_counter() - start) * 1000
        body = response.split(b"\r\n\r\n", 1)[-1].decode(errors="replace").strip()
        return body, round(elapsed_ms, 1)
    finally:
        sock.close()


def get_exit_ip_via_single_http_proxy(proxy: Proxy, timeout=6.0):
    """
    Fallback path for when the chain contains (or ends in) an HTTP
    proxy rather than SOCKS5: HTTP proxies only forward a single hop
    cleanly with the standard library, so we demonstrate anonymized
    egress through just that one hop using urllib.
    """
    import urllib.request

    proxy_url = f"http://{proxy.host}:{proxy.port}"
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url})
    )
    start = time.perf_counter()
    with opener.open("http://api.ipify.org/?format=text", timeout=timeout) as resp:
        body = resp.read().decode(errors="replace").strip()
    elapsed_ms = (time.perf_counter() - start) * 1000
    return body, round(elapsed_ms, 1)
