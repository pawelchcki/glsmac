# Held-out combat fixtures

The [five combat contracts](../combat/README.md) contribute 320 inputs per contract, for 1,600 cases. The generator uses seed `0xC0BA701`. Bounded integer draws favor the minimum, maximum and their immediate neighbors. Each table row links to the original fixture definition, including fixed map state, input units and output fields.

| Contract | Held-out variation and observed state |
| --- | --- |
| [Artillery](../combat/combat-artillery-contract.md) | Duels and bombardment vary elevation, conventional weapon and armor ratings, morale, percentage rules and sensor placement together. The original reports strengths and morale for both combatants, ordered modifiers, battle-state words and terrain label. |
| [Interception](../combat/combat-interception-contract.md) | One or two vehicles use land stations or ocean stacks, flat or wrapped geography, opposing slot orders, reactor-dependent damage up to one point below destruction, and selected state bits. The return and updated location, orders, links, tile occupancy and lift state are preserved. The 320 cases contain 159 dispatches and 161 returns without dispatch. |
| [Base morale](../combat/combat-morale-contract.md) | Local facilities mix with individually unbuilt, rival and owned projects across all three base slots, seven factions, pending MORALE −4 to +4 and faction PSI −50 to +50 percent. Each case records land, sea and air modifiers and both native training measures. |
| [Strategic psi](../combat/combat-psi-contract.md) | Enemy weapon and armor scores 0–99, land ratios from 1:8 to 8:1, signed modifiers up to 100 percent in either direction and independently assigned project owners feed two original strategic valuations. |
| [Terrain defense](../combat/combat-terrain-contract.md) | Encoded elevations 0–7 include ocean, shelf fungus and land. The generator combines the allowed tile features, attacker and defender types, rockiness and Pholus ownership. The original returns all three observed half-unit defense factors and all four terrain label states. |

The observations stop at the existing adapter boundaries. Damage rolls, actual combat outcomes, UI rendering and subsequent turns remain outside the suite. See the [suite overview](README.md) for recording, replay and input exclusion.
