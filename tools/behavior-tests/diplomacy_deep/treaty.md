# Bilateral treaties, third-party intervention and diplomatic contact

`diplomacy.bilateral_treaty_transitions.v1` contains 2,626 repeat-two original GOG Alien Crossfire 2.0 cases. The suite measures individual negotiation decisions and their state changes in independently restored fixtures.

| Cases | Contract | What the original supplies |
| ---: | --- | --- |
| 1,104 | Bilateral action sequences | Directed status, agenda, conflict counters, spoke turns, faction reputation and the ambience flag word after every call |
| 362 | Surrender evaluation | Eligibility, hostility, pact count and aggregate ally might, tribute demand and friction |
| 648 | Pact intervention | All changed directed relationships and ordered calls to notify allies after an attack |
| 108 | Refused-demand escalation | Whether the negotiation escalates to vendetta, with relationship and current-conflict counters for both parties |
| 84 | Unmet commlink | Blocked contact return, selected target word, notification key and duration |
| 320 | Language and speaking invitations | Language refusal, cached decisions, invitation response and caption state |

## Treaty sequence fixture

Each sequence starts from two asymmetric relationship records. Steps call the original `treaty_on`, `treaty_off`, `agenda_on`, `agenda_off` or silent `pledge_truce`. A reverse step swaps the two arguments. Every output pair always follows the input order. Status and agenda are unsigned 32-bit masks. The two combat fields record scores for the current conflict. The signed spoke fields are the most recent recorded communication turns, with −1 representing no prior contact. Reputation is the signed counter belonging to each faction. The ambience word is measured with audio disabled and the diplomacy window hidden.

The generator includes individual bits, combinations with unrelated bits, already-applied actions, both directions, every ordered pair of playable slots and a current player outside the pair. For example, on turn 1,000 the first silent truce in `truce-1-7-player-1` changed the spoke pair from [−1, 1] to [1000, 1]. After a pact and a vendetta in the reverse direction, both combat counters were zero. A second truce in that reverse direction yielded spoke turns [1000, 1000]. These records complement the existing directed `set_treaty` probes.

## Surrender and pact intervention

The surrender mode runs `diplomacy_check(1, 2, 0)` to return with human slot 1 first in the might ranking and slot 2 as its opponent. The fixture varies turn, aggregate base count, military strength, two might values, the opponent's rank, relationship and agenda, and zero to two pact allies. Slots 3 and 4 are available allies worth 5 might each. The fixture supplies faction aggregates directly and keeps the separate base and vehicle lists empty. `can_surrender` is the negotiation eligibility flag. It leaves the acceptance of a surrender proposal and any subsequent pact outside the contract.

With opposing might 20, rival rank 5 and military strengths [11, 10], player might 59 yielded no surrender and 60 yielded eligibility. With one rival ally worth 5, the observed boundary moved from 64 to 65. At player might 75 and two rival allies the option was unavailable.

The intervention cases enter `intervention(defender, attacker)` at `0x50BA50` after the cause of the attack is established. They vary who is alive, human and viewing the map, the identity of both combatants, and every third party’s directed status toward them. The world is at turn 137 with the diplomacy window hidden and audio disabled. For each of seven source factions and all eight target slots, the adapter records exactly the changed status, spoke turn, current-conflict score or directed counter field. The popup callback captures the original key and the synthetic ally noun published by the original to the first substitution slot. In one human-attacker case, four allies declared vendetta, each assigned a directed counter of 50, and four `AIDSTHEM` notices appeared in slot order. The original also distinguishes the defender's `AIDSUS` notice. The pre-attack combat and path to the intervention call are outside this fixture.

## Refused demands and unmet commlinks

Refused-demand cases enter the original negotiation at `0x55586D`, after caller state has established hostility and the refusal decision. The active human player is 1, the rival is 2 and the current turn is 100. Inputs vary the directed truce, treaty, vendetta and want-to-talk bits and the cached last-spoke turn. The original reads the fixture and either continues at one of two program points or completes its vendetta-setting call. The adapter stops before the next caption and records both directed statuses and combat counters. A refused demand with player-to-rival status 12 (commlink and truce) escalated even with no previous spoke turn. With a bare commlink and the same rival status, the zero-to-one spoke-turn boundary changed the result. These are negotiation decisions. Automatic passage of turns and truce expiration are outside the fixture.

The unmet-commlink cases invoke `commlink_attempter` with the original unmet-target marker for each ordered pair. For every pair the living target yielded `NOTMETYET` and the eliminated target yielded `ERADICATED`. The presentation callback received a duration of 5,000 milliseconds. These calls observe the notification request. Rendered text, graphics, network transport and audio timing remain outside the recording.

## Language eligibility and speaking invitations

The 320 `contact` cases enter `wants_to_speak` at its original function entry. Slot 1 is the active human faction, slot 2 is the counterpart, and both are alive on turn 20 in an offline fixture with zero bases and vehicles. Cases cross every assignment of the alien trait and ownership of Social Psych (row 4) and Progenitor Psych (row 78) for the two parties. The three masks use bit N for slot N. The synthetic tech rows have no prerequisites. The game RNG begins at 1.

A fresh invitation, an already-pending affirmative mode and both cached decisions exercise the order of the language and invitation checks. For a fresh question the fixture supplies button index 0 or 1 to the actual game's decision branch. `buttons_used` reports whether the original requested the choice. The adapter records the final caption-off flag, caption mode and contact target. The two language-refusal exits and the cached-decision exit capture EAX at the function's return instruction. A fresh or pending decision instead stops at `invitation_dispatch`, immediately before a positive caption mode may start the introduction. Its `return_value` is null. The CRT thread block and presentation services supply storage, timer, window layout, portrait and button input. AI timing of a contact attempt, the introduction and the subsequent negotiation are outside this operation.

See the [case matrix](../cases/diplomacy-deep-treaty.json) and the [repeat-two observations](../observations/smacx-gog-2.0-diplomacy-deep-treaty.json).
