# Classic base production and prototype demand

The Classic executable produced 3,991 repeat-2 observations across five calls. Each public input has an identical counterpart in the SMAX archive. The probes restore the Classic CPU, stack and writable memory for each case. The production paths run through original instructions with the Windows import table guarded. [Classic cases](../cases/classic-smac-ai-production.json) · [Classic recording](../observations/smac-gog-classic-ai-production.json) · [SMAX contract](../ai_strategy/production.md)

| Decision | Classic entry | Cases | Observation |
| --- | --- | ---: | --- |
| Unit choice | `base_build` at `0x50CE20` | 360 | Signed item ID, two alternate IDs, raw score and recomputed base state |
| Production claim | `base_claimed` at `0x50CD90` | 1,485 | Claim bit for a candidate and four priority recommendations |
| Retool class | `base_making` at `0x4FA010` | 528 | Signed classification code for the candidate and queue head |
| Maintenance | `fac_maint` at `0x50B350` | 720 | Per-turn fee in energy credits |
| Prototype demand | `wants_prototype` at `0x5D5650` | 898 | Demand bit for a shared design given the faction's alternatives |

## Unit choice

One computer faction at turn 20 owns a base at (12,8) on a flat 24×16 map. The fixture varies population (1, 3 or 7), regional plan (0, 2 or 7), five surrounding terrains, a Scout garrison, nutrient consumption per citizen (2 or 4) and Former availability. A moist center, three synthetic specialist jobs and four designs supply the economy. The Colony Pod, Former, Scout and faction attacker occupy design slots 0, 1, 2 and 128 at costs of 3, 2, 1 and 2 ten-mineral rows. The Colony Module and Terraforming Unit occupy Classic weapon slots 14 and 15. Facilities, projects, research and competing factions are unavailable in this one-base world.

All 360 calls agree with SMAX on all ten fields, including the alternate-item sentinel 99999, worked-square mask, nutrient/mineral/energy intake and surplus per turn, talents and drones. A population-one arid base on plan 0 consuming two nutrients chooses Scout when empty, Former when garrisoned and the attacker when garrisoned without a Former. Its queue head remains Scout in each case. Choosing between live units, facilities and projects in a full turn remains outside this grid.

## Claims, retooling and maintenance

The claim probe supplies an item and signed score plus an item, signed score and active flag for each of Explore, Discover, Build and Conquer. It includes coincident recommendations, inactive priorities and both signed 32-bit score limits. All 1,485 raw claim bits agree. Both the claim and retool contracts preserve raw production IDs, including numeric inputs without a corresponding buildable Classic item. Only the retool helper reads installed facilities. Its inputs supply the base slot, signed item and queue head, strictness 0–3 and installed facility bits.

The Classic installed-facility fixture supports IDs 1–33. In the SMAX archive, 528 retool cases set installed bit 64, beyond the Classic bitmap. Separately, 144 maintenance cases target SMAX facility 41, the Geosynchronous Survey Pod. The same Classic row holds the Weather Paradigm project. These 672 rows appear in the matrix's SMAX-only column. [Edition matrix](edition-diff-ai.md)

Of 528 comparable retool cases, 99 return different raw codes. For example, with strictness 2, candidate −70, queued −64 and no installations, Classic returns −39 and SMAX returns −70. Those return codes identify the first secret project in their respective editions. With strictness 1, candidate −69 and queue head −70, the returned classes are 1 and 2. Raw −69 identifies the Telepathic Matrix in Classic and Stockpile Energy in SMAX.

A separate repeat-2 Classic control used corresponding named items in both editions for each of the 54 differences with named counterparts for both item and queue. Sky Hydroponics Lab, Stockpile Energy, Human Genome Project and Command Nexus map from SMAX slots 65, 69, 70 and 71 to Classic slots 34, 38, 39 and 40. Keeping all other public fields fixed, 34 controls returned 2 in both editions. The other 20 returned equivalent item codes, with ten −39/−70, five −38/−69 and five −34/−65 (Classic/SMAX). The remaining 45 witnesses involve the empty SMAX facility slot 64 or its expansion-only Planetary Energy Grid at 106. The 54 diagnostic controls are outside the archive totals.

Maintenance inputs vary faction, facility, nominal fee, prerequisite, owned technologies, faction difficulty and up to eight ordered bonus rows. The Command Center grid also varies all eight technology masks for the three higher synthetic reactor levels. All 288 Command Center results agree. Classic returns a fee where SMAX quotes zero in 36 of the remaining 432 cases. These involve kind-12 grants for Headquarters, Network Node or Hab Complex. With a matching grant first or eighth, fees of 1 or 7 remain payable in Classic when the prerequisite is unrestricted or when tech 0 or 87 is owned. Direct kind-2 grants waive the ordinary fee in both editions.

## Prototype demand

Each target occupies a shared slot and competes with up to three explicit alternatives in the faction's 64-slot design catalog. The inputs control active and prototyped flags, plan, triad, speed, weapon mode and offense, and armor ID and strength. The psi fixture supplies enemy weapon strength 2, land odds 1:1, no faction psi modifier and an unbuilt Neural Amplifier. All 898 demand bits agree, including alternatives in the final faction slot and armor indices with identical strengths. The output covers demand for the supplied design. Autonomous design creation, pruning and actual production remain open.
