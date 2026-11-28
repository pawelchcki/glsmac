# Original Workshop Upgrade quote locations

This case follows the [recorded original upgrade setup](design-workshop-upgrade.md)
through authoring and producing Laser Infantry. It observes the quote on
first opening, reopening after default cancellation, and moving the
highlight to Confirm with Down.

Each checkpoint stores the visible elements in the unscaled 1024 × 768 game
viewport. Bounds are `[left, top, right, bottom]`, with an upper-left origin
and exclusive right and bottom edges. Parent IDs connect the panels, controls,
glyphs and selection highlight to the enclosing dialog.

The recorder parks the real cursor over an inert part of the viewport so a
tooltip cannot obscure the controls. It measures the outer shell from the
connected painted pixels that differ from the immediately preceding unoccluded
Workshop frame. The underlying Upgrade button's highlight is a separate
painted component. The remaining measurements use the drawn outline, frame, fill, highlight, or
glyph colors. Choice labels in the location record describe their observed
actions. The quote caption and message lines are read from the rendered dialog.

| Element | Bounds |
| --- | --- |
| Outer dialog shell | `[164,253,859,514]` |
| Inset dialog outline | `[171,260,852,509]` |
| Caption ink | `[428,273,592,283]` |
| Framed illustration | `[178,294,378,414]` |
| Message panel | `[383,294,846,363]` |
| Cancel option | `[183,427,838,447]` |
| Confirm option | `[183,449,838,469]` |
| OK control | `[183,479,838,499]` |

The [recording](observations/smacx-gog-2.0-workshop-upgrade-quote-locations.json)
contains the separate shell, panel and glyph measurements and all three
highlight states. It covers this quote at the declared resolution and source
profile. Tooltip, motion, offscreen content, hit-testing bounds, and other
Workshop modal variants remain outside the trace.

## Re-record

Use the same Wine, Windows Python helper and original assets as the
[stock case](design-workshop-trace.md).

```sh
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/workshop-upgrade-quote-locations.json \
  --command 'python3 tools/behavior-tests/ui/workshop_quote_locations_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-workshop-quote-location-raw' \
  --output /tmp/smac-workshop-quote-location-observations.json --timeout 360 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_quote_locations.py'
```
