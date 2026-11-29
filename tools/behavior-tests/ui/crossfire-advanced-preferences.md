# Original Alien Crossfire Advanced, Warning, and Automation Preferences at 800×600

Two fresh original Alien Crossfire runs agree at 18 checkpoints on private
X displays limited to physical 800×600. The original opens Game
Preferences, visits Advanced, then visits both pages of Warning and the
Automation tab. The route preserves the entire observed seven-player
MY2101 world. Game sound goes to the private null sink.
[Declared case](cases/crossfire-advanced-preferences.json) ·
[Original observation](observations/smacx-gog-2.0-crossfire-advanced-preferences.json)

## Observed controls

| Original view | Visible checkbox rows | Native checkbox bounds |
| --- | ---: | --- |
| Advanced Preferences | 12 | `[306,10,763,386]` |
| Warning Preferences | 13 | `[306,10,763,331]` |
| Warning continuation | 4 | `[306,10,763,291]` |
| Automation Preferences | 14 | `[306,10,763,386]` |

The recorder measures the two parts of each checkbox row, ten navigation
and footer button faces and glyphs, and the visible top frame. The active
tab highlight agrees with the native selection. The visible controls also
carry their original registered identity, parent, and child index.
The Game tab supplies the navigation prefix.
[Game and Map at 800×600](crossfire-game-map-preferences.md) ·
[Preferences widget inventory at 1024×768](preferences-widget-tree.md)

Warning **More** and **Back** use the same original registration and
logical bounds `[306,360,520,380]`. The lower HUD leaves a gap in the
blue fill at rows 375 through 377. The measured fill bands are
`[306,360,520,375]` and `[306,378,498,380]`, and the exposed label
is clickable in both states. Clicking More shows the four continuation
rows. Clicking Back restores the thirteen original rows. The row labels
agree with the separately traced Classic Warning pages.
[Classic Warning comparison](classic-map-preferences.md)

All 43 target-tab rows have measured label locations and checkbox paint.
Known Automation font ambiguities in OCR are normalized using the original
visible glyphs. Across the 18 checkpoints, the location index records 633
viewport rectangles and 166 separate native logical rectangles. The
physical viewport uses half-open bounds with origin at the top left.

## New facility warning setting

**Stop for new facilities built.** starts checked. Clearing it changes
the draft checkmark while the native setting stays on. The draft survives
a visit to Automation and back. Cancel closes the dialog, and reopening
shows the original checked state. Clearing it again and clicking OK
clears the native warning bit. Reopening shows the unchecked state.
Checking it again leaves the native bit clear until the next OK.
The final reopen verifies the restored native and painted values before
Escape closes the dialog.

This is a same-process preference trace. No turn or facility completion
occurs. Warning delivery, Advanced and Automation setting effects, and
cold-restart persistence are outside its scope. Raw captures stay private.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture)
with `SMAC_UI_WINDOWS_PYTHON_ROOT`, pinned Wine 11.20 and the private audio
sink dependencies listed with the
[800×600 Audio/Visual trace](crossfire-audio-visual-viewport.md).

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-advanced-preferences.json \
  --command 'python3 tools/behavior-tests/ui/crossfire_advanced_preferences_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-advanced-preferences-800' \
  --output /tmp/smac-advanced-preferences-800.json --timeout 420 --jobs 1 --repeat 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_crossfire_advanced_preferences.py'
```
