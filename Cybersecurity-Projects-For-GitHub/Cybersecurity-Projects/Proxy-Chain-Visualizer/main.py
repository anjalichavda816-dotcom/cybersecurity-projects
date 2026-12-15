"""
Proxy Chain Visualizer - Educational Tool
==========================================
Run this file to launch the GUI:

    python main.py

Requires only the Python standard library (tkinter + socket + urllib),
so there is nothing to pip install.
"""

import tkinter as tk
from gui import ProxyChainApp


def main():
    root = tk.Tk()
    app = ProxyChainApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
