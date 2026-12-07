# Base vehicle production quote

`unit.base_production_quote.v1` calls the complete `veh_cost(unit_id, base_id, &flag)` helper at `0x005C1850`. It records the integer production-row quote and the surcharge flag written to a four-byte output slot initialized to −1. A fresh emulator permits writes to that slot and the call stack. The original component-cost and facility-bit helpers run where the selected design needs them.

| Input | Meaning |
| --- | --- |
| `unit_id`, `base_id` | Prototype slot 0–511 and quoting base slot 0–7. Slots 0–63 are predefined. Each subsequent 64-slot band belongs to one faction. |
| `stored_rows`, `plan`, `offense` | Independent synthetic design fields. Stored rows span 0–255, plan codes 0–14 and signed weapon offense −1 through 16. Colony plan is 8. |
| `brood_pit` | Physical installation of a Brood Pit in the quoting base. |
| `prototyped`, `free_prototypes`, `skunkworks` | Faction design completed flag, design owner's free-prototype rule and quoting base's Skunkworks installation. |
| `difficulty`, `triad`, `reactor` | Faction difficulty level 0–5, land/sea/air triad 0–2 and reactor 1–4. |
| `component_cost`, `surcharge_percent` | Weapon table cost 1–32 and surcharge rule for the selected triad 0–200 percent. Synthetic chassis and armor each cost two. Weapon mode is zero, the chassis is non-missile and the base-cost call uses no abilities. |

The last three rows apply to faction designs. The 1,104 cases include matched Brood Pit controls for predefined units, all seven faction bands, colony-plan minimums, three triads, all reactors, the difficulty boundary, completed prototypes, Skunkworks, free prototypes and percentage-rounding boundaries.

With a Brood Pit, a predefined Mind Worm fixture with three stored rows quoted two. A Spore Launcher fixture with fifteen quoted eleven. The corresponding Scout Patrol quote stayed at fifteen. A faction land design at difficulty two quoted fourteen rows with the surcharge flag set. Installing Skunkworks brought the quote to nine and cleared the flag.

A row is the helper's production cost unit before conversion to minerals. The contract ends at the quote. Production completion, creation of a vehicle, prototype completion, cargo delivery, artifact linking and colony founding remain outside this fixture.

[Cases](../cases/units-facilities-production.json) · [Observations](../observations/smacx-gog-2.0-units-facilities-production.json)
