# Original painted map anchors

The original GOG Alien Crossfire 2.0 starts as the Gaians on the seeded
40×80 flat-arid map at Citizen difficulty. The recorder reads the first-city
map and then sends keypad Right to the original window. Both checkpoints
stay in Mission Year 2101. Two independent Wine runs agree on the native
state and the painted measurements.

At each checkpoint, the recorder reads the native player, base and unit
records for all seven playable factions. It checks that the observed Gaian
base and unit occupy tiles revealed to the Gaians and that the other
factions' base and unit tiles lie outside that revealed area. It links the
single Gaian base and selected Scout Patrol to their stable entity IDs,
native x/y coordinates and byte offsets in the [native tile grid](world-locations.md).

The recorder reads the actual 1024×768 Xvfb image. In the bounded map viewport,
it measures the green pixels of the base name within rows 329–341 and
verifies that at least two of three OCR scales agree with the original base record's
name. It measures the white pixels of the selected Scout's highlight within
the top 510 rows. Each checkpoint must produce the same native fields and
measured bounds in two consecutive observations.

| Painted element | Before keypad Right | After keypad Right |
| --- | --- | --- |
| Gaia's Landing name | Tile (19, 67), offset 59,356, bounds [488, 331, 569, 342] | Tile (19, 67), offset 59,356, bounds [488, 331, 569, 342] |
| Selected Scout highlight | Tile (19, 67), offset 59,356, bounds [519, 273, 532, 300] | Tile (21, 67), offset 59,400, bounds [615, 273, 628, 291] |

Bounds use viewport pixels with a top-left origin and exclusive right and
bottom edges. The original native camera fields give the same target tile
(19, 67), top-left tile (8, 54), pixel origin (0, 0) and tile pitch
(96, 48) at each checkpoint. One staggered-grid east step shifts the
Scout highlight's left edge by the observed 96-pixel pitch. Its top edge
stays fixed while its lower extent changes. All seven native base locations
and six opponent unit locations stay fixed.

This scope covers glyphs for one base name and highlight pixels on one
selected Scout. The full painted sprite, base model, labels and sprites for
other factions, motion between captures, map picking and the projection for
other tile directions, camera positions and zoom levels remain open.
Original screenshots and source assets stay in the private capture
directory.

[Cases](cases/rendered-world-anchors.json) ·
[Original observations](observations/smacx-gog-2.0-rendered-world-anchors.json)

## Re-record

Use the original installation, Wine/Xvfb, Pillow, English Tesseract data and
Windows Python helper from the [opening profile](reference-profile-contract.md).
Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory.

```sh
python3 tools/behavior-tests/state_trace/run.py record \
  --cases tools/behavior-tests/state_trace/cases/rendered-world-anchors.json \
  --reference-command 'python3 tools/behavior-tests/state_trace/rendered_world_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-rendered-world-anchors-raw' \
  --output /tmp/smac-rendered-world-anchors.json --timeout 235
python3 -m unittest discover -s tools/behavior-tests -p test_rendered_world_reference.py
```
