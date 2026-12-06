# Unit movement allowance, aircraft fuel, transport capacity and drop range

`unit.mobility_capacity_range.v1` has 4,498 synthetic fixtures across five queries. They execute bounded original calls or instruction regions in the pinned GOG SMAX 2.0 executable. The recorder accepted two independent responses for every input. Each original call starts in a fresh emulator. Returned speed values use road-rate subunits per whole movement point. Capacity values count units and drop range uses the original helper's integer map range.

| Query | Cases | Original calls | Output |
| --- | ---: | --- | --- |
| `speed` | 772 | `speed_proto(design)` at `0x005C13B0`, then `speed(0,0)` and `speed(0,1)` at `0x005C1540` | `prototype_subunits`, `vehicle_subunits`, `vehicle_without_elite_subunits` |
| `transport` | 1,152 | `transport_val(chassis, abilities, reactor)` at `0x0057D510` | `design_capacity`, full integer quote |
| `cargo` | 392 | `veh_cargo(0)` at `0x005C1760` | `vehicle_capacity` for a supplied stored design capacity |
| `fuel` | 660 | `turn_upkeep` first aircraft and the `order_veh` aircraft-arrival block | Flight turns, damage and state flags at two independent checkpoints |
| `drop` | 1,522 | `drop_range(faction)` at `0x00500320` | `drop_range` for the faction |

## Speed

`chassis` is a slot from 0 to 8, in order infantry, speeder, hovertank, foil, cruiser, needlejet, copter, gravship and missile. Its triad follows that slot. `chassis_speed` is a synthetic whole-point rule speed from 1 to 127. The public design fields include `design` (0–511), `reactor` (1–4), `transport_mode` (weapon mode 7 if true, otherwise 0), and `psi_offense` (signed weapon offense −1 if true, otherwise +1). Plan is zero. `abilities` lists distinct names in sorted order from `air_superiority`, `antigrav`, `fuel_nanocells`, `heavy_transport` and `slow`.

Vehicle slot zero receives `faction` (1–7), `damage` (raw byte 0–255), `morale` (stored level 0–6), and no home base. Social morale, faction morale, faction rule flags and faction ability bonus counts are zero. `road_rate` is 1–12. `cloudbase_owner` and `maritime_owner` each take null or a player slot 1–7. They assign separate synthetic bases to Cloudbase Academy and Maritime Control Center. The prototype slot's faction band and the vehicle faction can differ. The original ability and morale helpers execute when called.

Each reactor/chassis pair has damage samples at zero, one, around the midpoint of ten times reactor level, at the last point below that level, at the level, and at raw byte 255. Separate matrices cover all sixteen combinations of four air speed abilities, transport and ordinary weapon modes, elite morale, psi offense, chassis rule limits and project ownership. In the speed-five, reactor-one, damage-nine fixtures, infantry returned 3 subunits, foil 6 and needlejet 21. For design 64 in a faction-7 vehicle with a faction-1 Cloudbase Academy and no Maritime Control Center, needlejet prototype and vehicle both returned 27. With just the faction-7 Maritime Control Center, foil returned 15 for its prototype and 21 for its vehicle.

## Capacity

The `transport` query declares `chassis`, `chassis_cargo` (0–255), `reactor` (1–4) and `abilities` (the sorted subset of `heavy_transport` and `slow`). The matrix spans every chassis and reactor, four ability combinations and eight rule capacities, including zero, odd values and the maximum byte. With foil, rule capacity 3, reactor 3 and both abilities, the returned quote was 6. With foil, capacity 255, reactor 4 and Heavy Transport alone it was 1,530.

The `cargo` query supplies `design`, `stored_capacity` (0–255), `morale` (0–6) and `psi_offense`. Its independent inputs expose behavior for stock and faction designs with the same stored capacity. At stored capacity 4, morale 6 and positive offense, slot 15 returned 7 and slot 16 returned 4. Changing slot 16's offense to −1 produced 7, while faction design slot 64 with the same negative offense returned 4.

## Drop range

`faction` is 1–7. `width` is an even doubled-coordinate map width of 4–512 and `height` is 2–512. `ordinary_range` is a synthetic rule value in 1–500. `orbital_tech` is the configured orbital insertion technology selector (−2 through 88), with a synthetic prerequisite pair of −1, −1 for nonnegative selectors. `tech_owners` is its 8-bit faction ownership mask. `elevator_owner` is null or the Space Elevator's owner in 1–7. The cases cross wider, taller and square maps with absent, owned and rival projects, technology ownership and selector boundaries. On the 40 × 80 map with ordinary range 8, faction 7 returned 8 without either privilege and 80 with technology 42 owned or its own Space Elevator.

## Aircraft fuel

Each fuel fixture samples two separate original operations from the same starting state. Aircraft slot 1 belongs to AI faction 1. Its conventional design has chassis speed eight, road rate three, stored morale three, no special abilities, and the specified reactor. The inputs supply the raw damage, chassis endurance in turns (`range_turns`), vehicle's elapsed flight-turn byte (`movement_turns`), and spent road-rate subunits (`moves_spent`). The tile at (2, 0) is open, a base, an airbase, or a stack with another vehicle. Both stack profiles put a friendly cruiser in slot 0 beside the aircraft. Only the carrier profile grants the cruiser Carrier Deck. The base profile supplies the map's base flag and occupant owner.

- `turn_upkeep` starts at the function entry, scans the highest-index vehicle and calls original speed, ability, stack and range helpers as needed. Its checkpoint is the first of the loop advance to the next vehicle, return after the flight-turn increment, or call to destroy the vehicle. The trace reads the aircraft's damage, flight-turn byte and raw state flags before executing that instruction.
- `order_arrival` starts at the aircraft decision inside `order_veh` after placement at its destination. The synthetic frame identifies the vehicle, its faction mask and destination. The checkpoint is the call to skip after fuel reset, dispatch of the home order, or continuation past the air-specific block. It records the same three vehicle fields. Neither probe executes navigation, unit removal or a later vehicle's upkeep.

At endurance two in open terrain, the Needlejet's first upkeep with unspent moves increments its flight-turn byte from zero to one. Starting on one with 29 spent subunits, it reaches destruction dispatch with 10 damage; at 30 spent, it advances to the next vehicle with zero damage. For that aircraft, arrival on a base, airbase or carrier clears the byte to zero before skip. An escort without Carrier Deck keeps it at one and reaches home-order dispatch. The separate upkeep scan leaves the byte at one on all three refuelling sites. For a one-turn Copter with reactor four, damage 27 rises to 39 before advancing to the next vehicle. Damage 28 rises to 40 before destruction dispatch.

The matrix includes synthesized chassis endurance values, including zero and byte 255, and does not depend on loading a stock rules file. It measures the AI arrival decision at an already selected tile. Human return orders, target selection, actual navigation, subsequent presentation and complete turn advancement remain open.

## Scope

Fixture construction permits synthetic component, damage and technology combinations. The speed, capacity and drop queries measure helper results before orders, pathfinding or movement. Target eligibility, distance to a specific drop target, design construction and truncation, and cargo loading/unloading remain open.

[Cases](../cases/units-facilities-mobility.json) · [Repeat-2 observations](../observations/smacx-gog-2.0-units-facilities-mobility.json) · [Recording and validation](README.md)
