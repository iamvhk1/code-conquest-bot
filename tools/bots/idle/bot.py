#!/usr/bin/env python3
"""Opponent that never acts: for single-player tests (openings, logistics). Its rovers just stand still."""
import sys

for line in sys.stdin:
    line = line.strip()
    if line == "END" and not hasattr(sys, "_ready"):
        sys._ready = True
        print("READY", flush=True)
    elif line.startswith("TURN "):
        turn = line.split()[1]
    elif line == "END":
        print(turn + ";", flush=True)
