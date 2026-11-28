# Original Map and Base Grid locations

The [original case](cases/map-grid-locations.json) opens the Map cascade and
measures both grid rows and their shortcut glyphs. It closes the menu and uses
Ctrl+G and Ctrl+Shift+G to visit the regular grid alone, both grids, the base
grid alone, and a return to the initial appearance. All seven factions, units,
bases and the native camera stay in their original MY2101 positions.

The [record](observations/smacx-gog-2.0-map-grid-locations.json) contains seven
checkpoints from two matching fresh runs of GOG Alien Crossfire 2.0. Pixels
use the original 1024×768 viewport. The measured map region extends through
row 509, before the lower HUD. The selected Scout blinks in an independently
observed 32×52 rectangle. Its rectangle is declared and omitted throughout.
The remaining viewport is compared with stable baseline paint. Every changed
pixel and every changed pure-red pixel is recorded as a row-wise half-open
horizontal span. No gameplay texture or screenshot is included.

| Mode | Changed pixels | Pure red among changed pixels | Measured change bounds |
| --- | ---: | ---: | --- |
| Regular grid | 1,820 | 0 | `[338,216,720,384]` |
| Both grids | 1,820 | 477 | `[338,216,720,384]` |
| Base grid | 473 | 473 | `[338,216,720,336]` |
| Both off again | 0 | 0 | None |

The result covers this camera, visibility and city context. Geometry under
the Scout and under menus, other zoom levels and elevation and owner
variants are still open.

Run from the repository root using the [original capture environment](../README.md#capture-or-compare-with-the-original).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/map-grid-locations.json \
  --command 'python3 tools/behavior-tests/ui/map_grid_locations_original.py --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/smac-original-map-grid' \
  --output /tmp/smacx-gog-2.0-map-grid-locations.json \
  --timeout 360 --repeat 2 --jobs 2
```

From `tools/behavior-tests`, use `python3 -m unittest test_map_grid_locations`
for the asset-free trace checks.
