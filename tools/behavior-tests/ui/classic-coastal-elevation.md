# Classic Scenario Editor coastal elevation and removal

Two fresh original Classic runs match 22 checkpoints after the eight frozen [Conquer launch checkpoints](classic-conquer-capture.md). They use the shipped Conquer scenario and the original Edit Map controls to raise and then lower an empty ocean shelf tile at (24,14). Both original actions run after the declared Classic CRT and game seeds are set to 1. The recorder checks that setting the seeds preserves the observed actors and terrain. The editor inputs do the terrain editing.

[Declared case](cases/classic-coastal-elevation.json) · [Original recorder](classic_coastal_elevation_original.py) · [Paired evidence](observations/smac-gog-classic-coastal-elevation.json) · [Asset-free tests](../test_classic_coastal_elevation.py)

## Observed edit

The original Edit Map cascade shows Place Elevations, Place at Cursor and Remove at Cursor. The original toolbar displays Elevations and brush size zero. The test reads every one of the 1,152 valid native map cells for the same four terrain fields at each checkpoint. It records every change in those fields and the selected tile plus eight immediate neighbors, with coordinates and tile record offsets.

| Scope | Before | After Place at Cursor | After Remove at Cursor |
| --- | --- | --- | --- |
| Target (24,14) | Ocean Shelf, 750 m depth, band 2, contour 45 | Flat & Moist, 50 m elevation, band 3, contour 61 | Ocean Shelf, 950 m depth, band 2, contour 41 |
| East (26,14) | Flat & Moist, 576 m elevation, Xenofungus | Flat & Arid, 576 m elevation, Xenofungus | Flat & Moist, 576 m elevation, Xenofungus |
| North (24,12) | Rolling & Moist, 416 m elevation | Same readback | Same native fields |
| West (22,14) | Ocean Shelf, 626 m depth | Same readback | Same native fields |

The target switches from native region 65 to 1 and back to 65. Raising changes its own terrain and the east neighbor's rainfall field. Removing restores the east neighbor and leaves the target at a different shelf depth. None of the four measured fields changes on any other tile.

The original renders the changed terrain before updating the selected tile's HUD. Moving the cursor to the neighboring tile and back refreshes the original shelf or elevation text. The recorder measures the coastal map paint relative to the visible Virgin Soil caption, following the camera when the cursor moves. It also measures the tile coordinates, thumbnail, data glyphs, and the original tool and menu controls. All six bases, nine units and seven player slots match their observed actor fields at every checkpoint, including the Gaian Rover on the altered east neighbor.

Private unseeded trials produced raised contours 60, 61, and 72 at the same tile, with the same changed-cell footprint and rainfall transitions. The first exploratory removal gave 900 m depth, whereas the declared seeded removal gives 950 m. The paired route fixes the random inputs for an exact numeric comparison. This route covers the declared position and the original single-square tool. Different terrain bands and brush sizes, Undo and Redo, persistence, later turns, and terrain fields outside the recorded census remain separate behaviors. Raw screenshots and exploratory traces stay private.

## Reproduce

Use the pinned original assets, Wine, Tesseract, and the Windows Python runtime configured by `SMAC_UI_WINDOWS_PYTHON_ROOT` for the seed helper.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-coastal-elevation.json \
  --command 'python3 tools/behavior-tests/ui/classic_coastal_elevation_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-coastal-elevation-raw' \
  --output /tmp/smac-gog-classic-coastal-elevation.json --timeout 420 --repeat 2 --jobs 2

PYTHONPATH=tools/behavior-tests python3 -m unittest test_classic_coastal_elevation
```
