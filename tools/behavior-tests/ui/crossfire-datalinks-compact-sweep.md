# Original Alien Crossfire Datalinks category sweep at 800×600

The pinned original opens Datalinks through Menu and Headquarters on a
physical 800×600 display, clicks all sixteen category buttons and closes
through Exit. Two fresh original sessions agree at nineteen checkpoints.
The recorder checks all seven players and every starting base and unit
against the seeded MY2101 world at each checkpoint.
[Declared case](cases/crossfire-datalinks-compact-sweep.json) ·
[Original observations](observations/smacx-gog-2.0-crossfire-datalinks-compact-sweep.json)

Each active step measures all category faces and glyphs, the selected
button, library and article panes, list highlights and glyph bands, both
headings, article and quote glyph bands, and Back and Exit. Native
Datalinks state ties the selected category to its article ID, history,
current list top, row capacity and list count. The original uses twenty
visible row slots in this viewport. All sixteen sampled destination titles
agree with the original 1024×768 sweep. The four-entry Reactor Types list
retains that capacity with no visible scrollbar. Native scrollbar state
determines whether to measure the original arrows and thumb.

Native window entries retain their registered relationship, visibility,
local rectangle and propagated registry rectangle. An original registered
child with an unresolved role retains its parent and index. Measured paint
uses the 800×600 viewport's top-left origin and exclusive right and bottom
edges. The index contains 1,134 viewport rectangles, 336 local rectangles,
336 native registry projections and fourteen actor points. The separate
scrolling and history route measures two Tech Advances
articles and their linked cards. Other item activation and timing are
outside this category sweep.
[1024×768 category sweep](datalinks-category-sweep.md) ·
[800×600 article history](crossfire-datalinks-viewport.md)

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture),
including `SMAC_UI_WINDOWS_PYTHON_ROOT`.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-datalinks-compact-sweep.json \
  --command 'python3 -m ui.crossfire_datalinks_compact_sweep_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-compact-datalinks-sweep' \
  --output /tmp/smac-compact-datalinks-sweep.json --timeout 600 --repeat 2 --jobs 1
python3 -m unittest discover -s tools/behavior-tests -p 'test_crossfire_datalinks_compact_sweep.py'
```
