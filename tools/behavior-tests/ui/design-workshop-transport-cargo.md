# Original coastal Transport cargo and disembarkation

The original GOG Alien Crossfire 2.0 game replays the
[coastal Transport production case](design-workshop-naval-launch.md) through
the build at Gaia's Landing. The starting conditions include that case's
private Gaian technology and map fixture and its declared mineral input
after selecting project 68. The cargo route begins in MY2102 with the
Transport and held Scout at `(19,67)`.

| Original input | Observed result |
| --- | --- |
| Click the Scout in the city tile stack | The Scout becomes selected, changes orders from 2 to 0, and displays one move. |
| MENU, Action, Sentry/Board Transport | The Scout stays at the city with order 1 and the idle Transport becomes selected. The ship shows Cargo `1/2`, up from `0/2`. The signed Scout field recorded as `scout_boarding_word` changes from `-1` to `7`, the ship's runtime ID. |
| Keypad Right | Both units move east to the Ocean Shelf at `(21,67)`. The ship spends three native movement thirds and displays two moves and Cargo `1/2`. The Scout spends zero movement. The city tile has no units. |
| MENU, Action, Unload Transport | The game selects the Scout with order 0 and one move. Both units still occupy the water tile. The HUD switches to the Scout’s terrain, tile and movement fields. |
| Keypad Left | The Scout spends three movement thirds and moves ashore to Gaia's Landing. The ship stays at `(21,67)` with its original home and movement spent. The game reselects the ship, which shows Cargo `0/2`. The Scout's recorded boarding word retains the value `7` ashore. |

“Garrison” counts friendly units physically on the city tile. The Scout
has home base `-1` throughout, and the ship has home base 0. Native
position, orders and movement are read independently of the HUD. The
boarding word is a read-only signed field. The Scout’s orders and position
alongside the ship’s displayed cargo count identify the observed boarding states. All seven factions are captured.
The recorded world changes only the two involved units on this route.

The [recording](observations/smacx-gog-2.0-design-workshop-transport-cargo.json)
contains ten checkpoints and 155 measurements in each of two independent,
matching original runs. The geometry includes the focused stack card,
selected-unit HUD, cargo counter, terrain and coordinates, the Action
header and submenu, and the painted boarding and unload rows and shortcut
glyphs. Only the menu rows issue cargo commands in this route. Pixels use
the unscaled 1024 × 768 viewport with an upper-left origin and exclusive
right and bottom edges.

This case covers one land passenger returning to the same coastal base.
Capacity limits, loading other unit kinds or more than one unit, movement
to a different shore, and turn transitions with cargo remain untested.
Raw original screenshots stay private.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests \
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-transport-cargo.json \
  --command 'python3 -m ui.workshop_transport_cargo_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-transport-cargo-raw' \
  --output /tmp/smac-transport-cargo-observations.json --timeout 405 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_transport_cargo.py'
```
