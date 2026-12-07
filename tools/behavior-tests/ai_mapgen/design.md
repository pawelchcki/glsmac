# Prototype design component selection

Each case calls one of four read-only component selectors in GOG Alien Crossfire 2.0. The return is a choice from a synthetic component table. The suite stops before a proposed design is assembled, costed, built or used in combat.

| Contract | Cases | Query and output |
| --- | ---: | --- |
| `ai.design_weapon_budget.v1` | 649 | Weapon budget or negative mode request and the mode restriction flag. Returns a zero-based weapon slot. |
| `ai.design_armor_budget.v1` | 289 | Armor cost budget and expansion-enabled flag. Returns a zero-based armor slot. |
| `ai.design_pick_chassis.v1` | 673 | Triad filter and signed speed request. Returns a zero-based chassis slot, or −1. |
| `ai.design_best_reactor.v1` | 97 | Faction ownership and the four reactor prerequisites. Returns a reactor **level**, 1 through 4. |

## Fixture

The adapter initializes all 26 weapon, 14 armor, nine chassis or four reactor rows for the selected table. Unspecified slots have prerequisite −2. Each supplied row names its slot and signed technology prerequisite. For nonnegative referenced technology IDs, both technology prerequisite fields are −1, and `known_techs` sets the querying faction's ownership bit. The original `has_tech` handles component prerequisite sentinels and the boundary IDs 87 and 88. Cases use faction slots 1, 3, 4 and 7.

Weapon and armor rows supply signed strength and unsigned cost in component-budget units. Weapon rows also specify a numeric mode. For weapons, negative budgets request a mode, while nonnegative budgets test affordability. The armor matrix crosses slots 9 and 10 with expansion disabled and enabled. Chassis rows specify speed, triad (0 land, 1 sea, 2 air), range and the missile flag. Chassis queries include the unrestricted triad −1, negative requests −2 and −1, zero and positive speeds. Synthetic values include exact ties, unavailable components, zeroes and upper byte boundaries.

## Recorded witnesses

- With budget 5, a mode-2 weapon of strength 98 at slot 12 wins. With strength 99 at that slot, the original returns slot 15. Equal strength at slots 1, 12 and 15 also returns 15.
- With a slot-13 armor row at defense 6 and cost 5, changing only expansion mode moves the choice from slot 0 to slot 13.
- In the air missile query, changing only the available slot-8 chassis's missile flag changes the result from −1 to 8. The non-missile exact-speed tie at slots 4 and 8 returns 4.
- Empty component tables return weapon slot 0, armor slot 0, chassis slot −1 and reactor level 1.

These decisions cover the selectors on supplied rows. The contracts do not supply installed game rules, strategic build demand, vehicle targeting or a production queue.
