# Directed attack preference

`ai_strategy.wants_to_attack.v1` calls the GOG SMAX 2.0 `wants_to_attack` helper at `0x0055BC80` once per case. Its arguments are the assessing faction, the target faction and an optional supporting faction (zero when absent). The only output, `wants_to_attack`, is the original boolean return. No fixture data is writable during execution. This is a question about attacking a particular rival. Declaring a vendetta, choosing an enemy unit, negotiation dialogue and troop movement are outside the contract.

## Factions and relations

`slots` gives three distinct playable faction IDs in actor, target and third-faction order. The actor is always computer-controlled. `human` selects the single human slot and `leader` selects the slot at the top of the global ranking. Each accepts `target`, `third` or `none`. The ranking slot and regional counts are independent fixture inputs. `support` controls whether the third slot is passed as the last argument. Its diplomatic relationships remain present even when that argument is zero. `turn` is the game turn, `intense_rivalry` is the game rule, `team_up` sets the actor's team-up-against-human player flag, and `agenda` sets the actor's directed agenda bit `0x200` for the target.

`links` supplies unsigned 32-bit status words for up to four directed pairs (`actor_target`, `actor_third`, `target_third`, `third_target`). Missing links start at zero. Cases exercise pacts, treaties, truces, commlinks, vendettas, revenge, atrocity victim and surrendered-pact flags, and raw status bits and combinations. Nothing in the fixture automatically mirrors a relationship.

`profiles` optionally assigns fields by faction role. These are synthetic inputs to the original evaluator. Numeric fields below use signed integers.

| Field | Range | Default for the three declared slots |
| --- | --- | ---: |
| `base_count` | 0–128 cached bases | 3 |
| `fight` | −1 to +1 AI fight setting | 0 |
| `difficulty` | 0–5 faction difficulty | 3 |
| `major_atrocities` | 0–12 recorded offenses | 0 |
| `commerce_bonus` | 0–30 tech commerce bonus | 0 |
| `blemishes` | 0–32 integrity blemishes | 0 |
| `morale_pending` | −8 to +8 pending SE morale | 0 |
| `rule_morale` | −4 to +4 faction-rule morale | 0 |
| `best_weapon`, `best_armor` | 0–99 cached component values | 2 |
| `military_strength` | 0–2,000 cached strength units | 0 |
| `alien` | Boolean faction-rule flag | false |

Other faction slots start at zero. When the third faction is simultaneously human, top ranked and passed as a supporter, its cached base count is bounded at four. This keeps the supporting-faction query within the measured small-empire branch of `great_satan`. The original `great_beelzebub` query executes on applicable third-party relationship paths. All calls use original instructions.

## Regional and headquarters inputs

`regions` contains zero to three distinct region IDs in 0–127. Each row supplies separate actor and target counts for combat units (unsigned 16-bit) and bases (unsigned 8-bit), plus an unsigned 16-bit force rating for each of the three roles. Omitted regions start at zero. Cases include adjacent region numbers 62, 63, 64 and 65, competing caches across two regions and balances with and without third-party support.

`headquarters` optionally assigns a region to an actor HQ, target HQ or both. Each supplied HQ has a base with its owner's slot and Headquarters facility on a distinct tile in a two-tile row. Only supplied HQs exist in the base list scanned by the helper. Faction-wide base counts and regional caches are supplied separately, so a recorded assessment can be reproduced without simulating an entire empire.

Every call starts with a fresh zero-filled stack, including the scratch storage the original routine uses while scanning regional maxima. The contract binds that incoming stack condition. Results with arbitrary caller stack history, live empire caches, fleet movement orders and complete war/peace policy remain open.
