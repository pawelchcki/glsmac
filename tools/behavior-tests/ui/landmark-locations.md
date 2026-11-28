# Original map landmark naming, erasure and Save/Load

The original names an empty Gaian tile at `(21, 67)` **TRACE RIDGE**,
saves the game, erases the marker and restores it from that save. Two fresh
GOG Alien Crossfire 2.0 runs under Wine 11.20 match at 22 checkpoints.
[Case](cases/landmark-locations.json),
[original observations](observations/smacx-gog-2.0-landmark-locations.json).

The seeded first-city route stays in MY2101. Clicking `(624, 312)` with
the Scout active pans the camera to the east tile and leaves the native
cursor at `(19, 67)`. Pressing C centers the Scout again, then Backspace
enters View Map. The same click in View Map
places the native cursor at the east tile. The Scout and all other actors
retain their positions. The target belongs to the Gaians, is visible and
has no unit or base. [Original map-picking fixture](../state_trace/map-pick-locations.md).

| Original active element | Measured viewport bounds |
| --- | --- |
| Name Landmark command | [140, 341, 453, 361] |
| Erase Landmark command | [140, 361, 453, 381] |
| Name field frame | [178, 290, 844, 322] |
| Typed draft glyphs | [233, 298, 330, 310] |
| Name OK and Cancel | [181, 334, 508, 354] and [514, 334, 841, 354] |
| Erase No and Yes | [182, 320, 839, 340] and [182, 342, 839, 362] |
| Erase OK | [182, 372, 839, 392] |
| Painted landmark name | [488, 331, 570, 340] |

These are unscaled 1024×768 viewport coordinates with a top-left origin
and exclusive right and bottom edges. The title, field, row focus and
button faces come from original paint. The editable draft leaves the
native landmark table empty until OK creates slot zero. The native record
binds the exact text to the east tile at byte offset 59400.

Save writes the private file `TRACE.SAV`. The default No in the erase prompt
leaves the marker in place. Selecting Yes and acknowledging the prompt
removes the native record and its map glyphs. Opening Load leaves the
table empty. Selecting the previously written file restores the record by
the time the original Load Summary appears. Confirming that summary
restores the map with the landmark glyphs in the same rectangle.

The recorder tracks native cursor and camera independently. It guards all
seven factions, their bases, units, research, treasury and observed
relationship rows. The 1600-tile census stays fixed, including the
marked tile’s native flags. The name lives in the separate landmark
table. The private save is checked for continuity during the route. Screenshots and the
save remain private. Other marker names and lengths, occupied or foreign
tiles, erase without a marker, and cancellation during Load Summary remain
outside the recorded case.
[Recorder](landmark_locations_original.py), [evidence tests](../test_landmark_locations.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and load
the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/landmark-locations.json \
  --command 'python3 tools/behavior-tests/ui/landmark_locations_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-landmark-raw' \
  --output /tmp/smac-landmark-locations.json --timeout 380 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_landmark_locations.py
```
