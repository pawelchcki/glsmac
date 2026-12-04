# Original Alien Crossfire Pause at End of Turn

Two repeat-2 cases start from the same seeded Gaian MY2101 world
on an unscaled 800×600 display. Both open original Preferences,
check **Pause at End of Turn**, close the dialog and send H to the
last ready Scout. One closes with Cancel and the other with OK.
[Declared cases](cases/crossfire-pause-at-turn-end.json) ·
[Original observations](observations/smacx-gog-2.0-crossfire-pause-at-turn-end.json)

| Original route | After the dialog | After H | Next input |
| --- | --- | --- | --- |
| Cancel | Pause remains off | The game reaches MY2102 automatically | None |
| OK | Pause is on | MY2101 stays active with Turn Complete visible | Click Turn Complete to advance to MY2102 |

In the paused case the Scout stays on (19, 67), takes native
order code 2 with zero spent movement, and leaves selection.
All other units, cities, player records and treasuries match
the opening at that checkpoint. The recorder waits at least
two seconds before reading the paused state. The original
Turn Complete click uses the center of the painted button text.

The automatic and manual routes agree on the observed MY2102
world and all seven treasury balances. The six rivals move
and the Gaian Scout stays on the base tile. The two cases add
eleven checkpoints and 173 viewport rectangles. They build on
the [original Game and Map Preferences trace](crossfire-game-map-preferences.md).
Additional turns, other unit orders, network play, timing
and full-window rasterization remain open.

## GLSMAC replay

Run `python3 tools/behavior-tests/ui/pr110_candidate.py --runtime build/wasm/bin/GLSMAC.js`
from the repository root. Each route starts a fresh native seven-faction
world with round seed 1. The fixture supplies the seven recorded starting
sites on flat arid terrain. The game applies planetfall, city production,
research, rival orders and treasury changes. Process-local entity IDs are
normalized to the opening city's and Scout's indices.

Mounted Preferences and HUD controls receive Ctrl+P, pointer clicks and H.
A deterministic display clock delivers two seconds of eligible callbacks
after H. The replay compares the dialog, committed preferences, selection,
year, complete world and seven treasuries at their recorded checkpoints.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture)
with pinned Wine 11.20, `SMAC_UI_WINDOWS_PYTHON_ROOT`, and the private
audio dependencies from the [compact Audio/Visual trace](crossfire-audio-visual-viewport.md).

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-pause-at-turn-end.json \
  --command 'python3 tools/behavior-tests/ui/crossfire_pause_at_turn_end_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-pause-at-turn-end-800' \
  --output /tmp/smac-pause-at-turn-end-800.json --timeout 420 --jobs 1 --repeat 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_crossfire_pause_at_turn_end.py'
```
