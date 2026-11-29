# Classic Dogpile native map and actor locations

> The historical `home_slot` field records the signed short at byte 12. Use the
> [verified home-slot correction](classic-dogpile-home-slots.md) for the original
> unit home at byte 46.

The original Classic observer repeats the entire
[Dogpile first-round route](classic-hotseat-dogpile-round.md). It reads
the settled game states when the Hive map first opens and when the
Spartans close their objective review. The original paint verifies each
point separately from the native map and actor reads.

Each checkpoint records 2,048 positions on the original 64×64 staggered
map, 21 bases and 64 vehicles. The Hive owns 11 bases and 24 units.
The Spartans and Believers each own five bases and 20 units. The record
retains actor lists for all seven faction slots, including empty slots.
It records original actor slots, names, owners and positions, plus each
unit's prototype and raw damage, order and movement fields.

The viewport trace independently measures the Hive Probe Team at (20, 42)
and the Spartan Trained Chaos Speeder at (8, 48). The native records resolve
both positions. The observer checks the original map's separate base and
vehicle presence bits against the actor lists. Multiple actors can occupy
the same tile.

The recorder also reads the whole map when the next Hive turn opens.
Original runs kept the bases and both human factions' unit positions
fixed. The Believers moved units. Two early traces disagreed on the
resulting Believer roster of 19 or 20 units, while the local map controls
and selected Garrison still matched. The recorder preserves each later
world privately and compares the repeatable base and unit change
observations. A repeatable exact Believer route remains open.

Map coordinates count original staggered tile columns and rows. Tile
offsets are byte offsets from the original map array with 44 bytes per
record. These positions are in map space. The companion route carries
the visible 1024×768 viewport bounds and covers the privacy screens.
Native research, treasuries, per-faction visibility, and gameplay after
the recorded call remain open in this Classic route.

[Case](cases/classic-hotseat-dogpile-world.json) ·
[Original observations](observations/smac-gog-classic-hotseat-dogpile-world.json) ·
[Recorder](classic_hotseat_dogpile_world_original.py) ·
[Evidence tests](../test_classic_hotseat_dogpile_world.py)

## Repeat the capture

Use the original licensed installation, Wine and the
[original capture dependencies](classic-hotseat-dogpile.md#repeat-the-capture).
The recorder reads only the fingerprinted Classic instance with its own
Wine prefix. It takes no new in-game actions beyond the verified route.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-hotseat-dogpile-world.json \
  --command 'python3 tools/behavior-tests/ui/classic_hotseat_dogpile_world_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-dogpile-world-raw' \
  --output /tmp/smac-gog-classic-hotseat-dogpile-world.json --timeout 600 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_hotseat_dogpile_world.py
```
