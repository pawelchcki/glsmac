# Original pointer picking and map locations

Two independent Alien Crossfire 2.0 runs under Wine 11.20 agree on seven
checkpoints on the 40×80 seeded flat-arid map. The player starts at the
first Gaian base at Citizen difficulty. The recorder clicks two empty tiles
using their 1024 × 768 viewport coordinates. It presses Backspace and C after
each click. The native camera identifies the tile picked by each click.
The same original base label is measured once the new camera settles.

| Action | Input pixel | Camera target | Painted base-name bounds |
| --- | --- | --- | --- |
| First city | — | (19, 67) | `[488,331,569,342]` |
| Click east | (624, 312) | (21, 67) | `[392,331,473,342]` |
| Backspace | — | (21, 67) | `[392,331,473,342]` |
| C | — | (19, 67) | `[488,331,569,342]` |
| Click northeast | (576, 289) | (20, 66) | `[440,355,521,366]` |
| Backspace | — | (20, 66) | `[440,355,521,366]` |
| C | — | (19, 67) | `[488,331,569,342]` |

The sampled viewport rectangles have a top-left origin and exclusive right
and bottom edges. The native tile pitch stays 96 × 48 and the zoom stays
zero. The first Backspace changes native map mode from 1 to 0 without
moving the camera or changing the retained unit runtime ID. C then restores
the camera for the previous cursor location. All observed world fields for
seven factions, seven bases, and seven units stay fixed. The original base
stays at (19, 67) throughout. The painted label follows the viewport by
96 pixels left after the east click and 48 pixels left and 24 down after
the northeast click.

This case measures two empty-tile clicks and the previous-cursor sequence.
Edge pixels between tiles, occupied destinations, different zoom levels,
map wrapping, cursor glyphs and animation timing remain open. Raw original
screenshots stay private.

[Cases](cases/map-pick-locations.json) ·
[Original observations](observations/smacx-gog-2.0-map-pick-locations.json)

## Re-record

Use the original installation, Wine/Xvfb, Pillow, English Tesseract data and
Windows Python helper from the [opening profile](reference-profile-contract.md).
Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory.

```sh
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/state_trace/cases/map-pick-locations.json \
  --command 'python3 tools/behavior-tests/state_trace/map_pick_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-map-pick-raw' \
  --output /tmp/smac-map-pick-locations.json --timeout 270 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_map_pick_reference.py
```
