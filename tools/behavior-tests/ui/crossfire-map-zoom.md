# Original Alien Crossfire Map zoom and viewport pick at 800×600

Two fresh original Alien Crossfire runs match at 12 checkpoints
on physical 800×600 displays. The compact seeded Gaian MY2101
opening uses the same stock actors and map as the minimap trace.
[Declared case](cases/crossfire-map-zoom.json) ·
[Original observations](observations/smacx-gog-2.0-crossfire-map-zoom.json) ·
[Compact minimap](crossfire-minimap-viewport.md)

## Map menu and zoom

The original Map heading occupies `[5,235,134,253]` and opens
a submenu at `[139,247,390,587]`. Its 24 rows include these
six zoom commands. The recorder measures their painted labels
and shortcut glyphs separately.

| Zoom command | Key | Row bounds |
| --- | --- | --- |
| Zoom In | Z | `[139,275,390,289]` |
| Zoom Out | X | `[139,289,390,303]` |
| Standard Zoom In | Shift+Z | `[139,303,390,317]` |
| Standard Zoom Out | Shift+X | `[139,317,390,331]` |
| Full Zoom In | Ctrl+Z | `[139,331,390,345]` |
| Full Zoom Out | Ctrl+X | `[139,345,390,359]` |

The actual Zoom In and Zoom Out clicks close the child submenu
and leave the parent menu visible. Reopening the child uses the
same Map heading directly. The lower HUD Menu button then closes
the parent. Pressing X below the initial zoom and Z to restore it
uses the original shortcuts.

| Observed view | Native zoom | Tile pitch | Top-left tile | Base name | Scout highlight |
| --- | --- | --- | --- | --- | --- |
| Initial view | 0 | 96 × 48 | (10, 58) | `[392,235,473,246]` | `[423,177,436,204]` |
| Zoom In click | 2 | 112 × 56 | (11, 59) | `[408,246,489,257]` | `[435,178,450,209]` |
| Zoom Out click | 0 | 96 × 48 | (10, 58) | `[392,235,473,246]` | `[423,177,436,204]` |
| X below the initial zoom | −2 | 88 × 44 | (9, 57) | `[400,237,481,248]` | `[429,183,442,207]` |
| Z restoration | 0 | 96 × 48 | (10, 58) | `[392,235,473,246]` | `[423,177,436,204]` |

The native camera target remains (19, 67) during zoom, and the
pixel origin remains (0, 0). The zoom levels and pitches match
the independently recorded 1024×768 original. The 81×11 name
glyphs move with the map. The Scout highlight changes size.
[Original 1024×768 zoom](../state_trace/map-zoom-locations.md)

## Main viewport selection

A left click at `(528,216)` targets the empty tile (21, 67).
Both original actors stay on (19, 67), with tile byte offset
59,356. The base name moves 96 pixels left to
`[296,235,377,246]`. Backspace keeps the camera on (21, 67)
and changes the native mode from 1 to 0 while retaining unit
ID 0. The selected Scout highlight disappears in the sampled
view and a lit cursor stroke around the home base occupies
`[292,194,383,239]`. Pressing C restores the original camera
fields while view mode stays active. The lit stroke now
occupies `[388,194,479,239]`.
[Original 1024×768 map pick](../state_trace/map-pick-locations.md)

The recorder compares seven original factions and treasuries,
seven units and seven bases after each input. The stored native
world is unchanged. The location index includes 325 physical
viewport rectangles. The recorded actions include seven actual
viewport clicks. Bounds use a top-left origin and exclusive right
and bottom edges.

The case records activation of the relative Zoom In and Out
commands, one empty tile pick, and sampled lit cursor states.
The [zoom preset trace](crossfire-map-zoom-presets.md) covers the
Standard and Full Zoom commands. Occupied or edge-pixel picks and
blink timing remain open. Raw screenshots and installed original
assets stay private.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture)
with pinned Wine 11.20, `SMAC_UI_WINDOWS_PYTHON_ROOT`, and the private
audio dependencies from the [compact Audio/Visual trace](crossfire-audio-visual-viewport.md).

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-map-zoom.json \
  --command 'python3 tools/behavior-tests/ui/crossfire_map_zoom_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-map-zoom-800' \
  --output /tmp/smac-map-zoom-800.json --timeout 420 --jobs 1 --repeat 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_crossfire_map_zoom.py'
```
