# Social engineering recommendations and policy scores

`ai.social_policy_recommendation.v1` has 1,141 cases and 39,013 observed comparisons. Each case calls the GOG SMAX 2.0 `social_ai` function at `0x005B4790` once for a computer faction, with a pointer to a four-model recommendation buffer. The original evaluates combinations, consults its technology and social-rating helpers, and fills the buffer. This call form asks for a recommendation. Automatic adoption, payment of upheaval costs, prototype redesign after adoption, stock faction balance and multi-turn play are outside the contract.

## Inputs

| Input | Meaning |
| --- | --- |
| `slot` | Computer faction slot 1–7. The rival occupies slot 1, or slot 2 when the actor occupies slot 1. |
| `priorities` | Four 0/1 switches, in Growth, Tech, Wealth and Power order. The ordinary recommendation passes them as query arguments and stores them in faction state. |
| `fight` | Stored faction aggression, −1, 0 or +1. |
| `focus_rating` | Zero for an ordinary recommendation. Values 1–10 use the rating-focused recommendation query and the stored faction priorities. They select Efficiency, Support, Talent, Morale, Police, Growth, Planet, Probe, Industry or Research respectively. |
| `agenda`, `opposition` | Zero for absent. Values 1–12 enumerate non-default models, three per category, in Politics, Economics, Values and Future Society order. These set the faction's preferred and forbidden model fields independently. |
| `current` | Four native model IDs, 0–3 per category, copied into the actor's current and pending choices. A current model may lack its synthetic technology. |
| `known_tech_mask` | Bit 0 grants synthetic tech 1, continuing through bit 11 for tech 12. Each non-default model requires its matching tech. Each tech has two empty prerequisites. |
| `population` | Population of each of the actor's one to three bases, in citizens. Generated sizes include 1, 3, 5, 6, 7, 8, 14, 15 and 32. The rival owns one size-six base. |
| `relation` | No contact, contacted truce, treaty, pact with treaty, or vendetta, assigned in both directions. |
| `rival_mind_control_total` | Rival's accumulated native mind-control count, 0–24. The contract supplies this faction statistic directly. |

The actor and rival have ranks 3 and 4 and research rankings of 12 and 20. Both use difficulty 3. Bases occupy land region 1 on a 4×4 staggered map, with population limits of 7 and 14, empty facility sets, no projects and no temple landmark. The actor has four regional combat units in the planning counters. Upkeep values are fixed synthetic faction statistics, including the eight support-mineral entries, the 8×9 psych table and nine efficiency-loss entries. The adapter supplies the fixture memory layout. It restores the CPU, stack and writable image sections before each case.

## Policy table

The default model in each category has zero effects. The other model slots use these fictional rule effects, in signed social-rating units. The same rules apply to every case.

| Category | Model 1 | Model 2 | Model 3 |
| --- | --- | --- | --- |
| Politics | +2 Support, +1 Police | +3 Growth, −2 Support | +2 Efficiency, −1 Morale |
| Economics | +3 Economy, −2 Police | +2 Industry, −2 Efficiency | +3 Planet, −1 Growth |
| Values | +4 Research, −2 Probe | +2 Industry, +1 Economy | +3 Morale, +1 Support |
| Future Society | +3 Police, −1 Industry | +2 Efficiency, +2 Probe | +3 Talent, +1 Growth |

## Outputs and recording

`recommended` holds the four native model IDs read from the caller's output buffer. Each `scores` row holds the combination number and signed original score as it reaches the final comparison in the executable. Bits 0–1 of the combination number encode Politics, bits 2–3 Economics, bits 4–5 Values, and bits 6–7 Future Society. The read-only observer at `0x005B5472` retains comparison order and ties. Filtered-out combinations have no comparison row. Scores are in the chooser's own units.

The decision and its in-game dependencies run in the pinned executable. The non-input event pump also runs. Its Windows `USER32.PeekMessageA` queries see an empty message queue, with no windows or sound device. The adapter checks the caller before returning the Windows result. The contract observes no UI interaction or turn scheduling.

The matrix contains 445 technology and preference cases, 384 combinations of priorities, aggression, population and war state, 120 rival-relation cases, 72 paired agenda/opposition cases and 120 rating-focused queries. The largest evaluations reach all 256 combinations. With all three Politics technologies available, current model zero, and no agenda, Politics models 0 and 1 both scored −33 and the original recommended model 1. Under a vendetta in the all-technology slot-1 fixture, raising the rival's mind-control count from 0 to 24 changed the recommendation from [1, 3, 1, 1] to [1, 1, 3, 2]. The same count under a pact yielded [1, 3, 1, 1].
