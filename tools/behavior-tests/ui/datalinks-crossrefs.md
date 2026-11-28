# Original Datalinks technology diagram links and list scrolling

The original opens Planetary Datalinks from Menu and HQ in the seeded
Gaian/Citizen opening. Tech Advances opens Adaptive Doctrine. The original
right diagram link opens Advanced Military Algorithms, and the upper-left
link opens Polymorphic Software and scrolls the list to its selected row.
Back from either article restores Adaptive Doctrine.
[Case](cases/datalinks-crossrefs.json),
[recorded evidence](observations/smacx-gog-2.0-datalinks-crossrefs.json).

A click on the lower list arrow scrolls the first row out of view while the
Adaptive Doctrine diagram stays open. The upper arrow restores the list.
The hovered arrow stays highlighted until the pointer moves. Exit closes
the Datalinks and returns to the map. Two fresh GOG Alien
Crossfire 2.0 runs under Wine 11.20 agree at ten checkpoints.
[Starting fixture and original row-navigation trace](datalinks-locations.md).

| Original surface element | Measured viewport bounds | Observed input and response |
| --- | --- | --- |
| Adaptive Doctrine upper-left link | [359, 161, 509, 201] | (433, 180) opens Polymorphic Software |
| Adaptive Doctrine right link | [724, 189, 874, 229] | (799, 208) opens Advanced Military Algorithms |
| Back | [264, 502, 510, 522] | (385, 513) restores the previous article |
| List down arrow | [321, 470, 337, 483] idle, [321, 469, 337, 485] highlighted | (330, 478) scrolls the list while the diagram stays open |
| List up arrow | [321, 66, 337, 80] idle, [321, 66, 337, 81] highlighted | (330, 73) restores the prior list |
| Exit | [514, 502, 760, 522] | (634, 511) returns to the map |

The 1024×768 viewport bounds use a top-left origin and exclude the right
and bottom edges. The trace records the two main panes, all 16 labeled
category controls, selected category, visible list glyph bands and selected
row, scrollbar arrows and thumb, Back and Exit, article title and card,
diagram link faces and glyph lines, connector paint, and quote glyph
bands. Truncated link labels retain the readable prefix. The fixture parks
the pointer clear of the graph after each link click. Polymorphic Software
still paints a highlighted card outline at `[528, 144, 704, 290]`, the
upper-left link frame and their connecting route. That highlight is
captured alongside the rest of the diagram.

The native view records visibility, current category, article ID, Back
history, list top index and row counts. Tech Advances has 91 entries. The
Polymorphic Software link moves the top index from 0 to 34. A single click
on each list arrow moves it from 0 to 1 and back. The all-player check preserves
every observed unit, base, player, and directed relationship row throughout
MY 2101. Raw screenshots remain private. Other diagram targets, inline card
links, decorative art, audio, hitboxes, and scroll or hover timing remain open.
[Recorder](datalinks_crossrefs_original.py), [evidence tests](../test_datalinks_crossrefs.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and load
the original capture dependencies.
[Capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/datalinks-crossrefs.json \
  --command 'python3 tools/behavior-tests/ui/datalinks_crossrefs_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-datalinks-crossrefs-raw' \
  --output /tmp/smac-datalinks-crossrefs.json --timeout 275 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_datalinks_crossrefs.py
```
