# Original fixed-zoom map pan and recenter

This case starts the original GOG Alien Crossfire 2.0 as the Gaians at
Citizen difficulty on the seeded 40×80 flat-arid map. At the first-city
map, it moves the pointer to the right screen edge at (1023, 230). The
original's edge-scroll behavior moves the camera east. On the first
change to the native camera target, the recorder moves the pointer away
from the edge to (700, 620) and waits for the camera and painted
measurements to settle. The last input is the original Map menu's
C shortcut, which centers the view on the selected cell. Two
independent Wine 11.20 runs agree at all three checkpoints.

The recorder reads the original camera fields and the world state of all
seven playing factions, including seven bases and seven units. All
observed world fields stay fixed. The measured base and Scout both
remain on native tile (19, 67), offset 59,356, in MY2101. The camera stays
at zoom factor 0 with tile pitch (96, 48) and pixel origin (0, 0).

| Checkpoint | Camera target tile | Top-left tile | Base-name bounds | Scout highlight bounds |
| --- | --- | --- | --- | --- |
| First city | (19, 67) | (8, 54) | [488, 331, 569, 342] | [519, 273, 532, 300] |
| Right edge and park | (23, 67) | (12, 54) | [296, 331, 377, 342] | [327, 273, 340, 300] |
| C | (19, 67) | (8, 54) | [488, 331, 569, 342] | [519, 273, 532, 300] |

The pan displaces both painted bounds 192 pixels left, two horizontal
tile pitches. The top edges, heights and widths are unchanged. C
restores both rectangles and every sampled camera field. The observed
camera displacement describes the settled result of this input sequence
and the original's configuration in this fixture.

Bounds come from the actual 1024×768 viewport with top-left pixel origin
and exclusive right and bottom edges. The
[zoom recorder's screen measurements](map-zoom-locations.md) associate
the uniquely recognized city-name line and the selected Scout's visible
white highlight with their native records. A checkpoint requires two
matching samples while the highlight is visible. Scroll speed, other
directions, edge preference toggling, cursor-history shortcuts, highlight
cadence and pane clipping remain open. Raw frames stay private.

[Cases](cases/map-pan-locations.json) ·
[Original observations](observations/smacx-gog-2.0-map-pan-locations.json)

## Re-record

Use the original installation, Wine/Xvfb, Pillow, English Tesseract data and
Windows Python helper from the [opening profile](reference-profile-contract.md).
Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory.

```sh
python3 tools/behavior-tests/state_trace/run.py record \
  --cases tools/behavior-tests/state_trace/cases/map-pan-locations.json \
  --reference-command 'python3 tools/behavior-tests/state_trace/map_pan_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-map-pan-locations-raw' \
  --output /tmp/smac-map-pan-locations.json --timeout 235
python3 -m unittest discover -s tools/behavior-tests -p test_map_pan_reference.py
```
