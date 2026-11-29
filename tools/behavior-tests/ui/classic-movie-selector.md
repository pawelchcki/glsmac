# Classic Scenario Editor movie selector

Two fresh original classic `terran.exe` runs under Wine 11.20
reproduce the accepted Gaian landing and 19 new checkpoints. The
disabled **View Movies** command becomes available after the player
accepts the original Scenario Editor activation warning. Opening it
shows **Select Secret Project Movie** with Clinical Immortality selected.
[Landing](classic-landing-locations.md),
[case](cases/classic-movie-selector.json),
[original evidence](observations/smac-gog-classic-movie-selector.json).

The route highlights The Ascent to Transcendence, then clicks the
scrollbar track below the thumb three times. It records all 33 distinct
movie names across four views of 12, 12, 11, and 1 rows. Each adjacent
pair shares a boundary item. While the selected movie is out of view,
the visible rows have no selection highlight. Clicking the final
Xenoempathy Dome row highlights it. Cancel returns to the editor menu
and the Menu button closes that overlay. Reopening the selector
restores the first page and Clinical Immortality focus. A second Cancel
and Menu click restore the editor map.

| Original element | Measured viewport bounds |
| --- | --- |
| Scenario View Movies | [140, 341, 427, 361] |
| Movie selector / list frame | [171, 210, 853, 546] / [178, 245, 844, 476] |
| First row | [181, 248, 841, 264] |
| Scrollbar frame / track | [863, 226, 893, 478] / [868, 258, 889, 451] |
| Scroll up / down glyphs | [869, 237, 885, 251] / [869, 456, 885, 469] |
| OK / Cancel | [181, 488, 508, 508] / [514, 488, 841, 508] |

The evidence stores each visible row and its label bounds, the
scrollbar thumb positions, both buttons, and the unchanged visible
MY2101 and Scout status. Each run compares private energy and tile
labels against its own opening map. The active Scenario submenu covers
the tile panel during its two checkpoints. Bounds are unscaled
1024×768 viewport pixels with a top-left origin and exclusive right
and bottom edges.

## Playback diagnostic

In separate disposable pilots, choosing **OK** for Xenoempathy Dome
and for Clinical Immortality each reached Wine's serious-error dialog
for `terran.exe`. Both installed movie files were present. These
attempts establish a playback blocker for this environment. Video
frames, playback viewport, skip behavior, and audio output remain
unverified. The repeat-backed route covers the selector and Cancel.
A later Classic trial using Wine's built-in DirectDraw with DirectDraw
enabled reached the same actual Clinical Immortality picker and serious
error after OK. A separate Alien Crossfire startup with opening playback
enabled reached a Wine error before any measured movie frame. The Classic
selector remains the repeat-backed playback-related case.

Raw screenshots and runtime logs stay private.
[Recorder](classic_movie_selector_original.py),
[evidence tests](../test_classic_movie_selector.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and use
the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-movie-selector.json \
  --command 'python3 tools/behavior-tests/ui/classic_movie_selector_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-movie-raw' \
  --output /tmp/smac-classic-movie-selector.json --timeout 390 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_movie_selector.py
```
