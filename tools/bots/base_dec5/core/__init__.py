"""Shared core for the Code Conquest bot and the offline tools.

    protocol  reading INIT/TURN blocks, writing answers, logging to stderr
    stats     rover stats from CONFIG + upgrade levels (same integer maths as the engine)
    world     everything the bot knows: memory of the map, symmetry inference, stored maps
    pathing   distance fields over the known map (oil, portals, mines)
    orders    one turn's commands, checked against the engine's rules before they are sent
"""
