# Base production choice, claims, retool classes, maintenance and prototype demand

This suite records five production calls from GOG Alien Crossfire 2.0. The full `base_build` call selects an item for a synthetic, unit-only base and recomputes its citizens and resource state. The remaining probes isolate individual decisions in fresh emulators with read-only game data and a writable private stack.

| Contract | Entry | Cases | Output |
| --- | --- | ---: | --- |
| `ai.production_unit_choice.v1` | `base_build` at `0x004F81A0` | 360 | Selected item, two alternate item slots, raw score and recomputed base state |
| `ai.production_claimed.v1` | `base_claimed` at `0x004F8110` | 1,485 | `claimed`, the raw 0 or 1 for the candidate production item and score |
| `ai.production_retool_class.v1` | `base_making` at `0x004E4700` | 1,056 | `retool_class`, the signed production-switch classification code |
| `ai.production_facility_upkeep.v1` | `fac_maint` at `0x004F6510` | 864 | `energy_credits`, the maintenance quote for one facility |
| `ai.production_wants_prototype.v1` | `wants_prototype` at `0x005BE100` | 898 | `wanted`, the raw 0 or 1 for one shared design and a faction design catalog |

## Unit production choice

One computer faction (slot 2, difficulty 3) owns a single base at (12,8) on a flat 24×16 coordinate map at turn 20. The center is moist, and every other square has the selected terrain. Inputs cross population 1, 3 or 7, regional base plan code 0, 2 or 7, five terrain types, zero or one home Scout garrison, two or four nutrients consumed per citizen, and availability of a Former. The active designs are a Colony Pod (0), conditional Former (1), Scout (2) and the faction's attacker (128), all infantry with a level-one reactor. Synthetic costs are respectively 3, 2, 1 and 2 mineral rows of 10. Facilities, projects, research and competing factions are unavailable. The base starts with Scout as its queue head. Planning values supplied to this fixture cover the base, population, regional plan and garrison counts. Other planning fields retain their mapped baseline.

The original computes the recommendation and the three auxiliary outputs. `selected_item` is the signed production item. `second_item` and `third_item` retain the raw alternate slots, including the 99999 sentinel. `score` is the primary raw chooser score and can precede a final fallback. `intake` and `surplus` are ordered nutrient, mineral and energy units per turn. The record also includes the resulting worked-square bitmask, talent and drone counts, and queue head. Selecting the item and committing it to the queue are separate game calls.

For example, the one-population arid base on regional plan 0 with a Former available recommends Scout when empty and Former when garrisoned. With the garrison present and the Former unavailable, it recommends the faction attacker. All three calls leave Scout in the queue. Each case restores the PE's writable memory, stack and CPU. The allowed paths use no Windows import.

## Production claims

The caller supplies the candidate's signed production item ID, its signed score in internal chooser units, and four previously obtained recommendations keyed by Explore, Discover, Build and Conquer. Each has a signed item ID, score and boolean priority-active flag. The generator crosses six production items with all sixteen priority combinations, individual or coincident recommendations, and scores below, at and above the recommendation. Shared-recommendation cases include both signed 32-bit extremes. Units use nonnegative production IDs. Facilities, orbital items, Stockpile Energy and projects use negative IDs.

These calls test the comparison after recommendations exist. The unit-only fixture above exercises the encompassing chooser. A running base with competing facilities, projects and foreign threats remains open.

## Retool class

Inputs specify a base slot, the item being evaluated, the current queue head, installed facility IDs and the retool strictness rule. Cases include facility 10 (Skunkworks), installed and queued facility collisions, and the boundaries between ordinary facilities, orbital facilities and projects. The signed result can be negative, zero, a small category or an item ID. The fixture contains no mineral balance. The existing switch-loss contract separately measures lost minerals.

## Facility maintenance

Inputs specify the faction slot, target facility, nominal fee in energy credits, required technology, owned technologies, faction difficulty and up to eight ordered faction bonuses. Only the target facility has the supplied fee and prerequisite. Other bonus targets have zero fee and unrestricted prerequisites. Ordinary grants use kind 2, tech-conditional grants use kind 12, and unrelated kinds are supported. The four synthetic reactor prerequisites are unrestricted, technology 0, technology 1 and technology 2. The table covers Command Center across six difficulties, eight technology masks and a grant toggle. The other cases include disabled and unrestricted prerequisites, high-numbered technologies and the eighth bonus slot. Treasury debits and upkeep scheduling fall outside this read-only quote.

## Prototype demand

A shared design occupies one slot in 0–63. Each of up to three specified alternatives occupies its declared slot in the selected faction's 64-entry catalog. All omitted alternatives are inactive. Designs have explicit 16-bit flags (bit 0 active, bit 2 prototyped), plan, chassis triad and speed, weapon mode and signed offense, and an armor index. Each row has its own synthetic weapon and chassis record. Armor indices reference the shared `armor_defenses` array of signed strengths. Duplicate armor strengths may occupy distinct slots. The expansion flag is on. The psi comparison fixture sets the faction's enemy best weapon value to 2, land psi odds to 1:1, the faction psi modifier to zero and the Neural Amplifier owner to absent.

The cases exercise shared and faction slots at both ends, differing flags, plans and triads, weapon modes and strengths, speed ties, armor identities and values, and combinations of three alternatives. The output is demand for the supplied design. Designing a new unit, pricing its upgrades, retiring existing units and building the selected design remain outside the contract.

[Case inputs](../cases/ai-strategy-production.json) · [Repeat-2 observations](../observations/smacx-gog-2.0-ai-strategy-production.json)
