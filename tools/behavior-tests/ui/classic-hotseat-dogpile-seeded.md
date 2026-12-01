# Original Classic Dogpile Believer turn with declared RNG inputs

> The historical `home_slot` field records the signed short at byte 12. Use the
> [verified home-slot correction](classic-dogpile-home-slots.md) for the original
> unit home at byte 46.

The paired original
[Dogpile native trace](classic-hotseat-dogpile-world.md) found identical
positions for all Classic actors while both humans played MY2251.
Original Believer rosters varied after the subsequent AI turn. This
case follows the entire verified original route again. At the original
Spartan warning with Yes selected, it sets the pinned GUI thread's CRT
random state and the separate original game random state to the declared
seed. The observer reads both inputs back and verifies that the map and
actor census is identical immediately before and after applying them.
The same original OK input advances the turn in every branch.

The visible Hive campaign and incoming call match the original
[first-round trace](classic-hotseat-dogpile-round.md). The native census
at that point shows the following differences from the previous
Believer roster.

| Declared seed | Believer units | Additions | Removals |
| --- | ---: | --- | --- |
| 1 | 19 | Missile Destroyer | Probe Team and AAA Missile Cruiser |
| 2 | 20 | Missile Destroyer | AAA Missile Cruiser |
| 3 | 22 | Missile Destroyer and two Unity Rovers | AAA Missile Cruiser |

Seed 3 places the two Unity Rovers at (30, 30) and (31, 29). These
are observed roster differences. The case records no intermediate AI
action or source of the arrivals. The native bases and the Hive and
Spartan unit positions match across all three results. Every actor tile
again agrees with the original map occupancy flags.

The tuple of native actors and tile rows keeps original staggered map
coordinates. The visible companion trace retains its separate 1024×768
top-left viewport coordinates. Each of the three inputs is repeated in
two fresh original Classic processes. The seed receipt, variable call
number and raw screenshots stay in the capture environment.

[Cases](cases/classic-hotseat-dogpile-seeded.json) ·
[Original observations](observations/smac-gog-classic-hotseat-dogpile-seeded.json) ·
[Recorder](classic_hotseat_dogpile_seeded_original.py) ·
[Evidence tests](../test_classic_hotseat_dogpile_seeded.py)

## Repeat the capture

Use the original dependencies from the [Dogpile setup](classic-hotseat-dogpile.md)
and set SMAC_UI_WINDOWS_PYTHON_ROOT to the Wine-compatible Windows helper.

~~~sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-hotseat-dogpile-seeded.json \
  --command 'python3 tools/behavior-tests/ui/classic_hotseat_dogpile_seeded_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-dogpile-seeded-raw' \
  --output /tmp/smac-gog-classic-hotseat-dogpile-seeded.json --timeout 600 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_hotseat_dogpile_seeded.py
~~~
