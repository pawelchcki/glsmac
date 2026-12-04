# Original Alien Crossfire Map zoom presets at 800×600

This trace starts in the same seeded Gaian MY2101 world as the
[compact relative zoom trace](crossfire-map-zoom.md). It exercises
Standard Zoom In, Standard Zoom Out, Full Zoom In and Full Zoom Out.
The first Ctrl+X establishes the outer zoom before the menu route.
The keyboard route repeats the same sequence from that outer zoom.
[Declared case](cases/crossfire-map-zoom-presets.json) ·
[Original observations](observations/smacx-gog-2.0-crossfire-map-zoom-presets.json)

Both fresh Wine runs agree at 16 checkpoints on physical 800×600
displays. The trace contains 536 viewport rectangles. Each click
targets the independently measured zoom-label glyphs. The observer
records native zoom, tile pitch, camera target and origin, active
Scout selection, parent and child menu state, and the painted base
name, project caption and Scout highlight. It checks all seven
factions, their units, bases and treasuries at each action boundary.

| Control | Shortcut | Native zoom | Tile pitch | Top-left tile | Pixel origin |
| --- | --- | ---: | --- | --- | --- |
| Standard Zoom In | Shift+Z | 0 | 96 × 48 | (10, 58) | (0, 0) |
| Standard Zoom Out | Shift+X | −6 | 64 × 32 | (6, 54) | (0, 0) |
| Full Zoom In | Ctrl+Z | 16 | 200 × 100 | (14, 62) | (0, 0) |
| Full Zoom Out | Ctrl+X | −14 | 8 × 4 | (38, 4) | (320, 113) |

Every zoom leaves the target at (19, 67). Each menu command
closes the Map submenu and keeps the parent menu open. The key
and pointer routes agree on native camera geometry and on the
sampled world anchors.

The original hides the city and production captions at Full Zoom
Out. The viewport search records no pixels in the Scout highlight's
palette at those sampled checkpoints. Its native selection and tile
persist. The white highlight bounds for the other presets come from
lit samples. The compact Standard Zoom Out production caption read normalizes
the observed leading brace OCR error to an opening parenthesis.
Other map sizes, off-center zooms and highlight timing remain open.

## GLSMAC replay

Run `python3 tools/behavior-tests/ui/pr110_candidate.py --runtime build/wasm/bin/GLSMAC.js`
from the repository root. The zoom case dispatches all ten pointer inputs
and five keys through the mounted menu and shortcut handlers at 800×600.
It compares camera state, control bounds, selection, all seven players,
bases, units and balances at each recorded boundary.

The WASM worker samples atlas alpha at pixel centers from the native caption
and lit Scout sprite instances. It uses the engine's bundled Terminus font
and a synthetic Scout mask. This measures the positioned ink bounds and
Full Zoom Out suppression independently of proprietary artwork. Window
compositing, installed font glyph shapes, menu text rasterization and
real-time blink phase are outside the replay.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture)
with pinned Wine 11.20, `SMAC_UI_WINDOWS_PYTHON_ROOT`, and the private
audio dependencies from the [compact Audio/Visual trace](crossfire-audio-visual-viewport.md).

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-map-zoom-presets.json \
  --command 'python3 tools/behavior-tests/ui/crossfire_map_zoom_presets_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-map-zoom-presets-800' \
  --output /tmp/smac-map-zoom-presets-800.json --timeout 420 --jobs 1 --repeat 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_crossfire_map_zoom*.py'
```
