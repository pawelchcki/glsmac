# Original Workshop Reactor and Special Ability picker locations

The original GOG Alien Crossfire 2.0 game uses the stock Gaian/Citizen
first-city fixture with seed 1, a flat arid 40 × 80 map, and starting
Ecology. The [recording](observations/smacx-gog-2.0-design-workshop-special-locations.json)
follows real pointer and keyboard controls in all three surfaces.

| Surface | Visible content and response |
| --- | --- |
| Reactor | Four framed cells appear in one row. Fission Plant is selected and displays `Power 1`. The other three cells have silhouettes and no visible names. Hovering the second cell moves the bright border, and clicking it closes the picker and leaves the original draft on Fission Plant. |
| Special Ability 1 | `SELECT SPECIAL ABILITY` shows a single selected `No special ability` row, with OK and Cancel. Cancel and then OK are exercised on separate openings. Accepting the row keeps the native ability flags at zero. |
| Special Ability 2 | `CHIEF ENGINEER` explains that two special abilities require Neural Grafting. This opens a warning with an illustration, two text lines, and OK. Escape and OK both return to the Workshop. |

Reopening each surface restores its initial measured elements, including
the Reactor highlight and the selected ability row. Selecting Fission Plant closes the Reactor picker with
reactor ID 1. The observer verifies the same draft contents, active prototype table and
seven-faction world projection at each comparable checkpoint.

The 18 checkpoints contain 86 measured elements in each run. Coordinates
are unscaled 1024 × 768 viewport pixels from the upper left, with exclusive
right and bottom edges. The Reactor frame is `[239,168,784,546]`. Chrome
overlaps its lower exterior while all four cell strokes are visible.
The ability picker outline is `[199,334,825,435]`. Its selected row fill
is `[211,374,811,390]`. The warning outline is `[170,285,854,484]`.
Its illustration, title and each body line have separate measured extents.
Bounds use visible strokes, palette-masked glyphs and fill, or illustration
pixels. Original screenshots remain in the private capture directories.

The trace covers one stock draft and includes the silhouettes of Reactor
cells three and four. Their click response, additional researched abilities,
a second ability after Neural Grafting, keyboard navigation, hidden hit
targets, and other resolutions remain open.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests \
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-special-locations.json \
  --command 'python3 -m ui.workshop_special_locations_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-workshop-special-location-raw' \
  --output /tmp/smac-workshop-special-location-observations.json --timeout 320 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_special_locations.py'
```
