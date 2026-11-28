# Original multiplayer setup screen locations

The [location case](cases/multiplayer-locations.json) repeats the original
[setup controls](multiplayer-setup-trace.md) with spatial observation on every
checkpoint. Two independent executions of the same original binary produced
identical [location evidence](observations/smacx-gog-2.0-multiplayer-locations.json).
The ten checkpoints contain a total of 79 element locations.

Coordinates use the original 1024 × 768 captured viewport with origin at the
top left. A rectangle is `[left, top, right, bottom]`, with exclusive right
and bottom edges. Each element has a checkpoint-local ID, role, label, and
measurement source. Modal children point to their window and selectable
rows include the observed highlight state.

The recorder measures the painted outlines of the transport and Host or Join
windows, the fills of their controls, and the glyph bounds of their titles and
prompts. In the main and Hotseat menus it measures each displayed label,
including the Hotseat caption. The transport window occupies
`[261, 284, 763, 484]`. Its two buttons have distinct bounds, and the same
painted option rectangles persist when the highlight moves to Hotseat.
Sliding-menu plaque boundaries, backdrop artwork, clipped elements, and native
hitboxes remain open.

## Re-record

Use the same reference runtime and assets as the [setup
case](multiplayer-setup-trace.md).

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/multiplayer-locations.json \
  --command 'python3 tools/behavior-tests/ui/multiplayer_locations_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-multiplayer-locations' \
  --output /tmp/smac-multiplayer-locations.json --timeout 190
python3 -m unittest discover -s tools/behavior-tests -p 'test_multiplayer_locations_reference.py'
```
