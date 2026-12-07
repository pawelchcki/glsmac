# Classic and Alien Crossfire chained checkpoints

The comparison pairs cases by ID and verifies their contract and typed inputs. Each checkpoint is compared at its position in the cascade, including every nested array, field name, value and JSON type. Council queries with the same step name retain their individual positions. Both editions have repeat-2 recordings.

| Suite | Paired cases | Cases equal throughout | Paired checkpoints | Equal | Different |
| --- | ---: | ---: | ---: | ---: | ---: |
| [economy](#economy) | 432 | 432 | 5,184 | 5,184 | 0 |
| [combat](#combat) | 432 | 432 | 3,888 | 3,888 | 0 |
| [diplomacy](#diplomacy) | 576 | 0 | 18,432 | 16,632 | 1,800 |
| [lifecycle](#lifecycle) | 768 | 768 | 11,520 | 11,520 | 0 |
| **Total** | **2,208** | **1,632** | **39,024** | **37,224** | **1,800** |

## Economy

[Classic cases](../cases/classic-smac-chain-economy.json) · [Classic recording](../observations/smac-gog-classic-chain-economy.json) · [SMAX cases](../cases/chained-scenarios-economy.json) · [SMAX recording](../observations/smacx-gog-2.0-chained-scenarios-economy.json)

| Position | Checkpoint | Equal | Different |
| ---: | --- | ---: | ---: |
| 1 | `switch_quote` | 432 | 0 |
| 2 | `switch_payment` | 432 | 0 |
| 3 | `policy_ratings` | 432 | 0 |
| 4 | `hurry_quote` | 432 | 0 |
| 5 | `hurry_payment` | 432 | 0 |
| 6 | `energy_split` | 432 | 0 |
| 7 | `energy_facilities` | 432 | 0 |
| 8 | `energy_final` | 432 | 0 |
| 9 | `support` | 432 | 0 |
| 10 | `radius_scan` | 432 | 0 |
| 11 | `minerals` | 432 | 0 |
| 12 | `psych` | 432 | 0 |

SHA-256 of the keyed case inputs and of each edition's keyed checkpoint outputs.

- Paired inputs `00d99a7308b8deeed786768da641a8c3ed7c4f42577a99c6bec6e69136c964b6`
- Classic outputs `654f5ac3ea7fb60610acbebc1259d091194ec7f1084470c436bb0cbdb6a535ee`
- SMAX outputs `654f5ac3ea7fb60610acbebc1259d091194ec7f1084470c436bb0cbdb6a535ee`

## Combat

[Classic cases](../cases/classic-smac-chain-combat.json) · [Classic recording](../observations/smac-gog-classic-chain-combat.json) · [SMAX cases](../cases/chained-scenarios-combat.json) · [SMAX recording](../observations/smacx-gog-2.0-chained-scenarios-combat.json)

| Position | Checkpoint | Equal | Different |
| ---: | --- | ---: | ---: |
| 1 | `selection` | 432 | 0 |
| 2 | `strength` | 432 | 0 |
| 3 | `weights` | 432 | 0 |
| 4 | `rounds` | 432 | 0 |
| 5 | `promotion` | 432 | 0 |
| 6 | `elimination` | 432 | 0 |
| 7 | `monolith` | 432 | 0 |
| 8 | `effective_morale_slot_0` | 432 | 0 |
| 9 | `effective_morale_slot_1` | 432 | 0 |

SHA-256 of the keyed case inputs and of each edition's keyed checkpoint outputs.

- Paired inputs `592ec7b3b47ec77a5ef5d8888e4abbe6a0e5fe9fcd5a6793edf37259ebf9e0c4`
- Classic outputs `1334aa201ccdf96308acfbf71207c1ee41224c638723d67015f3e914968602f8`
- SMAX outputs `1334aa201ccdf96308acfbf71207c1ee41224c638723d67015f3e914968602f8`

## Diplomacy

[Classic cases](../cases/classic-smac-chain-diplomacy.json) · [Classic recording](../observations/smac-gog-classic-chain-diplomacy.json) · [SMAX cases](../cases/chained-scenarios-diplomacy-council.json) · [SMAX recording](../observations/smacx-gog-2.0-chained-scenarios-diplomacy-council.json)

Faction 1 has the alien trait in the SMAX fixture. Classic uses human-species factions in all seven slots. Position 4 captures Classic's ordinary sanction notice `ATROCITY`. Positions 9 and 10 query faction 1's vote weight and eligibility, and positions 16 and 19 query factions 3 and 4 for eligibility. The sanction amounts and final probe quotes agree for these inputs. [Diplomacy contract](diplomacy.md)

| Position | Checkpoint | Equal | Different |
| ---: | --- | ---: | ---: |
| 1 | `opening_quote` | 576 | 0 |
| 2 | `treaty` | 576 | 0 |
| 3 | `treaty_quote` | 576 | 0 |
| 4 | `atrocity` | 504 | 72 |
| 5 | `friction` | 576 | 0 |
| 6 | `mood` | 576 | 0 |
| 7 | `patience` | 576 | 0 |
| 8 | `patience` | 576 | 0 |
| 9 | `vote_weight` | 0 | 576 |
| 10 | `election_eligibility` | 0 | 576 |
| 11 | `governor_preference` | 576 | 0 |
| 12 | `vote_weight` | 576 | 0 |
| 13 | `election_eligibility` | 576 | 0 |
| 14 | `governor_preference` | 576 | 0 |
| 15 | `vote_weight` | 576 | 0 |
| 16 | `election_eligibility` | 288 | 288 |
| 17 | `governor_preference` | 576 | 0 |
| 18 | `vote_weight` | 576 | 0 |
| 19 | `election_eligibility` | 288 | 288 |
| 20 | `governor_preference` | 576 | 0 |
| 21 | `vote_weight` | 576 | 0 |
| 22 | `election_eligibility` | 576 | 0 |
| 23 | `governor_preference` | 576 | 0 |
| 24 | `vote_weight` | 576 | 0 |
| 25 | `election_eligibility` | 576 | 0 |
| 26 | `governor_preference` | 576 | 0 |
| 27 | `vote_weight` | 576 | 0 |
| 28 | `election_eligibility` | 576 | 0 |
| 29 | `governor_preference` | 576 | 0 |
| 30 | `proposal` | 576 | 0 |
| 31 | `probe_morale` | 576 | 0 |
| 32 | `mind_control` | 576 | 0 |

Each field count is the number of cases differing at that position. A wildcard groups array indices. Each witness gives the exact index where applicable.

| Position | Differing field | Cases | Witness case and path | Classic | SMAX |
| ---: | --- | ---: | --- | --- | --- |
| 4 | `$["notices"].length` | 72 | `add_pact-ordinary-n19-r0-d-11-p2-pop12-tech0` `$["notices"].length` | `1` | `0` |
| 9 | `$["votes"]` | 576 | `add_pact-major-n19-r0-d-11-p2-pop12-tech0` `$["votes"]` | `7` | `0` |
| 10 | `$["eligible"]` | 576 | `add_pact-major-n19-r0-d-11-p2-pop12-tech0` `$["eligible"]` | `1` | `0` |
| 16 | `$["eligible"]` | 288 | `add_pact-major-n19-r0-d-11-p2-pop4-tech0` `$["eligible"]` | `0` | `1` |
| 19 | `$["eligible"]` | 288 | `add_pact-major-n19-r0-d-11-p2-pop12-tech0` `$["eligible"]` | `0` | `1` |

SHA-256 of the keyed case inputs and of each edition's keyed checkpoint outputs.

- Paired inputs `65e5f42b8227a9bfac84decede0e1b03f4316cf3d9d7cf105a03254d619c4b4b`
- Classic outputs `f941fd67b0bc941786546174100b7cf6a09798a22e116d715bf761536a91f50c`
- SMAX outputs `27f76eac129bbdb79fd4d7c0030b0a57a0b0b8a669505ee15ae56732053455c7`

## Lifecycle

[Classic cases](../cases/classic-smac-chain-lifecycle.json) · [Classic recording](../observations/smac-gog-classic-chain-lifecycle.json) · [SMAX cases](../cases/chained-scenarios-base-lifecycle.json) · [SMAX recording](../observations/smacx-gog-2.0-chained-scenarios-base-lifecycle.json)

| Position | Checkpoint | Equal | Different |
| ---: | --- | ---: | ---: |
| 1 | `tile_nutrients` | 768 | 0 |
| 2 | `tile_minerals` | 768 | 0 |
| 3 | `tile_energy` | 768 | 0 |
| 4 | `satellites` | 768 | 0 |
| 5 | `worked_land` | 768 | 0 |
| 6 | `nutrients` | 768 | 0 |
| 7 | `minerals` | 768 | 0 |
| 8 | `specialists` | 768 | 0 |
| 9 | `stockpile_entry` | 768 | 0 |
| 10 | `stockpile_exit` | 768 | 0 |
| 11 | `psych` | 768 | 0 |
| 12 | `growth` | 768 | 0 |
| 13 | `happiness` | 768 | 0 |
| 14 | `plunder_quote` | 768 | 0 |
| 15 | `captured` | 768 | 0 |

SHA-256 of the keyed case inputs and of each edition's keyed checkpoint outputs.

- Paired inputs `b23fc7a27c46e09595525a24c77d8812d35dbab0c8b13c2ebbbf0dbf60463a45`
- Classic outputs `3beb5487f96295a1e68f974db5c62a41e6cca090db29b7442e7118f32d676313`
- SMAX outputs `3beb5487f96295a1e68f974db5c62a41e6cca090db29b7442e7118f32d676313`
