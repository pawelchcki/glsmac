# Tile defense factor and terrain label

`combat.terrain_defense.v1` observes the GOG Alien Crossfire 2.0 `defense_value` helper. Its caller supplies the defending faction, tile coordinates, defender vehicle slot and an optional attacker vehicle slot. Each of the 480 cases starts a fresh emulator. The target is tile (1, 1) on a four-column staggered map, occupied by defender 0 of faction 2. A supplied attacker occupies slot 1 and belongs to faction 1, except for wild Mind Worms in faction 0.

| Input | Meaning |
| --- | --- |
| `altitude` | Encoded terrain altitude band 0–7. The suites span deep ocean through shelf (0–2) and all five land bands (3–7). |
| `rockiness` | 0 flat, 1 rolling, 2 rocky. Ocean fixtures use 0. |
| `surface` | Clear, forest, or fungus. Ocean fixtures include clear water and shelf fungus. |
| `feature` | One of `none`, `base`, `river`, `bunker`, or `sensor`. A base sets the tile occupancy flag and owner. Ocean fixtures permit only base or none. |
| `defender` | Infantry, faction-designed land psi unit (`custom_psi`), or faction-owned Mind Worms on land. Ocean defenders use a foil. |
| `attacker` | Infantry, foil, aircraft, faction-designed land psi unit, faction-owned Mind Worms, wild Mind Worms, or `none` for the original absent-attacker argument. |
| `pholus_owner` | −1 for unbuilt Pholus Mutagen, or faction 1, 2 or 7 as owner of synthetic project base 0. |

The conventional profiles have a positive weapon rating. Both psi profiles have a signed weapon rating of −1. The Mind Worms profile uses the built-in prototype slot and the custom psi profile uses a faction-design slot. Profiles and tile features are direct helper inputs. Movement, design legality, placement and attack orders are outside the fixture.

| Output | Observed units |
| --- | --- |
| `factor_half_units` | Original integer return in half-units of terrain defense. Values 2, 3, and 4 correspond to 1×, 1.5×, and 2×. |
| `terrain_label` | Identity of the pointer left in the terrain display slot. The fixture supplies distinct synthetic pointers for rocky, forest and fungus labels. `unchanged` means the slot retained its initial sentinel. |

The label captures a separate effect. On clear, flat land the ordinary infantry case returns 2 and selects the rocky label. A base on the same terrain returns 2 and retains the sentinel. On flat fungus, the project ownership controls return 3 with a rival owner, 4 with the defending owner, and 2 with the attacking owner. The suite also covers the interaction of rockiness and forest with land, sea, air, and absent attackers.

The record ends when the helper returns. Base facilities, neighboring sensor coverage, offensive elevation rules, full strength, display rendering, odds, damage, and attack resolution belong to other paths. The flag-only terrain controls do not establish how the battle caller handles bunkers, sensors, rivers or occupied bases.

[Cases](../cases/combat-terrain.json) · [Repeat-2 observations](../observations/smacx-gog-2.0-combat-terrain.json)
