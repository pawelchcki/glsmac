# Bilateral diplomacy, Planetary Council and probe pricing

`chained_scenarios.diplomacy_council.v1` contains 576 sequences of 32 original-executable checkpoints each. The same Alien Crossfire memory image holds the treaty, atrocity, conversation, Council, unit and base state throughout a sequence. The adapter restores the whole emulator between cases and writes each world's inputs before the first quote. The only later fixture writes set up stack frames and call arguments. [Synthetic inputs](../cases/chained-scenarios-diplomacy-council.json) · [Repeat-2 observations](../observations/smacx-gog-2.0-chained-scenarios-diplomacy-council.json)

## World and inputs

All seven factions are alive on turn 100, with one base per faction. Actor 1 has the alien trait and a probe unit in its base. Victim 2 is the human Council caller and owns the target base at (2, 0). Its treasury holds 500 credits and its separate market valuation field is 180. The other five factions initially have no relationship with the actor. There are no built projects, Headquarters, garrisons at the target, vote bonuses or incumbent governor. Map coordinates use doubled horizontal units. The game RNG starts at 1.

| Independent input | Recorded values |
| --- | --- |
| Treaty action from actor to victim | Remove treaty, reapply treaty, add pact. Both parties begin with commlink and treaty bits set. |
| Event | Forced ordinary atrocity against the victim, or direct major atrocity. The ordinary call enables both override arguments. |
| Actor history | 19 or 20 ordinary atrocities, zero major atrocities and 31 sanction turns at difficulty 3. |
| Charter history | Zero or one repeal, zero reinstatements. The event and the subsequent proposal list use the same history. |
| Friction delta | −11 or +6 from victim toward actor. Stored and conversation-cache friction both start at 8, with the cache set to the same directed pair. |
| Requested proposal | 2 (Unity salvage), 8 (repeal Charter) or 9 (reinstate Charter). The user requests the named row when available and cancels otherwise. |
| Target population | 4 or 12 citizens. Factions 1 and 3–7 have 7, 5, 6, 3, 4 and 1 citizens respectively. |
| Probe technology | Actor lacks or owns one synthetic technology with the improve-probe flag. Stored unit morale is 2 and actor social PROBE is +1. |

Every row occurs in the full Cartesian product. Both Python booleans and integers have strict input types.

## Checkpoints

| Call order | What the adapter reads |
| --- | --- |
| 1–3 | Direct mind-control quote for base 1, treaty transition, second quote for the same base. Each quote calls `mind_control` at `0x59EA80` with buyer 1 and mode zero. The transition records ambience and both parties' directed status, agenda, conflict counter and last-spoke turn. |
| 4 | `atrocity` at `0x55EEE0` or `major_atrocity` at `0x55F450` runs to return. Readbacks include event counts, integrity blemishes, sanctions and notice turns, victim flags, both directed relationship records, and each playable slot's status towards and from the actor and agenda towards the actor. The adapter captures the ordered localization keys of any major-atrocity notices. |
| 5–8 | `cause_friction` writes the live relationship and cache. `get_mood` receives the observed cache value. Two `get_patience` calls read the mutated relationship in opposite directions, starting with the victim as owner. Mood and patience are signed native helper returns. |
| 9–29 | For each faction in slot order, `council_votes`, `eligible` and `wants_prop` return vote weight, election eligibility and signed gubernatorial preference toward faction 2. Each return has its own checkpoint. |
| 30 | The human proposal loop at `0x52CDB4` reads the same world and Charter history. The adapter collects the proposal IDs sent to the list widget and the native selection decision at the exit from the menu checks. |
| 31–32 | `morale_veh` at `0x5C0E40` reports effective morale for the actor's probe. The adapter also reads its stored morale. A third direct mind-control quote in energy credits reads the surviving relations, which are recorded again. |

Bilateral pairs are ordered actor-to-victim then victim-to-actor. Status and agenda are unsigned 32-bit words. Conflict counters and communication turns retain their signed representation. The Council menu has three presentation boundaries for row labels, row insertion and selection. Its caller has already convened a meeting. The major-atrocity notice callback records the key only from the verified notification call site at return address `0x55F733`. The game ignores that callback's return. The fixture covers the decision to list a resolution and the price quoted for a base. Ballot casting, ratification, mission resolution, ownership transfer, rendering, sound and elapsed UI time are outside the contract.

## Witnesses

- In the population-12 ordinary-event case with 19 prior atrocities, Charter in force and a +6 friction change, adding a pact took the quote from 1,404 to 2,808 credits. After the atrocity the final quote was 5,616. Reapplying the existing treaty kept the middle quote at 1,404 and yielded a final quote of 2,808. The actor's later governor-preference score changed from −2 in the treaty case to 0 in the pact case.
- Increasing the prior count alone from 19 to 20 triggered one major atrocity, five notice requests and new directed status words for all five other factions. The ordinary case instead recorded a 200-turn notice and 231 turns of sanctions.
- One previous Charter repeal kept sanctions at 31 and replaced resolution 8 with resolution 9 in the later menu. The explicit request for 8 then ended in cancellation.
- At population 4 the victim returned four votes and zero eligibility. At population 12 it returned twelve votes and eligibility one. Giving the actor the improve-probe technology raised its effective probe morale from 3 to 4 while stored morale stayed 2.

The recorder uses the existing fingerprint-gated `BaseRuntime` and the Council world's presentation and setup helpers from harness revision `0d33dcb1cdcf353f2af69227d5df3c835e0c49fe`. Verified paths for the component calls are documented in the [bilateral treaty](../diplomacy_deep/treaty.md), [atrocity](../diplomacy_probe/atrocity.md), [friction](../diplomacy_probe/friction.md), [Council](../diplomacy_deep/council.md), [election](../diplomacy_probe/council-contract.md), [probe morale](../diplomacy_probe/morale.md) and [base pricing](../diplomacy_probe/pricing.md) contracts. [Generator](../generate_chained_scenarios_diplomacy_council.py) · [Adapter](diplomacy_council_original.py) · [Asset-free tests](../test_chained_scenarios_diplomacy_council_original.py)
