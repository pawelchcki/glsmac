# Original first-city map HUD locations

The [recording](observations/smacx-gog-2.0-map-hud-locations.json) opens the
original turn-one map as the Gaians at Citizen difficulty on the 40 × 80
flat arid reference map with seed 1. The first checkpoint has a ready Scout
Patrol. The second uses the original Hold key to give the Scout its order.

The two checkpoints contain 36 and 38 element measurements in each of two
fresh runs. Measurements use the unscaled 1024 × 768 viewport with an
upper-left origin. The right and bottom edges of
`[left, top, right, bottom]` are exclusive.

| Element | Bounds |
| --- | --- |
| Unit pane | `[8,571,136,759]` |
| Tile pane | `[140,571,241,700]` |
| Tile occupants | `[139,703,764,759]` |
| Central status frame | `[266,581,759,679]` |
| Left and right information panes | `[269,584,495,676]` and `[498,584,724,676]` |
| Campaign status | `[785,725,901,757]` |
| Menu and Commlink faces | `[11,531,117,545]` and `[908,533,1014,547]` |
| Turn Complete outline | `[783,572,1016,595]` |
| Minimap viewport | `[827,679,965,716]` |
| Globe and map display icon controls | `[904,725,958,757]` and `[960,726,1014,757]` |

The recorder uses continuous painted frame strokes, connected button
faces, terrain pixels, and glyph pixels. It reads the visible unit name,
combat statistics, morale, support, moves, order, terrain, elevation,
coordinates, year, and energy. Native reads provide the active unit
selection, unit order, energy total, and a snapshot of all seven players.

Hold clears the native active selection, from Scout runtime ID 0 to no
active unit. The Scout pane and stack card stay in place. The order glyphs
change from `NO ORDERS` to `HOLD`, and the Scout flags gain matching
painted `H` glyphs at `[26,585,32,594]` and `[223,716,229,725]`. Both
glyph bounds come from an image difference against the ready checkpoint.
The observed world changes only in that Scout’s order.

The recording covers one HUD layout, one Scout, and one order transition.
Contextual messages and their reveal timing, alternative terrain and
selections, activation of the measured HUD buttons, invisible hitboxes, and other
viewport sizes remain open. Raw original screenshots stay in the private
capture directory.

## Re-record

Use the original assets and the Wine and Windows Python helpers for the
[reference startup case](../state_trace/ai-opening-contract.md).

```sh
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/map-hud-locations.json \
  --command 'python3 tools/behavior-tests/ui/map_hud_locations_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-map-hud-location-raw' \
  --output /tmp/smac-map-hud-location-observations.json --timeout 300 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_map_hud_locations.py'
```
