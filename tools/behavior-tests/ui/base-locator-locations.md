# Original Base Locator geometry and navigation

The [original route](cases/base-locator-locations.json) begins in the verified
seed 1 Gaian opening. A click inside the World Map recenters at `(29,57)`
and pulls Gaia's Landing outside the measured main viewport. Ctrl+B opens
Select Base to Find.

The dialog lists Gaia's Landing and a displayed Distance of 0 under the
pan. Its Sort: Size control adds Size: 1 to the row. Sort: Dist and Sort:
Name each return to the shorter row. The sorted row stays selected and
its camera stays at `(29,57)`. These observations establish the one-entry
behavior. The distance computation and multi-base ordering remain open.

Zoom recenters at the original base `(19,67)` and opens its city window.
Closing the city leaves the map centered on Gaia's Landing. After another
pan, the Locator's Cancel closes without moving the camera. OK on the same
row recenters the map and restores the original capital label. The native
camera's pitch, the year, and the observed states of the seven bases, units
and players stay fixed through the route.

The [record](observations/smacx-gog-2.0-base-locator-locations.json) stores 13
checkpoints in two matching fresh original runs. It measures the dialog's
title and frame section, all six controls, row and value glyphs, the map's
native minimap bounds and the painted city label. On the Zoom transition it
records the original first-city painted controls and registered native city
widgets. Coordinates are half-open 1024×768 viewport rectangles. All visible
surface and engine camera states are guarded independently. The case covers
a single owned city, one zoom pitch, ordinary sorting requests and two closes.

From the repository root with the [original capture environment](../README.md#capture-or-compare-with-the-original), run the recording command below.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/base-locator-locations.json \
  --command 'python3 tools/behavior-tests/ui/base_locator_locations_original.py --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/smac-original-locator' \
  --output /tmp/smacx-gog-2.0-base-locator-locations.json \
  --timeout 385 --repeat 2 --jobs 2
```

From `tools/behavior-tests`, `python3 -m unittest test_base_locator_locations`
checks the frozen evidence without original assets.
