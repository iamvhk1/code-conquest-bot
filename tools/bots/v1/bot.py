#!/usr/bin/env python3
"""Code Conquest bot: entry point. Game logic lives in strategy.py, shared machinery in core/."""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.orders import Orders          # noqa: E402
from core.pathing import Pather         # noqa: E402
from core.protocol import log, read_block, send_ready, send_turn  # noqa: E402
from core.world import World            # noqa: E402
from strategy import Strategy           # noqa: E402

SLOW_TURN_MS = 150
# Debugging: create an empty file `.log_commands` in this folder to echo every answer to stderr.
# (The engine starts bots with a minimal environment, so an environment variable wouldn't reach us.)
LOG_COMMANDS = os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".log_commands"))


def main():
    world = World(read_block())
    world.debug = LOG_COMMANDS
    pather = Pather(world)
    strategy = Strategy(world, pather)
    send_ready()
    log("player %d of %d, vault %s, map %dx%d" % (world.me, world.P, world.home, world.W, world.H))

    while True:
        lines = read_block()
        turn = int(lines[0].split()[1])
        commands = []
        try:
            world.update(lines)
            orders = Orders(world, pather)
            strategy.play(orders)
            commands = orders.commands()
        except Exception:            # never crash: an empty turn beats elimination
            log("t%d error:\n%s" % (turn, traceback.format_exc()))
        ms = world.elapsed_ms()
        if ms > SLOW_TURN_MS:
            log("t%d slow turn: %.0f ms" % (turn, ms))
        if LOG_COMMANDS:
            log("CMD t%d: %s" % (turn, ";".join(commands)))
        send_turn(turn, commands)


if __name__ == "__main__":
    main()
