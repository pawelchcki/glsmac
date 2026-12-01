# Original Alien Crossfire Show Base Names at restart and new game

Two independent pinned originals agree across twelve checkpoints at
physical 800×600. Both runs open the seeded Gaian first-city game,
turn Show Base Names off through the original Map Preferences, and
confirm Quit. The old Wine game process exits with observed status 1.
The recorder starts the original executable again inside the same
private installation and reads the native setting at its title.
[Declared case](cases/crossfire-preferences-restart.json) ·
[Original observations](observations/smacx-gog-2.0-crossfire-preferences-restart.json)

The original title reads Show Base Names off. Choosing Start Game
and loading the same declared map with the same seed creates the
matching seven-player opening. The new game reads Show Base Names on.
Gaia's Landing and its production caption return to their original
positions. Its reopened Map Preferences checkbox also shows on.

| Original boundary | Show Base Names |
| --- | --- |
| Initial map | On |
| Unchecked draft | On in native state |
| Map after OK and both Quit choices | Off |
| Cold title | Off |
| New game map and reopened Map Preferences | On |

The recording measures the original preferences controls and
checkmark, map captions, Quit text and choices, and selected title
item. The seed, physical display and all seven players' accepted
opening state match in both new games. The route observes a fresh
Start Game after restart. Loading an existing save after restart
and other preference resets remain open.
[Compact Game and Map Preferences](crossfire-game-map-preferences.md)

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture),
with `SMAC_UI_WINDOWS_PYTHON_ROOT` and the private null audio sink
dependencies from the
[compact Audio/Visual trace](crossfire-audio-visual-viewport.md).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-preferences-restart.json \
  --command 'python3 -m ui.crossfire_preferences_restart_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-compact-restart' \
  --output /tmp/smac-compact-restart.json --timeout 600 --repeat 2 --jobs 1
python3 -m unittest discover -s tools/behavior-tests -p 'test_crossfire_preferences_restart.py'
```
