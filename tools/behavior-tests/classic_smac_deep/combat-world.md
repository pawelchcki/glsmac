# Classic artillery, interception, movement and design costs

The Classic executable returned repeat-identical results on 4,944 distinct synthetic inputs. Each call starts a fresh Unicorn machine with explicit records, code ranges and mutable fields. The recorder compares the complete response, including every dispatched vehicle's final state, on two runs. [Cases](../cases/classic-smac-deep-combat-world.json) · [Observations](../observations/smac-gog-classic-deep-combat-world.json)

| Classic helper | Cases | Inputs and observed units |
| --- | ---: | --- |
| Artillery strengths | 654 | Two undamaged conventional units on a flat 8×8 map. The duel fixtures vary land and sea guns across all 64 ordered elevation pairs (bands 0–7). Bombardment varies weapon, armor, morale, elevation, bunker and sensor location. Results contain both integer strengths, both morale levels, ordered modifier tokens and percentages, and the final terrain-label token. |
| Interceptor dispatch | 1,215 | On a 16×8 flat or cylindrical map, faction 1 may dispatch against faction 2. Faction 3 observes. Zero to two vehicles vary station, triad, abilities, order, state bits, damage, reactor and offense. Output includes the native dispatch return, vehicle coordinates and stack links, tile occupancy nibble and item mask, and lift globals. All 729 successful dispatches and all 486 other returns match SMAX in full. |
| Adjacent step cost | 1,599 | Eight factions and nine chassis slots on an 8×4 cylindrical map in staggered coordinates. Origin and destination supply elevation, rockiness and tile items. Other controls include design slot, PLANET rating, synthetic chassis speed, road rate, Antigrav Struts and Xenoempathy Dome ownership. The result is a movement quote in subunits. One full movement point has `road_rate` subunits. |
| Ability-adjusted prototype cost | 715 | Chassis slots 0–8, weapon slots 0–20, armor slots 0–9 and ability slots 0–23. Synthetic component cost inputs span 1–32. One or two distinct abilities supply cost codes −7 through 8 and the land surcharge flag. The result is integer production rows before faction or map mineral factors. |
| Single-unit upgrade price | 761 | Factions 1–7, source and target designs in slots 0–511, independently specified chassis speeds and component costs, target stored cost byte and prototype flag, and absent, owned or rival Nano Factory. The result is energy credits per unit. The adapter converts the helper's return in tens of credits using the scale at the Classic upgrade caller. |

The algorithms share their public fixture definitions with the existing artillery, interception, movement and design contracts. For upgrade quotes, Classic uses legal component table slots 8, 20 and 9 for the synthetic target. The public input specifies the attributes at those slots. The 460 Classic slot-23 ability-code, missile and paired-code fixtures exercise the sweeps that SMAX recorded at slot 28. Their public inputs differ. The other 255 Classic prototype cases have identical archived SMAX inputs and outputs. [Artillery contract](../combat/combat-artillery-contract.md) · [Interception contract](../combat/combat-interception-contract.md) · [Movement contract](../world_rules/world-movement-contract.md) · [Design contract](../world_rules/world-design-costs-contract.md)

## Artillery display fields

Across all 654 cases, Classic and SMAX agree on both strengths, both morale values, modifier order and text tokens, modifier percentages, and terrain label. In the level-5 versus level-3 bombardment with a bunker, moving the defender's sensor from distant to nearby changes the recorded defense from 864 to 1,080. The nearby Classic defender displays bunker +50% followed by sensor +25%. The ordered modifiers use synthetic tokens read through the executable's label lookup.

The SMAX output also includes two independent scratch flags under `battle_state`. The two Classic words following the display counts are the actual morale outputs. The Classic record exposes them as `morale`. The adapter has no verified Classic readback for the independent SMAX flags. The matrix therefore counts a field-presence difference on every artillery case. [Classic readback](artillery.py) · [Edition matrix](edition-diff-deep.md)

## Fungus movement

Fifty of the 1,599 identical adjacent movement inputs produce different quotes. Every differing case enters clear lowland fungus with a conventional infantry design at slot 15 or 19, road rate 3, and an absent or rival Xenoempathy Dome. The table counts every pair of unequal quotes in this corpus. [Classic capture](../observations/smac-gog-classic-deep-combat-world.json) · [SMAX capture](../observations/smacx-gog-2.0-world-movement.json)

| Synthetic design slot | Classic subunits | SMAX subunits | Cases |
| ---: | ---: | ---: | ---: |
| 15 | 3 | 1 | 14 |
| 15 | 9 | 1 | 8 |
| 15 | 12 | 1 | 14 |
| 19 | 12 | 3 | 14 |

For `fungus-1080`, a speed-one conventional infantry design in slot 15 steps diagonally into fungus with PLANET −1 and no Dome. Classic quotes 9 subunits and SMAX quotes 1. The fixture supplies the same raw design slot and component attributes to each edition. The helper scope ends at the quote. Order legality, remaining movement after execution, battle damage, post-dispatch air combat, paying for upgrades and workshop availability require separate observations.

The generator and six asset-free tests reproduce the suite, bind every output to its case, validate its public inputs, cover the recorded modifier ordering and stack effects, and verify rejection of a wrong Classic executable fingerprint. [Generator](../generate_classic_smac_deep_combat_world.py) · [Tests](../test_classic_smac_deep_combat_world_original.py)
