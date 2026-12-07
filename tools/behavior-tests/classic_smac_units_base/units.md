# Classic unit repair, monoliths and mobility

This suite pairs 5,171 synthetic fixtures with their original repair and mobility case IDs. The Classic and Alien Crossfire archives agree on 5,140 complete outputs. Each Classic observation comes from two independent executions of the pinned GOG executable. [Case inputs](../cases/classic-smac-ub-units.json) · [Classic recording](../observations/smac-gog-classic-ub-units.json) · [Edition matrix](edition-diff-ub.md)

| Query | Cases | Classic observation |
| --- | ---: | --- |
| Faction repair | 775 | Vehicle and rival state and orbital defense deployment count after the repair and redraw scans, immediately before the message pump |
| Monolith encounter | 112 | Vehicle and rival state at the first skip, upgrade or encounter-exit checkpoint |
| Speed | 558 | Prototype allowance and two vehicle allowances with and without elite movement, in road-rate subunits |
| Aircraft fuel | 660 | Flight-turn byte, damage points and state flags at two independently executed upkeep and arrival checkpoints |
| Transport design | 1,152 | Integer carrying capacity for the supplied chassis, reactor and ability mask |
| Vehicle cargo | 392 | Effective carrying capacity with explicit stored capacity, signed weapon offense and morale |
| Orbital drop | 1,522 | Faction's integer drop radius with controlled map width, height, technology selector, owner mask and Space Elevator host |

## Repair and monoliths

The repair fixtures place faction 1's active vehicle on the selected site with a read-only rival vehicle in slot 1. They set every live damage level for reactors 1–4, moved state, sentry order, unit prototype, triad, local ownership, facilities, project hosts and riot state. The original code processes the full roster and the harness reads owner, damage, order, state bits, flags, spent movement and iteration counters from memory. Native worms with nine damage finish at seven on fungus and eight on deep fungus. A faction-owned Nano Factory repairs the reactor-two ground unit on open terrain from 17 damage to zero. A rival project leaves 15. Every tested repair output matches across editions. [Shared repair contract](../units_facilities/repair-contract.md)

The monolith fixtures start directly at encounter entry. They vary damage, reactor, prior upgrade, sentry and the multiplayer-active flag for the viewing faction's unit. Empty site records and the always-inspect preference bound presentation. The armed reactor-four ground unit with critical damage reaches skip dispatch with zero damage. A healthy unit reaches the upgrade decision. A sentry in single player can reach the encounter exit with its starting damage. Later promotion, vehicle movement, audiovisual effects and network traffic fall outside the checkpoints.

## Movement, fuel, capacity and drop

Speed queries use synthetic chassis speeds, damage, reactor levels, morale, road rates, ordinary and psi weapons and Maritime Control Center ownership. A numeric design ID can identify a synthetic stock-table slot with no named Classic unit. The drop fixtures independently control the technology selector and faction ownership, including sentinels and the upper table boundary. They measure movement allowance and drop radius before any route or target selection.

The fuel fixtures place the AI-controlled aircraft in slot 1. They start its upkeep from the original function entry and its arrival at the aircraft decision following placement. Each probe receives the same initial vehicle, tile, stack and movement history. The original code distinguishes a carrier from an escort at the same destination. It follows the original instructions up to the first loop advance, increment return, destruction dispatch, skip dispatch, home-order dispatch or continuation, as applicable. A reactor-four copter starting at 27 damage reaches 39 and advances. Starting at 28 it reaches destruction dispatch with 40 damage. Vehicle deletion and the next aircraft's turn follow these checkpoints. [Shared mobility contract](../units_facilities/mobility-contract.md)

Two numeric stock-slot profiles account for all 31 differences. In the 12 speed queries for design 19, SMAX returns zero in all three fields. Classic returns a positive allowance, including 15 prototype subunits, 18 vehicle subunits and 15 with elite movement disabled at morale six, positive offense and road rate three. Nineteen cargo queries on design 15 differ with positive offense. For example, with stored capacity four and morale six, Classic reports four and SMAX seven. The complete comparison retains every differing case. [Classic recording](../observations/smac-gog-classic-ub-units.json) · [SMAX mobility recording](../observations/smacx-gog-2.0-units-facilities-mobility.json)

## Edition-specific inputs

All 406 expansion-only profiles are excluded from the paired totals. They explicitly request an entity missing from the Classic rules. This differs from a numeric synthetic design or technology slot, which both executables accept as a probe argument.

| Expansion-only input | Repair or monolith | Mobility |
| --- | ---: | ---: |
| Named Battle Ogre | 144 | 0 |
| Brood Pit | 16 | 0 |
| Owned or rival Cloudbase Academy | 32 | 86 |
| Fuel Nanocells | 0 | 128 |
