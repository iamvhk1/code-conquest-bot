strategies:

1. use scouts or any fast moving things to view the map once fully, and map the portals too and store it for later optimised gameplays

2. Maybe utilise the locations of the hidden mines to lure in the enemies

3. first mine the land near our base, and then for further mining on the contested area, we send atleast two standard bots for fighting and a carrier and a miner - kind of like a convoy

4. set a threshold of sorts, way to be decided later, and once certain conditions are fulfilled, we go aggressive and try to loot the opponent. need to calculate for how long we can loot, and how many to send, what to send.

5. Parking a rover on the enemy vault stops them from spawning (spawns need an empty vault tile). It also takes 25 of their ore per turn, which is worth roughly 50 points to you once you deposit it.
The turret deals 10 per turn, so a Standard lasts about 10 turns and a Carrier (120 HP, 180 cargo) about 12.
Symmetry means you can work out what you haven't seen. In 1v1, tile (x,y) mirrors (W−1−x, H−1−y). Terrain, oil, starting ore, portals and mine positions are all mirrored, so one scan also tells you where the enemy's copies of those mines are.
The PLAYERS line shows the enemy's bank and upgrade levels every turn, so you can tell when they are saving up, building rovers or upgrading.
The 20 tournament maps are public and the map generator is deterministic. A bot could identify the map from its size and vault position and know the whole layout in advance, including the hidden mines.
This isn't an engine bug, but the Conduct page allows disqualification for exploits, so ask the organisers before relying on it.

TODO:
1. implement the upgrades, and internal priority.