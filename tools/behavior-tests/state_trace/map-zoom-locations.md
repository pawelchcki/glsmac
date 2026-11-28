# Original map zoom and painted locations

This case starts the original GOG Alien Crossfire 2.0 as the Gaians at
Citizen difficulty on the seeded 40×80 flat-arid map. It opens the first-city
map and sends the original Map menu shortcuts in sequence. Z zooms in.
The first X returns to the initial zoom. The second X zooms out below the
initial level. Two independent Wine 11.20 runs agree at all four checkpoints.

The recorder reads the native camera and the state of all seven playing
factions, including seven bases and seven units. All observed world fields
and local entity coordinates remain fixed during the zoom changes. Every
painted label or highlight is joined to its native entity ID and tile byte
offset. Gaia's Landing and the selected Scout Patrol both occupy tile
(19, 67), offset 59,356, throughout.

It measures the original 1024×768 viewport. For the base label, it finds
each band of green glyph pixels in the map image and requires a unique
line whose OCR matches the native base name. For the selected Scout it
bounds the same white highlight as in the earlier
[painted anchor case](rendered-world-anchors.md). Both measurements use the
top 510 viewport rows. The recorder requires
two consecutive matching observations of the native state and painted
bounds at each checkpoint.

| Checkpoint | Native zoom | Tile pitch x/y | Top-left tile | Base-name bounds | Scout highlight bounds |
| --- | --- | --- | --- | --- | --- |
| First city | 0 | (96, 48) | (8, 54) | [488, 331, 569, 342] | [519, 273, 532, 300] |
| Z | 2 | (112, 56) | (8, 56) | [576, 330, 657, 341] | [603, 262, 618, 293] |
| First X | 0 | (96, 48) | (8, 54) | [488, 331, 569, 342] | [519, 273, 532, 300] |
| Second X | −2 | (88, 44) | (7, 53) | [488, 325, 569, 336] | [517, 271, 530, 295] |

The camera target stays at (19, 67). The native viewport pixel origin stays
at (0, 0). Pixel rectangles use a top-left origin and exclusive right and
bottom edges. Zooming in shifts the base label's left edge 88 pixels right
while the glyph bounds stay 81×11. The selected Scout's white highlight
changes from 13×27 to 15×31 pixels. The first X restores both bounds exactly.
The second X leaves the base label's left edge at its initial x and moves
the top edge six pixels up. The Scout highlight measures 13×24 at that zoom.

This scope covers one city name, one selected Scout highlight and the three
observed native zoom levels at one target tile. Panning, alternate zoom
shortcuts, other maps, zoom limits, full sprite geometry and intermediate
animation frames remain open. Raw frames stay private.

[Cases](cases/map-zoom-locations.json) ·
[Original observations](observations/smacx-gog-2.0-map-zoom-locations.json)

## Re-record

Use the original installation, Wine/Xvfb, Pillow, English Tesseract data and
Windows Python helper from the [opening profile](reference-profile-contract.md).
Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory.

```sh
python3 tools/behavior-tests/state_trace/run.py record \
  --cases tools/behavior-tests/state_trace/cases/map-zoom-locations.json \
  --reference-command 'python3 tools/behavior-tests/state_trace/map_zoom_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-map-zoom-locations-raw' \
  --output /tmp/smac-map-zoom-locations.json --timeout 235
python3 -m unittest discover -s tools/behavior-tests -p test_map_zoom_reference.py
```
