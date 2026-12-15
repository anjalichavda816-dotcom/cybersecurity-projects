"""
demo_data.py
-------------
Sample proxy entries used ONLY for demonstrating the GUI, the chain
builder, and the visualization when the user does not want to type in
real proxies by hand.

IMPORTANT (explain this in your viva/exam if asked):
The IP ranges used here (192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24)
are reserved by RFC 5737 specifically "for use in documentation and
example code". They are guaranteed to never be routed on the real
internet, so these demo proxies will always show as UNREACHABLE in a
live connectivity test -- which is expected. They exist purely so the
GUI, chain builder and animation can be demoed without needing a real,
working proxy on hand. For a REAL connectivity/routing demo, add your
own proxy server(s) using the "Add Proxy" form.
"""

DEMO_PROXIES = [
    {"label": "Demo-SOCKS5-1", "type": "SOCKS5", "host": "198.51.100.10", "port": 1080},
    {"label": "Demo-SOCKS5-2", "type": "SOCKS5", "host": "198.51.100.20", "port": 1080},
    {"label": "Demo-HTTP-1",   "type": "HTTP",   "host": "203.0.113.10",  "port": 8080},
    {"label": "Demo-HTTP-2",   "type": "HTTP",   "host": "203.0.113.20",  "port": 3128},
    {"label": "Demo-SOCKS5-3", "type": "SOCKS5", "host": "192.0.2.30",    "port": 1080},
]
