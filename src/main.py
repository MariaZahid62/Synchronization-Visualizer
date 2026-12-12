"""Synchronization Visualizer - entry point.

Run with:   python main.py
"""
import sys

if sys.version_info < (3, 9):
    sys.exit("Python 3.9 or newer is required.")

try:
    import tkinter  # noqa: F401
except ImportError:
    sys.exit("Tkinter is missing. On Linux install it with:  sudo apt install python3-tk")

from gui.app import run

if __name__ == "__main__":
    run()
