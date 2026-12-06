# Stationed interceptor dispatch

`combat.interceptor_dispatch.v1` calls the GOG Alien Crossfire 2.0 interceptor routine once per freshly initialized fixture. Faction 1 receives a dispatch request against faction 2 at the target. The current player is faction 3, which selects the nonlocal path. The observation follows the original vehicle lift, drop, stack links, orders and map writes through the routine's return.

## Inputs

The map is 16 by 8 in original staggered coordinates. Points use `[x,y]` with zero-based x from 0 to 15 and y from 0 to 7, with matching parity. The `flat` boolean selects flat or horizontally wrapping geography. The target may be empty or occupied by faction 1. The call arguments identify the target without placing an attacking vehicle there.

The `units` array contains zero, one or two synthetic vehicles in ascending native slot order. Stack links initially follow the same order. Vehicles sharing a square must share its station type and owner.

| Vehicle field | Units and bounds |
| --- | --- |
| `position`, `site` | Starting map coordinate and `base`, `airbase` or `open_ocean`. The two land station types set the corresponding map bit. The open-ocean station has neither. |
| `owner`, `triad` | Faction slot 1 or 2 and a synthetic chassis with land, sea or air triad (fixture chassis indices 0, 1 and 2, respectively). |
| `air_superiority`, `carrier_deck` | Boolean prototype abilities. Carrier Deck is available to sea prototypes in the fixture. The original stack query reads its dispatch-table entry directly from the pinned local image. |
| `offense`, `reactor`, `damage` | Conventional weapon offense 1–16 and reactor level 1–4. Damage is the vehicle's raw damage byte, from zero to one below ten times its reactor level. |
| `order`, `state` | Native order 0 (none), 1 (sentry/board) or 2 (hold). State is an unsigned bitfield restricted to mask `0x03004304`. Inputs may set or clear those bits independently. |

Stations and destination squares have synthetic occupancy, vehicle, base and airbase fields. Non-air starting units also set the supply-pod removal bit. Open-ocean launch squares have ocean altitude. All other squares are lowland. These are direct map fixtures for dispatch, with no city economy, technology, operating range or fuel-turn simulation.

## Outputs

| Field | Observation |
| --- | --- |
| `dispatched` | Original integer return, 0 or 1. A dispatch can select a vehicle already on the destination. |
| `units` | In original slot order, final coordinate, state bits, damage byte, order byte, and signed next/previous vehicle slots. A link of −1 ends the stack. |
| `tiles` | Final coordinate, raw item mask and low occupancy nibble at every distinct launch or destination tile, sorted by x then y. Item bits include base (1), vehicle presence (2), airbase (0x40000) and supply-pod removal (0x100000). The nibble may retain an owner after a tile empties. |
| `lift` | Final global lift coordinate and lifted vehicle slot. All three integers start at −1. A completed lift/drop can leave its former coordinate and reset the lifted slot to −1. |

## Recorded cases

The 1,215 cases include 512 reachability checks over every target on the grid, 432 two-interceptor selection cases, 162 dispatch and stack-order cases, 96 naval Carrier Deck controls, 12 faction/ability/triad checks and an empty roster. The two independent captures agreed on 729 successful dispatches and 486 returns without dispatch.

The recorded two-way choices include ties, competing weapon ratings, reactor levels and near-loss damage. Occupied destinations exercise unlinking and relinking the roster. At sea, the cases compare a stacked aircraft with an otherwise identical detached aircraft, the presence or absence of Carrier Deck and both initial stack orders. The narrower state transition ends at dispatch. Subsequent air combat, human-involved animation, battle odds and damage, carrier cargo loading, interception triggers and the broader AI turn remain outside the suite.

From the repository root, repeat the capture to a fresh output file with the pinned executable.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --repeat 2 --timeout 300 --cases tools/behavior-tests/cases/combat-interception.json \
  --command 'tools/behavior-tests/.venv/bin/python -m combat.combat_interception_original --exe /path/to/terranx.exe' \
  --output /tmp/smacx-combat-interception.json
```

[Cases](../cases/combat-interception.json) · [Repeat-2 observations](../observations/smacx-gog-2.0-combat-interception.json)
