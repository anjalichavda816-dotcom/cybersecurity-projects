"""
local_test_proxy.py
---------------------
A tiny, self-contained SOCKS5 server (RFC 1928, CONNECT command only,
no authentication) meant PURELY for locally testing the Proxy Chain
Visualizer against a real, working proxy that you run yourself.

Why this exists:
Public "free proxy" lists are unreliable and often already dead, which
makes it hard to demo real connectivity for an exam/viva. Instead, run
this script 2-3 times on different ports on your OWN machine -- each
instance is a genuine, protocol-correct SOCKS5 proxy you fully control
-- then add 127.0.0.1:<port> entries to the GUI's Proxy Manager and
chain them together. This gives you a real, working multi-hop chain to
demonstrate, with zero reliance on external/third-party infrastructure.

Usage:
    python local_test_proxy.py 1080
    python local_test_proxy.py 1081      # in a second terminal
    python local_test_proxy.py 1082      # in a third terminal

Then in the GUI, add three proxies:
    SOCKS5  127.0.0.1  1080
    SOCKS5  127.0.0.1  1081
    SOCKS5  127.0.0.1  1082
Put them in the chain, in order, and run "Test Chain Connectivity" /
"Send Request Through Chain".

This script only relays plain TCP CONNECT requests -- it does not log,
inspect or modify traffic, and does not implement any
anonymity-enhancing or detection-evading behaviour. It is a bare
teaching reference for how a SOCKS5 server accepts a handshake and
forwards bytes.
"""

import socket
import struct
import sys
import threading

SOCKS5_VERSION = 0x05
BUFFER_SIZE = 4096


def relay(src: socket.socket, dst: socket.socket):
    """Forward bytes from src to dst until one side closes."""
    try:
        while True:
            data = src.recv(BUFFER_SIZE)
            if not data:
                break
            dst.sendall(data)
    except OSError:
        pass
    finally:
        try:
            dst.shutdown(socket.SHUT_WR)
        except OSError:
            pass


def handle_client(client_sock: socket.socket, port: int):
    try:
        # --- Greeting / method negotiation ---
        header = client_sock.recv(2)
        if len(header) < 2 or header[0] != SOCKS5_VERSION:
            client_sock.close()
            return
        nmethods = header[1]
        client_sock.recv(nmethods)  # we don't care which methods are offered
        client_sock.sendall(bytes([SOCKS5_VERSION, 0x00]))  # choose "no auth"

        # --- CONNECT request ---
        req = client_sock.recv(4)
        if len(req) < 4:
            client_sock.close()
            return
        _, cmd, _, atyp = req
        if cmd != 0x01:  # only CONNECT is supported
            client_sock.sendall(bytes([SOCKS5_VERSION, 0x07, 0x00, 0x01]) + b"\x00" * 6)
            client_sock.close()
            return

        if atyp == 0x01:  # IPv4
            dest_addr = socket.inet_ntoa(client_sock.recv(4))
        elif atyp == 0x03:  # domain name
            length = client_sock.recv(1)[0]
            dest_addr = client_sock.recv(length).decode()
        else:
            client_sock.sendall(bytes([SOCKS5_VERSION, 0x08, 0x00, 0x01]) + b"\x00" * 6)
            client_sock.close()
            return

        dest_port = struct.unpack(">H", client_sock.recv(2))[0]

        print(f"[proxy:{port}] CONNECT -> {dest_addr}:{dest_port}")

        try:
            remote_sock = socket.create_connection((dest_addr, dest_port), timeout=8)
            bind_ip, bind_port = remote_sock.getsockname()[:2]
            reply = bytes([SOCKS5_VERSION, 0x00, 0x00, 0x01]) + socket.inet_aton(bind_ip) + \
                struct.pack(">H", bind_port)
            client_sock.sendall(reply)
        except Exception as e:
            print(f"[proxy:{port}] connect failed: {e}")
            client_sock.sendall(bytes([SOCKS5_VERSION, 0x05, 0x00, 0x01]) + b"\x00" * 6)
            client_sock.close()
            return

        # Relay both directions until one side closes.
        t1 = threading.Thread(target=relay, args=(client_sock, remote_sock), daemon=True)
        t2 = threading.Thread(target=relay, args=(remote_sock, client_sock), daemon=True)
        t1.start()
        t2.start()
        t1.join()
        t2.join()

    except Exception as e:
        print(f"[proxy:{port}] error handling client: {e}")
    finally:
        client_sock.close()


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 1080
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("127.0.0.1", port))
    server.listen(20)
    print(f"Local SOCKS5 test proxy listening on 127.0.0.1:{port}  (Ctrl+C to stop)")

    try:
        while True:
            client_sock, addr = server.accept()
            threading.Thread(target=handle_client, args=(client_sock, port), daemon=True).start()
    except KeyboardInterrupt:
        print("\nShutting down.")
    finally:
        server.close()


if __name__ == "__main__":
    main()
