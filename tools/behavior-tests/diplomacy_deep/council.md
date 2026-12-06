# Council proposals, votes and purchase terms

`diplomacy.council_agenda_votes_and_terms.v1` has 2,824 cases. Each begins with seven living factions, one synthetic base per faction, no completed projects, expansion rules enabled and an explicitly selected caller, turn and governor. Population is in citizens. Slots 1 through 7 identify the players. All three operations run instructions from the pinned Alien Crossfire executable.

## Agenda and selection

794 cases enter the proposal loop of `call_council` after the human caller has obtained permission to convene. The ten named resolution IDs follow the original menu order. The eleventh definition slot is reserved. The fixtures vary prerequisite IDs, the caller's ownership bits, prior passage counts, diplomatic victory, game completion, governor, population rank and living aliens. Prerequisite −1 means no requirement and −2 disables a definition. The synthetic tech IDs intentionally allow the same resolution to be tested with different prerequisites.

The adapter captures each ID delivered to the list widget. The text service supplies a placeholder label, and the simulated user selects the requested resolution if the widget offered it, cancelling otherwise. The recorded result distinguishes an empty list, cancellation, an alien objection, the caller's cooldown, the resolution's cooldown and acceptance at the dispatch boundary. `last_call`, `last_proposal`, `interval` and `turn` are integer turns. `override` sets the paired game-state flags used by the human editor/omniscience bypass. Cases include both sides of the governor's half interval, and 19, 20 and 21 turns since the same resolution.

| ID | Resolution |
| ---: | --- |
| 0 | Elect Planetary Governor |
| 1 | Unite Behind Me as Supreme Leader |
| 2 | Salvage Unity Fusion Core |
| 3 | Global Trade Pact |
| 4 | Repeal Global Trade Pact |
| 5 | Launch Solar Shade |
| 6 | Increase Solar Shade |
| 7 | Melt Polar Caps |
| 8 | Repeal U.N. Charter |
| 9 | Reinstate U.N. Charter |

For example, the Unity salvage proposal is listed in three otherwise identical turn-100 fixtures. When the caller last acted on turn 81, the caller gate blocks it. Moving that turn to 80 passes the first gate, but a prior salvage proposal on turn 81 still blocks it. With both previous events on turn 80 it reaches dispatch.

## AI preference and ballot

572 cases call the complete `wants_prop` and `council_get_vote` helpers for **every** faction. Each voter returns a signed preference toward the specified proposer or gubernatorial candidate and its independently computed ballot. Resolution ballots use −1 for yes, −2 for no and −3 for abstain. A governor ballot may name a playable slot or abstain. The governor preference is for the nominated slot, while the actual governor ballot considers the field of candidates.

Cases vary directed relationships toward the caller, prior commitments, AI fight and four priority settings, technology-derived commerce bonuses, turn and governor. Each synthetic base occupies one of seven consecutive tiles in doubled horizontal coordinates. The `coast` vector supplies the seven tile altitude classes (0–4); the adapter writes the class into the terrain record. Two synthetic weapon-related prerequisite technologies have independent faction ownership masks. A commitment of zero leaves the vote open. The non-governor commitment cases exercise yes, no and abstain. The governor commitment cases supply a candidate slot.

## Vote purchase

1,458 cases enter `buy_council_vote` after conversation initialization, with a specific buyer, seller, requested yes/no vote or governor candidate and zero to four technologies offered by the buyer. Each offered technology has a synthetic four-weight row. The original executes its own preference and trade valuation calls and can retain or clear each offer slot. The fixtures vary the buyer's credits, each party's total energy surplus and facility maintenance, the seller's fear and fight settings, the governor, turn and directed status toward the buyer. The four entries in `finance` are buyer surplus, buyer maintenance, seller surplus and seller maintenance. No prior purchase commitment is active. The interactive wait-loop flag is clear.

The adapter records a hostile-relations exit, the request to vote for the seller in an election, a refusal, or terms just before the original formats the dialog. Terms contain the energy price in credits, the requested ballot after negotiation and the four resulting technology IDs in order (−1 denotes an unused slot). Refusal has a null price and no offer slots. At turn 1 in the four-technology bundle matrix, the 75-credit buyer receives a quote of 14 and three retained technology slots. At 100 credits, the quote is 18 and all four slots survive.

The contract ends before a Council meeting opens, final votes are tallied, a vote purchase is confirmed or any payment or technology changes hands. Network sessions, the initial right to convene and the consequences of enacting each resolution are outside this suite. [Election weights and candidate eligibility](../diplomacy_probe/council-contract.md)
