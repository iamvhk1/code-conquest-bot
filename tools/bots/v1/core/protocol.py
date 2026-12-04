"""Engine <-> bot text protocol. stdout carries commands only; everything else goes to stderr."""
import sys

_out = sys.stdout


def log(*args):
    print(*args, file=sys.stderr, flush=True)


def read_block():
    """Lines up to (not including) END. Exits cleanly when the engine closes stdin (game over)."""
    lines = []
    readline = sys.stdin.readline
    while True:
        raw = readline()
        if not raw:
            sys.exit(0)
        line = raw.strip()
        if line == "END":
            return lines
        if line:
            lines.append(line)


def send_ready():
    _out.write("READY\n")
    _out.flush()


def send_turn(turn, commands):
    _out.write(str(turn) + ";" + ";".join(commands) + "\n")
    _out.flush()
