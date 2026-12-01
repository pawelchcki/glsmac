# Original Alien Crossfire Datalinks at 800×600

Two fresh original Alien Crossfire sessions on physically small private
Xvfb screens reproduce eight checkpoints at 800×600. The game selects
Video Mode 800, and the screen reports 800×600 as both its current and
maximum dimensions. The original creates the same seeded Gaian/Citizen
MY2101 world as the 1024×768 Datalinks fixture. Read-only checks of all seven
players, bases and units match that world at every checkpoint. The startup
uses the original tutorial Close control on the small screen.
[800×600 startup](crossfire-menu-viewport.md) ·
[Declared case](cases/crossfire-datalinks-viewport.json) ·
[Original record](observations/smacx-gog-2.0-crossfire-datalinks-viewport.json)

## Observed route

Menu → HQ → Datalinks opens All Categories on Zone of Control. Selecting
Tech Advances opens Adaptive Doctrine. One click on the down arrow moves the
list top from row 0 to 1 and moves the thumb down two pixels. The article
stays open while its selected row leaves the visible list. Clicking the
up arrow restores both. Selecting the second row opens Adaptive Economics.
Back restores Adaptive Doctrine, and Exit restores the map controls.

All 16 category labels, their order and their selection agree with the
equivalent measured states at 1024×768. The library displays 20 rows in this
800×600 route and 26 in the earlier recording. The original list reports
counts of 382 for All Categories and 86 for Tech Advances here. The prior
1024×768 original reports 389 and 91, respectively. These are recorded native
list values for the two fixtures. The 1024×768 fixture sets Pause at End and
disables tutorials before opening Datalinks. The 800×600 fixture keeps those
preferences at startup defaults. The cause of the item-count difference
remains open.
[1024×768 category and history](datalinks-locations.md) ·
[1024×768 diagrams and scroll](datalinks-crossrefs.md)

| Measured element | 800×600 | 1024×768 |
| --- | --- | --- |
| Library pane | `[27,4,233,326]` | `[139,34,345,494]` |
| Article pane | `[236,4,773,326]` | `[348,34,885,494]` |
| Library up arrow | `[209,36,225,50]` | `[321,66,337,80]` |
| Library down arrow | `[209,302,225,315]` | `[321,470,337,483]` |
| Initially visible thumb | `[208,54,226,72]` | `[320,84,338,102]` |
| Back | `[152,334,398,354]` | `[264,502,510,522]` |
| Exit | `[402,334,648,354]` | `[514,502,760,522]` |

Rectangles report observed paint in the original unscaled viewport, with a
top-left origin and exclusive right and bottom edges. The record measures
both panes, category controls and glyphs, every visible list row, selected
highlight, scrollbar controls, footer, article headings, body and quote
glyph bands, diagram cards, connectors and linked button paint. The clipped
right-hand link preserves its readable label prefix and glyph bounds. Across
the eight checkpoints, there are 635 indexed viewport rectangles.
Cross-reference activation, other categories, timing and hidden controls
remain outside this route. Raw screenshots and the private original seed
input receipt remain private.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture),
including `SMAC_UI_WINDOWS_PYTHON_ROOT`, pinned Wine 11.20, Xvfb and xrandr.
The recorder adapts only the existing PRNG fixture helper's private client-size
guard to 800×600. Both original seed values are read back before confirming
the Gaian leader name.

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-datalinks-viewport.json \
  --command 'python3 tools/behavior-tests/ui/crossfire_datalinks_viewport_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-datalinks-800' \
  --output /tmp/smac-datalinks-800.json --timeout 420 --jobs 1 --repeat 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_crossfire_datalinks_viewport.py'
```
