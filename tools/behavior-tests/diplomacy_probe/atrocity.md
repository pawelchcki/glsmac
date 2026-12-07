# Two-party atrocity penalties and faction reputation

`diplomacy.two_party_atrocity.v1` records the state after one call to
`atrocity` or `major_atrocity`. Ordinary events can enter the original major
event helper during that call. A final `reputation(actor, victim)` call uses
the actor's observed post-event integrity blemishes and declared gifts to the
victim. The 842 cases cover all six difficulty levels, both sides of the
escalation boundaries, sanction duration, standing limits, prior accusations,
charter votes and every ordered pair of faction slots.

## World and inputs

Only the actor and victim are alive. The victim is the current player and a
human-controlled faction. The actor has the expansion's alien faction rule.
Expansion is enabled. All other factions have zero relationship flags towards
the actor. This world lets both event functions finish through native returns,
including sanction accumulation and message-parameter formatting.

| Input | Meaning |
| --- | --- |
| `actor`, `victim`, `actor_human` | Distinct slots 1–7 and the actor's human-control bit, independent of species. |
| `event` | An ordinary or a direct major atrocity with a named victim. |
| `skip_initial_check`, `skip_species_check` | The two boolean arguments to the ordinary event. Direct major calls take only the two faction IDs. |
| `repeals`, `reinstatements` | Independent counts of successful charter proposal types, each 0–10. |
| `sunspots` | Remaining sunspot duration, 0–20 turns. |
| `difficulty` | Actor's native difficulty, 0–5. |
| `actor_status`, `victim_status`, `victim_agenda` | Unsigned 32-bit words. Each faction's status is directed towards the other. The agenda is the victim's towards the actor. |
| `atrocities`, `major_atrocities` | Initial actor event counts, 0–50 and 0–20 respectively. |
| `blemishes`, `gifts` | Initial actor integrity blemishes, 0–101, and directed gifts to the victim, 0–110 native points. The ranges include values just beyond the reputation ceiling. |
| `sanctions` | Actor's existing economic sanctions, 0–1,000 turns. |

## Observations

The result contains the actor's post-event `atrocities`, `major_atrocities`,
`blemishes` and `sanctions`, the victim's `victim_status`, `victim_agenda` and
`victim_player_flags` (initially zero), plus `reputation` as a signed helper
return. The numeric message parameter `notice_turns_slot` starts at −1 and is
read back after the event. The original routines for string and number
substitution run with synthetic faction names. Display windows, third-party
contacts or war declarations, and the downstream effect of sanctions on
individual bases' trade income are outside this fixture.

At difficulty 3, with 31 existing sanction turns and 19 prior atrocities, one
forced ordinary event recorded 20 atrocities, 231 sanction turns and 200 in the
notice slot. Starting with 20 prior atrocities instead recorded 21 atrocities,
one major atrocity, 31 sanction turns and −1 in the notice slot. In a separate
charter pair the victim's relationship and agenda updated under either vote
outcome. The actor's sanctions rose from 40 to 90 with the charter in force and
stayed at 40 when repeals exceeded reinstatements.

[Generator](../generate_diplomacy_probe_atrocity.py) · [Inputs](../cases/diplomacy-probe-atrocity.json) · [Original observations](../observations/smacx-gog-2.0-diplomacy-probe-atrocity.json)
