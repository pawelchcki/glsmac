# Original Datalinks locations and history

The original starts the seeded Gaian/Citizen
[opening fixture](../state_trace/ai-opening-contract.md). It opens Datalinks
through Menu and HQ. Tech Advances opens Adaptive Doctrine, and clicking
the second list row opens Adaptive Economics. The first Back restores
Adaptive Doctrine. The second Back restores Zone of Control and moves the
list to Basic Concepts with that article selected. Exit restores the map.
Two independent Alien Crossfire 2.0 runs under Wine 11.20 agree at seven
checkpoints. The observed world of all seven factions stays fixed.

Every open view records all 16 painted category buttons and their labels,
the selected category, Back and Exit, both panes, both scrollbar arrows
and the thumb. The list records visible glyph lines, including partially
visible lines, and the painted selection where present. The article
records the title and glyph groups in the text or research diagram.
Research diagrams additionally record the central card, left and right
controls and their glyphs, connector paint, and visible quotation lines.
Article and quotation prose is represented by locations.

| View | Selected list row | Scrollbar thumb |
| --- | --- | --- |
| All Categories, Zone of Control | none | [320, 84, 338, 102] |
| Tech Advances, Adaptive Doctrine | [145, 63, 319, 78] | [320, 84, 338, 102] |
| Tech Advances, Adaptive Economics | [145, 78, 319, 94] | [320, 84, 338, 102] |
| Basic Concepts, Zone of Control | [145, 462, 319, 478] | [320, 266, 338, 284] |

The Adaptive Doctrine card paint lies in [528, 130, 704, 304].
Adaptive Economics uses [528, 120, 704, 314]. Their two left links and one
right link occupy the same measured button locations. The first Back
restores all observed Adaptive Doctrine elements. The final Zone of
Control article matches the initial body while its left list differs.

The 1024 × 768 viewport rectangles use a top-left origin and exclude
right and bottom edges. This scope covers one category and article history
path. Other categories, link activation, scroll timing and hidden hitboxes
remain open. Raw screenshots stay private.

[Cases](cases/datalinks-locations.json) ·
[Original observations](observations/smacx-gog-2.0-datalinks-locations.json)

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).
Set SMAC_UI_WINDOWS_PYTHON_ROOT to the Windows helper directory.

```sh
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/datalinks-locations.json \
  --command 'python3 tools/behavior-tests/ui/datalinks_locations_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-datalinks-raw' \
  --output /tmp/smac-datalinks-locations.json --timeout 275 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_datalinks_locations.py
```
