# Original native world locations

This case records the original GOG Alien Crossfire 2.0 seeded
Gaians/Citizen game on the 40×80 flat-arid fixture. It snapshots the first city,
holds the ready human unit through the original controls, and advances one
normal turn with Turn Complete. Two independent original runs agree at the
three checkpoints. The same observed entity positions also agree with the
earlier [AI opening record](ai-opening-contract.md).

## Tile addresses and coordinates

The original reports width 40 in staggered horizontal coordinate units,
height 80 rows, half-width 20, and 1,600 native tile records. The recorder
reads every record through the original map array pointer, in row-major
order at a stride of 44 bytes. It also checks that the array pointer is still
current when the read ends. Each checkpoint must settle twice with identical
tile and entity observations.

Every exported row starts with relative byte offset, x and y. If `p` is the
original pointer and `i` the zero-based tile index, the native record starts
at `p + 44*i`. The export identifies it by `44*i`. To decode a native tile
offset, divide by 44 to get `i`, then divide `i` by 20. The quotient is y and
the remainder is the row column. The x coordinate is twice that column plus
`y % 2`. A valid x/y pair goes back to offset `44 * (20*y + x//2)`.
The complete mapping spans offsets 0 through 70,356 and excludes coordinates
of the opposite parity on each row. Absolute process pointers stay private.

Each tile row also contains observed climate and contour values, region ID,
visibility mask, signed territory owner slot, the native occupancy slot,
and the original item and landmark flag fields. The attached entity position
comes from the separate native base or vehicle record. The native occupancy
slot and item flags are kept as their own observations. Flagged tiles are
cross-checked against the independently observed base and vehicle coordinates.

## All-player locations

Each checkpoint includes every playable faction, every native base and unit
in this fixture, their owner and address offset, and the offsets attributed
to each faction by the native tile territory field. A faction has a location
collection through those attachments. Both occupancy flag checks agree at
all seven base and all seven unit positions at every checkpoint, with no
omitted or excess flagged tiles.

| Faction | Base and initial unit tile | Unit tile in MY2102 |
| --- | --- | --- |
| Gaians | (19, 67) | (19, 67) |
| Hive | (1, 3) | (3, 3) |
| University | (12, 8) | (14, 8) |
| Morgan | (37, 53) | (39, 53) |
| Spartans | (32, 20) | (35, 19) |
| Believers | (9, 13) | (11, 13) |
| Peacekeepers | (14, 60) | (16, 60) |

The Hold leaves the 1,600 captured tile rows unchanged. The next turn changes
23 distinct tile rows across visibility, occupancy slot and item flags.
Every opponent unit moves. The human unit, bases and native territory
assignments keep their locations.

This scope covers one synthetic map and stable native record positions.
Viewport pixels, widget bounds, visibility on the rendered screen, motion
between checkpoints and other object kinds remain outside it. Town buildings,
enhancements and landmarks are not independently enumerated as objects.
Other map sizes, units born or removed during the scenario, and alternate
map topology require separate fixtures.

[Cases](cases/world-locations.json) ·
[Original observations](observations/smacx-gog-2.0-world-locations.json)

## Re-record

Use the original installation, Wine/Xvfb, Pillow, English Tesseract data and
Windows Python helper from the [opening profile](reference-profile-contract.md).
Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory.

```sh
python3 tools/behavior-tests/state_trace/run.py record \
  --cases tools/behavior-tests/state_trace/cases/world-locations.json \
  --reference-command 'python3 tools/behavior-tests/state_trace/world_locations_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-world-locations-raw' \
  --output /tmp/smac-world-locations.json --timeout 235
python3 -m unittest discover -s tools/behavior-tests -p test_world_locations_reference.py
```
