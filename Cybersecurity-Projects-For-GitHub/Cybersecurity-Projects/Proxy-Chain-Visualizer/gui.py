"""
gui.py
-------
Tkinter front-end for the Proxy Chain Visualizer.

Layout:
  - Left column   : Proxy Manager (add / load demo / remove proxies)
  - Middle column : Chain Builder (choose hop order for the chain)
  - Right column  : Live visualization canvas (You -> hop1 -> hop2 -> Target)
  - Bottom        : Controls (Test Chain / Send Request) + scrolling log

All network calls run on background threads so the GUI never freezes,
and results are marshalled back onto the Tkinter main thread with
`root.after(...)`.
"""

import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox

from chain_engine import (
    Proxy,
    test_chain_connectivity,
    get_exit_ip_via_chain,
    get_exit_ip_via_single_http_proxy,
)
from demo_data import DEMO_PROXIES

BG = "#1e1f29"
PANEL_BG = "#262836"
FG = "#e6e6e6"
ACCENT = "#7aa2f7"
OK_COLOR = "#4caf50"
FAIL_COLOR = "#e5534b"
IDLE_COLOR = "#565869"


class ProxyChainApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Proxy Chain Visualizer — Educational Tool")
        self.root.geometry("1150x700")
        self.root.configure(bg=BG)

        self.available_proxies = []   # list[Proxy]
        self.chain = []               # list[Proxy], the active chain order

        self._build_layout()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------
    def _build_layout(self):
        title = tk.Label(
            self.root, text="🔗 Proxy Chain Visualizer",
            bg=BG, fg=ACCENT, font=("Segoe UI", 18, "bold")
        )
        title.pack(pady=(10, 0))

        subtitle = tk.Label(
            self.root,
            text="Educational demo of multi-hop proxy chaining & anonymized routing",
            bg=BG, fg="#9a9ca8", font=("Segoe UI", 10)
        )
        subtitle.pack(pady=(0, 10))

        main = tk.Frame(self.root, bg=BG)
        main.pack(fill="both", expand=True, padx=10, pady=5)

        self._build_proxy_manager(main)
        self._build_chain_builder(main)
        self._build_visualization(main)

        self._build_controls(self.root)
        self._build_log(self.root)

    def _build_proxy_manager(self, parent):
        frame = tk.LabelFrame(parent, text="1. Proxy Manager", bg=PANEL_BG, fg=FG,
                               font=("Segoe UI", 10, "bold"))
        frame.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        parent.grid_columnconfigure(0, weight=2)
        parent.grid_rowconfigure(0, weight=1)

        columns = ("type", "host", "port")
        self.proxy_tree = ttk.Treeview(frame, columns=columns, show="tree headings", height=10)
        self.proxy_tree.heading("#0", text="Label")
        self.proxy_tree.heading("type", text="Type")
        self.proxy_tree.heading("host", text="Host")
        self.proxy_tree.heading("port", text="Port")
        self.proxy_tree.column("#0", width=110)
        self.proxy_tree.column("type", width=70, anchor="center")
        self.proxy_tree.column("host", width=110)
        self.proxy_tree.column("port", width=60, anchor="center")
        self.proxy_tree.pack(fill="both", expand=True, padx=5, pady=5)

        form = tk.Frame(frame, bg=PANEL_BG)
        form.pack(fill="x", padx=5, pady=5)

        tk.Label(form, text="Label", bg=PANEL_BG, fg=FG).grid(row=0, column=0, sticky="w")
        self.label_entry = tk.Entry(form, width=12)
        self.label_entry.grid(row=0, column=1, padx=3)

        tk.Label(form, text="Type", bg=PANEL_BG, fg=FG).grid(row=0, column=2, sticky="w")
        self.type_var = tk.StringVar(value="SOCKS5")
        type_menu = ttk.Combobox(form, textvariable=self.type_var, values=["SOCKS5", "HTTP"],
                                  width=7, state="readonly")
        type_menu.grid(row=0, column=3, padx=3)

        tk.Label(form, text="Host", bg=PANEL_BG, fg=FG).grid(row=1, column=0, sticky="w")
        self.host_entry = tk.Entry(form, width=12)
        self.host_entry.grid(row=1, column=1, padx=3)

        tk.Label(form, text="Port", bg=PANEL_BG, fg=FG).grid(row=1, column=2, sticky="w")
        self.port_entry = tk.Entry(form, width=7)
        self.port_entry.grid(row=1, column=3, padx=3)

        btn_frame = tk.Frame(frame, bg=PANEL_BG)
        btn_frame.pack(fill="x", padx=5, pady=(0, 5))
        tk.Button(btn_frame, text="➕ Add Proxy", command=self.add_proxy,
                  bg=ACCENT, fg="black").pack(side="left", padx=2)
        tk.Button(btn_frame, text="📥 Load Demo List", command=self.load_demo_proxies,
                  bg="#44475a", fg=FG).pack(side="left", padx=2)
        tk.Button(btn_frame, text="🗑 Remove", command=self.remove_selected_proxy,
                  bg="#44475a", fg=FG).pack(side="left", padx=2)

    def _build_chain_builder(self, parent):
        frame = tk.LabelFrame(parent, text="2. Chain Builder (hop order)", bg=PANEL_BG, fg=FG,
                               font=("Segoe UI", 10, "bold"))
        frame.grid(row=0, column=1, sticky="nsew", padx=5, pady=5)
        parent.grid_columnconfigure(1, weight=2)

        self.chain_listbox = tk.Listbox(frame, height=12, bg="#1b1c26", fg=FG,
                                         selectbackground=ACCENT)
        self.chain_listbox.pack(fill="both", expand=True, padx=5, pady=5)

        btns = tk.Frame(frame, bg=PANEL_BG)
        btns.pack(fill="x", padx=5, pady=(0, 5))
        tk.Button(btns, text="⬆ Add →", command=self.add_to_chain,
                  bg=ACCENT, fg="black").pack(side="left", padx=2)
        tk.Button(btns, text="✖ Remove", command=self.remove_from_chain,
                  bg="#44475a", fg=FG).pack(side="left", padx=2)
        tk.Button(btns, text="↑", command=lambda: self.move_chain_item(-1),
                  bg="#44475a", fg=FG).pack(side="left", padx=2)
        tk.Button(btns, text="↓", command=lambda: self.move_chain_item(1),
                  bg="#44475a", fg=FG).pack(side="left", padx=2)

    def _build_visualization(self, parent):
        frame = tk.LabelFrame(parent, text="3. Live Request Path", bg=PANEL_BG, fg=FG,
                               font=("Segoe UI", 10, "bold"))
        frame.grid(row=0, column=2, sticky="nsew", padx=5, pady=5)
        parent.grid_columnconfigure(2, weight=3)

        self.canvas = tk.Canvas(frame, bg="#14151d", highlightthickness=0, height=400)
        self.canvas.pack(fill="both", expand=True, padx=5, pady=5)
        self.canvas.bind("<Configure>", lambda e: self.redraw_canvas())

    def _build_controls(self, parent):
        frame = tk.Frame(parent, bg=BG)
        frame.pack(fill="x", padx=10, pady=(0, 5))

        tk.Button(frame, text="🧪 Test Chain Connectivity", command=self.on_test_chain,
                  bg=ACCENT, fg="black", font=("Segoe UI", 10, "bold")).pack(side="left", padx=5)
        tk.Button(frame, text="🚀 Send Request Through Chain", command=self.on_send_request,
                  bg="#50c878", fg="black", font=("Segoe UI", 10, "bold")).pack(side="left", padx=5)

        tk.Label(frame, text="Target (used for the real request test):", bg=BG, fg="#9a9ca8"
                 ).pack(side="left", padx=(20, 5))
        self.target_label = tk.Label(frame, text="api.ipify.org (shows your effective exit IP)",
                                      bg=BG, fg=ACCENT)
        self.target_label.pack(side="left")

    def _build_log(self, parent):
        frame = tk.LabelFrame(parent, text="4. Log / Results", bg=PANEL_BG, fg=FG,
                               font=("Segoe UI", 10, "bold"))
        frame.pack(fill="both", expand=False, padx=10, pady=(0, 10))

        self.log_text = tk.Text(frame, height=9, bg="#101019", fg="#c9f2c9",
                                 font=("Consolas", 9), state="disabled")
        self.log_text.pack(fill="both", expand=True, padx=5, pady=5)

    # ------------------------------------------------------------------
    # Proxy manager actions
    # ------------------------------------------------------------------
    def add_proxy(self):
        label = self.label_entry.get().strip() or f"Proxy{len(self.available_proxies) + 1}"
        ptype = self.type_var.get()
        host = self.host_entry.get().strip()
        port = self.port_entry.get().strip()

        if not host or not port:
            messagebox.showwarning("Missing info", "Host and Port are required.")
            return
        try:
            port_int = int(port)
        except ValueError:
            messagebox.showwarning("Invalid port", "Port must be a number.")
            return

        proxy = Proxy(label, ptype, host, port_int)
        self.available_proxies.append(proxy)
        self.proxy_tree.insert("", "end", iid=str(id(proxy)), text=proxy.label,
                                values=(proxy.ptype, proxy.host, proxy.port))

        self.label_entry.delete(0, "end")
        self.host_entry.delete(0, "end")
        self.port_entry.delete(0, "end")
        self.log(f"Added proxy {proxy}")

    def load_demo_proxies(self):
        for entry in DEMO_PROXIES:
            proxy = Proxy(entry["label"], entry["type"], entry["host"], entry["port"])
            self.available_proxies.append(proxy)
            self.proxy_tree.insert("", "end", iid=str(id(proxy)), text=proxy.label,
                                    values=(proxy.ptype, proxy.host, proxy.port))
        self.log("Loaded demo proxy list (RFC 5737 example addresses — for UI demo only, "
                  "will show as unreachable in a real connectivity test).")

    def remove_selected_proxy(self):
        selected = self.proxy_tree.selection()
        if not selected:
            return
        for iid in selected:
            proxy = self._find_proxy_by_id(iid)
            if proxy:
                self.available_proxies.remove(proxy)
                if proxy in self.chain:
                    self.chain.remove(proxy)
            self.proxy_tree.delete(iid)
        self._refresh_chain_listbox()

    def _find_proxy_by_id(self, iid):
        for p in self.available_proxies:
            if str(id(p)) == iid:
                return p
        return None

    # ------------------------------------------------------------------
    # Chain builder actions
    # ------------------------------------------------------------------
    def add_to_chain(self):
        selected = self.proxy_tree.selection()
        if not selected:
            messagebox.showinfo("Select a proxy", "Pick a proxy from the list first.")
            return
        for iid in selected:
            proxy = self._find_proxy_by_id(iid)
            if proxy and proxy not in self.chain:
                self.chain.append(proxy)
        self._refresh_chain_listbox()
        self.redraw_canvas()

    def remove_from_chain(self):
        sel = self.chain_listbox.curselection()
        if not sel:
            return
        index = sel[0]
        del self.chain[index]
        self._refresh_chain_listbox()
        self.redraw_canvas()

    def move_chain_item(self, direction):
        sel = self.chain_listbox.curselection()
        if not sel:
            return
        i = sel[0]
        j = i + direction
        if 0 <= j < len(self.chain):
            self.chain[i], self.chain[j] = self.chain[j], self.chain[i]
            self._refresh_chain_listbox()
            self.chain_listbox.selection_set(j)
            self.redraw_canvas()

    def _refresh_chain_listbox(self):
        self.chain_listbox.delete(0, "end")
        for i, p in enumerate(self.chain, 1):
            self.chain_listbox.insert("end", f"{i}. {p.label} ({p.ptype} {p.host}:{p.port})")

    # ------------------------------------------------------------------
    # Visualization
    # ------------------------------------------------------------------
    def _node_labels(self):
        return ["You"] + [p.label for p in self.chain] + ["Target"]

    def redraw_canvas(self, highlight_index=None, highlight_color=None, statuses=None):
        """
        Redraw the hop diagram. `statuses` (optional) is a list parallel
        to self.chain of 'ok' / 'fail' / None to colour each proxy node.
        """
        self.canvas.delete("all")
        labels = self._node_labels()
        n = len(labels)
        width = max(self.canvas.winfo_width(), 600)
        height = max(self.canvas.winfo_height(), 300)
        if n == 0:
            return

        margin = 60
        spacing = (width - 2 * margin) / max(n - 1, 1)
        y = height // 2
        radius = 34

        self.node_coords = []
        for i, label in enumerate(labels):
            x = margin + spacing * i
            self.node_coords.append((x, y))

            if label == "You":
                color = "#50c878"
            elif label == "Target":
                color = "#ffb86c"
            else:
                color = IDLE_COLOR
                proxy_idx = i - 1
                if statuses and proxy_idx < len(statuses) and statuses[proxy_idx] is not None:
                    color = OK_COLOR if statuses[proxy_idx] == "ok" else FAIL_COLOR

            if highlight_index is not None and i == highlight_index:
                color = highlight_color or ACCENT

            self.canvas.create_oval(x - radius, y - radius, x + radius, y + radius,
                                     fill=color, outline="#0a0a0f", width=2)
            self.canvas.create_text(x, y, text=label[:10], fill="black",
                                     font=("Segoe UI", 8, "bold"), width=radius * 2 - 6)

            if i > 0:
                px, py = self.node_coords[i - 1]
                self.canvas.create_line(px + radius, py, x - radius, y,
                                         fill="#565869", width=2, arrow=tk.LAST)

    def animate_path(self, on_complete=None, statuses=None):
        """Animate a 'packet' travelling hop by hop across the current chain."""
        labels = self._node_labels()

        def step(i=0):
            if i >= len(labels):
                self.redraw_canvas(statuses=statuses)
                if on_complete:
                    on_complete()
                return
            self.redraw_canvas(highlight_index=i, statuses=statuses)
            self.root.after(350, lambda: step(i + 1))

        step()

    # ------------------------------------------------------------------
    # Logging
    # ------------------------------------------------------------------
    def log(self, message):
        timestamp = time.strftime("%H:%M:%S")
        self.log_text.configure(state="normal")
        self.log_text.insert("end", f"[{timestamp}] {message}\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def log_threadsafe(self, message):
        self.root.after(0, lambda: self.log(message))

    # ------------------------------------------------------------------
    # Button handlers (spawn background threads for networking)
    # ------------------------------------------------------------------
    def on_test_chain(self):
        if not self.chain:
            messagebox.showinfo("Empty chain", "Add at least one proxy to the chain first.")
            return
        self.log(f"Testing connectivity for {len(self.chain)} hop(s)...")
        threading.Thread(target=self._test_chain_worker, daemon=True).start()

    def _test_chain_worker(self):
        results = test_chain_connectivity(self.chain)
        statuses = []
        for r in results:
            status = "ok" if r.reachable else "fail"
            statuses.append(status)
            if r.reachable:
                self.log_threadsafe(f"✅ {r.proxy.label}: reachable in {r.latency_ms} ms")
            else:
                self.log_threadsafe(f"❌ {r.proxy.label}: unreachable ({r.error})")
        self.root.after(0, lambda: self.animate_path(statuses=statuses))

    def on_send_request(self):
        if not self.chain:
            messagebox.showinfo("Empty chain", "Add at least one proxy to the chain first.")
            return
        self.log("Sending a real request through the chain (to api.ipify.org)...")
        threading.Thread(target=self._send_request_worker, daemon=True).start()

    def _send_request_worker(self):
        all_socks5 = all(p.ptype == "SOCKS5" for p in self.chain)
        try:
            if all_socks5:
                self.log_threadsafe(f"Building {len(self.chain)}-hop SOCKS5 tunnel...")
                ip, elapsed = get_exit_ip_via_chain(self.chain)
                self.log_threadsafe(
                    f"✅ Request succeeded through full {len(self.chain)}-hop chain. "
                    f"Target sees exit IP: {ip} (total time {elapsed} ms)"
                )
            else:
                last_hop = self.chain[-1]
                self.log_threadsafe(
                    "Chain includes an HTTP proxy — true multi-hop HTTP chaining isn't "
                    f"supported by the standard library, so routing the final request "
                    f"through the last hop only: {last_hop.label}"
                )
                ip, elapsed = get_exit_ip_via_single_http_proxy(last_hop)
                self.log_threadsafe(
                    f"✅ Request succeeded via {last_hop.label}. "
                    f"Target sees exit IP: {ip} (time {elapsed} ms)"
                )
            self.root.after(0, lambda: self.animate_path(statuses=["ok"] * len(self.chain)))
        except Exception as e:
            self.log_threadsafe(f"❌ Request failed: {e}")
            self.root.after(0, lambda: self.animate_path(statuses=["fail"] * len(self.chain)))
