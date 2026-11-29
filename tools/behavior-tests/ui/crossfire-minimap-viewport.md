# Original Alien Crossfire World Map and Detail Map at 800×600

Two fresh pinned original Alien Crossfire runs match at 11
checkpoints on physical 800×600 displays. The compact Gaian
opening uses the stock seeded 40×80 flat-arid map. The route
hovers both lower-HUD buttons, clicks two points in World Map,
returns with C after each click, then tries the same north
point in Detail Map and restores World Map.
[Declared case](cases/crossfire-minimap-viewport.json) ·
[Original observations](observations/smacx-gog-2.0-crossfire-minimap-viewport.json) ·
[Original 1024×768 observations](../state_trace/minimap-pick-locations.md)

| Original action | Native camera target | Painted overview frame or Detail Map grid |
| --- | --- | --- |
| Initial World Map | (19, 67) | White camera frame absent |
| World Map click (671, 482) | (19, 33) | `[615,467,723,494]` |
| C | (19, 67) | `[615,518,723,545]` |
| World Map click (711, 528) | (25, 65) | `[651,515,759,542]` |
| C | (19, 67) | `[615,518,723,545]` |
| Detail Map button | (19, 67) | `[556,432,795,551]` |
| Detail Map click (671, 482) | (19, 67) | `[556,432,795,551]` |
| World Map button | (19, 67) | `[615,518,723,545]` |

Both original map surfaces have native bounds `[556,432,795,551]`.
The World Map button at `[680,558,734,590]` shows its named
tooltip at `[674,544,739,558]`. Detail Map at
`[736,558,790,590]` shows its named tooltip at
`[730,544,795,558]`. The selected button's bright paint
matches the visible native surface in every capture. The
recorder moves the pointer away after the clicks. The World
Map tooltip dismissal is captured before the first camera click.

Relative to the pane origin, both compact click points are one
pixel higher than the 1024×768 input points. The north click
targets (19, 33) in the compact trace and (19, 35) in the
1024×768 trace. Both east clicks target (25, 65). The camera zoom
stays at 0 and the tile pitch stays 96 × 48 pixels throughout.

Gaia's Landing and its Scout remain on (19, 67). The north
click takes their visible anchors outside the sampled main map.
The east click shifts the city name from `[392,235,473,246]` to
`[104,283,185,294]` and the Scout highlight from
`[423,177,436,204]` to `[135,225,148,252]`.
The tracked camera fields and both anchors return with C.
The compact opening shows the overview terrain before the first
camera action. The white frame first appears at the north click.
The first C returns the camera to (19, 67) and leaves the frame
visible there. The World Map's painted terrain extent stays
`[640,530,687,541]` while its white viewport frame moves.
The HUD tile readout remains (19, 67) during all actions.

The recorder checks all seven native factions, bases, units and
treasuries, along with the active Scout, after every input.
It stores the unchanged native world once. The bounds use
half-open viewport pixels from the upper left. The index contains
140 physical viewport rectangles and 77 native rectangle records.
Tooltip samples retain the native surface and camera and the
painted static base labels. Blink-dependent Scout highlights,
the World Map frame under its tooltip and the partly covered
campaign pane are omitted from those samples. Toolbar switches
and the Detail Map click retain the measured map paint and
native readbacks while transient tooltips and the campaign pane
are outside those checkpoints. Timing, dragging
and additional map configurations remain outside this case.
Raw screenshots and original game files stay private.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture)
with pinned Wine 11.20, `SMAC_UI_WINDOWS_PYTHON_ROOT`, and the private
audio dependencies from the [compact Audio/Visual trace](crossfire-audio-visual-viewport.md).

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-minimap-viewport.json \
  --command 'python3 tools/behavior-tests/ui/crossfire_minimap_viewport_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-minimap-viewport-800' \
  --output /tmp/smac-minimap-viewport-800.json --timeout 420 --jobs 1 --repeat 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_crossfire_minimap_viewport.py'
```
