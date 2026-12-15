# Proxy Chain Visualizer — Educational CS Project

A desktop GUI (Python + Tkinter) that demonstrates how **proxy chaining**
works: routing a network request through a sequence of proxy servers
instead of directly to the target, and visualizing each hop live.

## How to run

No external packages needed — only the Python standard library.

```bash
cd proxy_chain_tool
python main.py
```

Tested on Python 3.9+. Tkinter ships with the standard CPython
installer on Windows/macOS; on Linux install it with
`sudo apt install python3-tk` if it's missing.

## Project structure

```
proxy_chain_tool/
├── main.py          # entry point, launches the Tkinter app
├── gui.py           # all UI code (Tkinter widgets, canvas, event handlers)
├── chain_engine.py  # core networking logic (connectivity tests, SOCKS5 chaining)
├── demo_data.py     # sample proxy entries for demoing the UI
└── README.md
```

## Concepts this project demonstrates

1. **What a proxy is.** A proxy server forwards your request to a
   destination on your behalf, so the destination sees the proxy's IP
   instead of yours.

2. **HTTP vs SOCKS5 proxies.** HTTP proxies understand and can
   manipulate HTTP traffic; SOCKS5 proxies work at a lower level and
   simply forward raw TCP connections, which is what makes them
   chainable (see below).

3. **Proxy chaining.** Instead of one hop (you → proxy → target), you
   route through several proxies in sequence:
   `you → proxy1 → proxy2 → proxy3 → target`.
   Each proxy only ever learns about its immediate neighbour, not the
   full path — this is the core idea behind anonymizing tools, and the
   same principle (in encrypted form) behind Tor.

4. **Protocol-level implementation.** `chain_engine.py` implements the
   **SOCKS5 handshake and CONNECT command directly over raw sockets**
   (see RFC 1928). To add a hop, we ask the current tunnel endpoint to
   `CONNECT` to the next proxy's address, then redo the handshake
   through that tunnel — repeating until the final `CONNECT` reaches
   the real target. This is conceptually the same technique tools like
   `proxychains` use.

5. **Trade-offs.** More hops = more latency (each hop adds a
   round-trip) but less information any single proxy has about the
   full path. The "Test Chain Connectivity" button measures and shows
   this latency per hop.

## Features in the GUI

- **Proxy Manager** — add proxies manually (label, type, host, port),
  or load a bundled demo list.
- **Chain Builder** — pick which proxies participate and in what
  order; reorder with ↑/↓.
- **Live visualization** — a canvas diagram animates a request hopping
  from "You" through each proxy to "Target", color-coded green/red
  based on live test results.
- **Test Chain Connectivity** — opens a real TCP connection to each
  hop and measures latency.
- **Send Request Through Chain** — if every hop is SOCKS5, builds the
  real multi-hop tunnel described above and fetches
  `api.ipify.org` through it, showing the exit IP the target actually
  sees. If the chain includes an HTTP proxy, it demonstrates
  single-hop HTTP proxying via the final hop instead (true multi-hop
  HTTP chaining isn't supported by the standard library without extra
  tooling).

## About the bundled demo proxies

`demo_data.py` uses IP ranges reserved by **RFC 5737** for
documentation/example purposes (`192.0.2.0/24`, `198.51.100.0/24`,
`203.0.113.0/24`). These addresses are guaranteed to never be routed on
the real internet, so the demo list will always show "unreachable" in
a live test — it exists only so you can show off the UI, the chain
builder, and the animation without needing a real proxy on hand. For a
genuine working demo, add your own proxy server(s) (e.g. one you run
yourself, such as `ssh -D` or a local SOCKS5 server for testing) via
the "Add Proxy" form.

## Possible extensions (for bonus marks)

- Save/load proxy lists to a JSON file.
- Add a packet-sniffing style log showing the raw SOCKS5 bytes
  exchanged at each hop.
- Add latency graphing (matplotlib) across multiple test runs.
- Support authenticated SOCKS5 (username/password handshake).
