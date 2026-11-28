# Original first-contact map exchange

Accepting Yang's map offer gives each participant 21 newly visible tiles.
The Gaian and Hive counts rise from 22 to 43. Declining leaves all 1,600 tile
visibility masks intact. Both routes open the next Treaty of Friendship offer
while the original session stays active. Each route matches in two fresh GOG
Alien Crossfire 2.0 runs under Wine 11.20. [Cases](cases/first-contact-map-exchange.json),
[original observations](observations/smacx-gog-2.0-first-contact-map-exchange.json).

## Original route and observed map knowledge

Each run begins a fresh seeded game, replays the original first encounter,
accepts the technology exchange, and checks all eight recorded checkpoints of
the earlier live route. The pending Magnanimous map offer highlights keeping
maps private. The acceptance route presses Down to highlight the second row
and Return to confirm it. The refusal route confirms the initial first row.
[Preceding original route](first-contact-active-channel.md).

| Player slot | At offer | After accepting | After declining |
| --- | ---: | ---: | ---: |
| 1, Gaians | 22 | 43 | 22 |
| 2, Hive | 22 | 43 | 22 |
| 3–7, each faction | 21 | 21 | 21 |

The record contains each original visibility byte in native row order for the
40×80 staggered map. The 20 records on each row are 44 bytes apart. Every
changed mask includes its coordinate and original byte offset. Twenty-one
masks change from `0x02` to `0x06` and twenty-one from `0x04` to `0x06`.
Changing focus leaves every mask intact. Both original replies preserve
all five other faction bits at every tile. The record also captures each
base's visibility and reported-population bytes, and the seven faction
map-exchange masks. All seven factions, research, units and bases are
accounted for. The game stays in MY 2101.

Six hardware watchpoint events record the two starting tile visibility bytes.
The Gaian tile `(19, 67)` changes first and the Hive tile `(1, 3)` follows.
The two directional faction map-exchange masks settle at `6` and `2`, and both
starting base visibility masks settle at `6`. Each participant has a native
reported population of 1 for both starting bases. Declining produces no matching
hardware events. [Recorder](first_contact_maps_original.py),
[hardware observer](first_contact_maps_win.py).

## Visible positions

The map acceptance row occupies `[211, 327, 808, 347]` in the original
1024×768 viewport, with top-left origin and exclusive right and bottom edges.
The highlighted refusal occupies `[211, 305, 808, 325]`. After either reply,
the real treaty offer has two choices at those same rectangles, the first
highlighted. Native selection agrees with the painted highlight. The modal
OK control occupies `[211, 505, 811, 525]`. The original status for both
directions changes to `0x01010004` on the next offer in both routes.
The case ends at that offer before a treaty reply. Screenshots and runtime
files stay private. [Evidence tests](../test_first_contact_maps_reference.py).

## Re-record

Use the original capture dependencies and set `SMAC_UI_WINDOWS_PYTHON_ROOT`
to the Windows helper directory. [Capture dependencies](ai-opening-contract.md#capture).

```sh
python3 tools/behavior-tests/state_trace/run.py record \
  --cases tools/behavior-tests/state_trace/cases/first-contact-map-exchange.json \
  --reference-command 'python3 tools/behavior-tests/state_trace/first_contact_maps_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-first-contact-map-exchange-raw' \
  --output /tmp/smac-first-contact-map-exchange.json --timeout 420 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_first_contact_maps_reference.py
```
