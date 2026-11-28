# Classic original editor single-tile rockiness

The pinned classic original loads a declared, uniformly flat and arid 80×80
map through the original editor. The recorder opens Place Rocky Squares and
uses the original map pointer at `(527,296)`. The readback for the picked tile
changes from Flat & Arid to Rolling & Arid after Place at Cursor. The original
Undo and Redo menu commands both leave the measured tile reading Rolling in
this route. Remove at Cursor restores Flat & Arid. The displayed elevation
holds throughout each actual run.

The two original map exports independently verify the edit. The first has
exactly one changed rockiness field across 3,200 tile records. The changed
record has the same coordinates read from the original HUD. The second export
restores the original rockiness fields across the map. Complete file contents
and the other tile fields are outside this comparison.

The two fresh matched runs contain 37 checkpoints. The trace records the
original map selectors, the measured controls, all 25 tool cells and the tile
pane and condition glyphs in half-open 1024×768 viewport pixels. The selected
world coordinates and displayed elevation can vary with the original starting
map and camera. Each run keeps the absolute bounds and values in its private
capture directory and verifies exact agreement across the related inputs.
Other brushes, history conditions and terrain types remain open.

[Original case](cases/classic-map-rockiness.json) · [Original evidence](observations/smac-gog-classic-map-rockiness.json) · [Original map file contract](classic-map-file.md)

Run from the repository root with the declared original capture environment.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-map-rockiness.json \
  --command 'python3 tools/behavior-tests/ui/classic_map_rockiness_original.py --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/smac-original-classic-rockiness' \
  --output /tmp/smac-gog-classic-map-rockiness.json \
  --timeout 450 --repeat 2 --jobs 2
```

From `tools/behavior-tests`, run `python3 -m unittest test_classic_map_rockiness`
for asset-free recording checks.
