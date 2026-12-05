#!/usr/bin/env python3
"""Clone of prelim opponent bots (half its army raids) (see ../clones/clone.py)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "clones"))
from clone import run  # noqa: E402

if __name__ == "__main__":
    run("bots2")
