# A Classic dispute through the Council and probe quotes

Each of the 576 cases follows 32 checkpoints in one Classic memory image. The case IDs, inputs, checkpoint order and field units pair directly with the SMAX dispute suite. Faction 1 acts against faction 2 on turn 100. All seven playable factions are alive and each owns one base. Faction 2 is the human Council caller and owns the target base at (2, 0), with 500 credits and a market valuation of 180. Faction 1 has a single probe at (0, 0). All projects are unbuilt. Classic has the seven human factions. The SMAX fixture gives faction 1 the expansion’s alien trait. [Paired fixture and input matrix](../chained_scenarios/diplomacy-council.md)

| Checkpoints | Classic execution and readback |
| --- | --- |
| 1–3 | Quote the price of target base 1 in energy credits, call the chosen treaty transition, then quote it again. The treaty checkpoint reads ambience, both signed conflict counters and last-spoke turns, and unsigned status and agenda words. Bilateral arrays put the actor first. |
| 4 | Run the ordinary or major atrocity call to return. Record ordinary and major counts, blemishes, sanctions and notice duration in turns, notice keys, victim flags and relationships for all seven slots. The ordinary call takes Classic’s single override argument. |
| 5–8 | Apply the friction delta. Read the stored and cached friction, pass the cache to the original mood function, and query patience from each party’s perspective. |
| 9–29 | For each of the seven factions in order, query vote weight, eligibility and signed governor preference. |
| 30 | Enter the already-convened proposal menu with the current Charter history. Record proposal IDs sent to the list and the exit reached after selecting the requested ID or canceling if absent. |
| 31–32 | Query probe morale and read stored morale, then quote the target base again and read both surviving directed relations. |

The recorder uses the Classic Council fixture and its three dialog services for labels, row insertion and selection. Two additional presentation callbacks capture the key passed to the ordinary sanction tip or major atrocity popup at verified call sites. Classic code performs the sanction write after the tip returns. The calls, caller stack and fixture addresses are in the [adapter](diplomacy_original.py). The contract ends at a quote. Council ratification, successful probe missions, rendered notices, sound and elapsed UI time are outside its scope.

In the population-12 pact case with 19 prior atrocities, no Charter repeal and a +6 friction change, the three prices are 1,404, 2,808 and 5,616 credits. Classic requests an ordinary sanction tip and records 231 total sanction turns. Raising the prior count to 20 escalates the incident to a major atrocity and produces five notices. Classic gives faction 1 seven Council votes. With target population 4, factions 1 and 4 are eligible. With population 12, factions 1 and 2 are eligible. [Repeat-2 observations](../observations/smac-gog-classic-chain-diplomacy.json) · [Asset-free regressions](../test_classic_smac_chain_diplomacy_original.py)
