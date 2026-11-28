# Original World Map and Detail Map pointer locations

The original starts the seeded 40×80 flat-arid Gaian/Citizen
[opening fixture](reference-profile-contract.md). At the first-city map,
the recorder clicks two positions in the lower World Map and presses C
after each click. It then chooses Detail Map and clicks the same viewport
point as the first World Map input. Finally it restores World Map.
Two independent Alien Crossfire 2.0 runs under Wine 11.20 agree at all
eight checkpoints. The observed state of the seven factions, bases and
units stays fixed.

Both native lower-map surfaces occupy [780, 599, 1019, 718]. The visible
surface is checked against its own registered native identity. The
measured World Map rectangle follows the longest white top stroke and its
left side. This preserves the frame location if a tooltip covers its
lower right. The Detail Map uses its actual grid-line paint. Coordinates
use top-left viewport pixels with exclusive right and bottom edges.
The viewport is 1024 × 768.

| Checkpoint | Actual pointer input | Native camera target | Painted frame or grid |
| --- | --- | --- | --- |
| Initial World Map | — | (19, 67) | [827, 679, 965, 716] |
| World Map north | (895, 650) | (19, 35) | [827, 631, 965, 670] |
| C | — | (19, 67) | [827, 679, 965, 716] |
| World Map east | (935, 696) | (25, 65) | [863, 676, 1001, 715] |
| C | — | (19, 67) | [827, 679, 965, 716] |
| Detail Map | (984, 742) | (19, 67) | [780, 599, 1019, 718] |
| Detail Map click | (895, 650) | (19, 67) | [780, 599, 1019, 718] |
| World Map restored | (922, 742) | (19, 67) | [827, 679, 965, 716] |

The native zoom and tile pitch stay constant. Gaia's Landing remains
at (19, 67). Its label is absent from the sampled main viewport after
the north click. After the east click, the label moves from
[488, 331, 569, 342] to [200, 379, 281, 390]. C restores the tracked
camera fields, painted frame, and label each time.

This capture covers two World Map points and one Detail Map point on
one map. Wrapped frame strokes, additional map sizes, drag navigation,
overlays, and animation timing remain open. Raw frames stay private.

[Cases](cases/minimap-pick-locations.json) ·
[Original observations](observations/smacx-gog-2.0-minimap-pick-locations.json)

## Re-record

Use the [original capture dependencies](reference-profile-contract.md).
Set SMAC_UI_WINDOWS_PYTHON_ROOT to the Windows helper directory.

```sh
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/state_trace/cases/minimap-pick-locations.json \
  --command 'python3 tools/behavior-tests/state_trace/minimap_pick_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-minimap-raw' \
  --output /tmp/smac-minimap-pick.json --timeout 260 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_minimap_pick_reference.py
```
