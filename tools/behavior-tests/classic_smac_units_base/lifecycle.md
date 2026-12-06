# Classic base commerce, capture and growth

This suite records 5,526 independent fixtures in Classic SMAC. The 4,518 inputs shared verbatim with the three Alien Crossfire archives have identical outputs in both editions, including the ordered lookup and growth events, the full remaining base roster, and resulting credit and resource balances.

| Region | Classic cases | Identical inputs in both editions |
| --- | ---: | ---: |
| Inter-faction commerce | 1,083 | 1,083 |
| Capture, plunder, facility survival and research | 1,413 | 405 |
| Growth, Golden Age, riots, Stockpile Energy and Colony Pods | 3,030 | 3,030 |

## Ranked commerce

Factions 1–7 have independently specified base energy, enacted relations in both directions, sanctions, owned commerce technologies, faction bonuses and pending ECONOMY. The fixture varies convoy income, the Governor, the Empath Guild, and council passage and repeal of the trade pact. Each case restores fresh memory, invokes the Classic technology-effects routine at `0x5D22E0` for the supplied factions and enters the base energy calculation at `0x500880`. Observation ends at `0x500B24` after the seven-faction commerce loop. Read-only hooks inspect the active base's computed zero-based rank and each actual peer rank lookup. The archive reports lookup order, the matched base slot or −1, both seven-element commerce arrays, all seven faction bonuses, and final gross intake in energy units. The 90 expansion fixtures with an alien faction or a Planetary Energy Grid host have no Classic counterpart. [Shared commerce inputs and units](../base_lifecycle/commerce.md)

In `rank-layout0-energy0-base0-convoy0`, a rank-two base pairs with faction 2's slot 1 and receives three energy. Increasing convoy income to 32 changes the final intake from 28 to 60 and preserves the rank, peer and trade amounts. Sanctioned fixture `embargo-victim1-sanctions1-0-alien0-gov-1` reaches the same peer and records zero trade in both directions.

## Capture and plunder

Each case starts with a target at (6, 4), up to two additional defender bases, and a distant captor base holding Headquarters and the Merchant Exchange. Inputs cover treasury and market escrow in energy credits, population units, installed facilities, an unsigned CRT seed, visibility, occupation history, scenario objectives, the protected-home flag, and synthetic technology ownership. The original executable quotes the proposed plunder at `0x5206E0` and processes capture at `0x520730`. The output gives both factions' treasuries and base counts, the defender's market reserve and deadline, ordered surviving base records with populations and facilities, two project host slots, and the captor's research points.

Cases stop after the technology decision at `0x521A8A` or read the technology picker arguments at `0x5D6080`. The 24 acquisition cases follow the original AI selector and award call, ending after its ownership write at `0x5D299C` or at the capture continuation when no technology was eligible. The fixture supplies CRT thread storage, a Windows exception chain and headless timer, language and presentation services. The original performs the random draws and changes facility membership, project hosts, credits, population, ownership and technology state. The original simulation ends before later capture processing and human technology selection. [Shared capture fixture and output units](../base_lifecycle/capture.md)

Classic ordinary facilities run from 1 through 33. Several Alien Crossfire matrices start with facility 41 installed, and some enable the expansion faction trait TECHSTEAL. Those specific records cannot enter an identical-input comparison. The generator also records 1,008 distinct Classic counterparts under IDs beginning with `classic-`. It restricts the facility list to the 33 common ordinary facilities and sets the missing faction trait to false. It deduplicates resulting inputs and requires the spoils game rule when following a technology award. The suffix retains the expansion fixture's ID even where it describes a larger original roster. [Case generator](../generate_classic_smac_ub_lifecycle.py)

At the last defender HQ with 1,000 credits, seven in escrow and the deadline one turn away, Classic quotes 800, leaves the captor with 826 and the defender with 204, and clears both market fields. In `classic-population-1-none-11000` removal destroys the target's Genome Project and the Merchant Exchange moves from slot 3 to 2. In the corresponding invisible case the target survives with one citizen. In the one-eligible acquisition fixtures the recorded owner mask of technology 77 is 6 and its source is faction 2. With zero eligible technologies the award call receives 9999.

## Growth, Golden Age, riots and production

The 1,690 growth fixtures use a two-base 16 × 16 map, zero vehicles, configured base-square yields 2/1/1, two nutrients consumed per citizen, hab limits 7 and 14, and a rule cost factor of 10. The adapter supplies the selected city's initial gross intake and storage, social GROWTH, facilities, project hosts and status bits. The Classic nutrient helper at `0x4FF0A0` and cost query at `0x4F9D60` run before growth at `0x5044A0`. The trace captures consumption, surplus, storage in whole nutrients, effective growth, box size, ordered growth events and final population, plus requested message keys. Growth refreshes run the original support and tile-yield calculations. Population-zero starvation stops immediately before the base removal call. [Shared growth inputs and units](../base_lifecycle/growth.md)

The size-three cases with 39 and 40 initial nutrients both measure a threshold of 40. At 39 the city ends at size three with 41 stored. At 40 it reaches size four, resets storage, recalculates its map yield, and ends with −7 stored. At size one with −3 stored, zero intake and no objective protection, the original requests STARVE, records the loss and reaches base removal.

The 856 age and riot fixtures enter `0x50AC50` with supplied mood totals and prior state bits. Their outputs include ordered popup keys and entry into the riot handler immediately after its flag write. The 100 common Stockpile Energy fixtures run the energy calculation from `0x501522` to `0x501555` with Classic's queue item −38. They report the resulting economy balance in credits. The 200 expansion fixtures with an installed Planetary Energy Grid remain edition-specific. The 384 Colony Pod cases run the plan and population check at `0x50667D`, reading resulting storage, population and the base-removal request. Later riot damage, actual colony-base deletion, treasury settlement and rendered notifications are outside these endpoints.

## Verification

The shared PE runner checks the executable SHA-256 and edition before importing either emulator dependency. The recorder compares the complete outputs and metadata from two independent processes. Each case restores a CPU and writable-memory snapshot, and each contract has a separate runtime and baseline. The asset-free tests pin the complete observation-array digest, regenerate and validate the inputs, and check rank, energy, population, facilities, project relocation and acquisition witnesses. [Adapter](lifecycle.py) · [Asset-free tests](../test_classic_smac_ub_lifecycle_original.py) · [Edition matrix](edition-diff-ub.md)
