# Garrison support and citizen mood

`economy.garrison_support_psych.v1` measures how a single synthetic garrison affects its home base’s mineral support bill and citizen mood. Each case starts with a fresh fixture in the GOG Alien Crossfire 2.0 executable (SHA-256 `01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf`). It calls `base_support` at 0x004E9550 and then `base_psych` at 0x004EA540, retaining the state produced by the first call for the second. Both routines return to the adapter.

## Inputs

| Field | Accepted values and meaning |
|---|---|
| `population` | 1–16 residents of the selected base. All are nonspecialists. |
| `support`, `police`, `talent` | Integer pending faction social ratings. SUPPORT and POLICE range from −6 to +6. TALENT ranges from −4 to +4. |
| `difficulty` | Integer difficulty from 0 (Citizen) to 5 (Transcend). |
| `psych` | 0–80 whole psych output points already available at the base. |
| `faction_base_count` | 1–96 in the faction's base-count statistic used by mood processing. Only the selected base has a fixture record. |
| `units` | Ordered list of 0–16 vehicle slots. Each entry is `infantry`, `police_infantry` (Non-Lethal Methods), `clean_infantry` (Clean Reactor), or `aircraft`. Repetitions are permitted. |
| `facilities` | Distinct installed buildings chosen from `recreation_commons`, `hologram_theatre`, `paradise_garden`, `research_hospital`, `punishment_sphere` and `brood_pit`. |

Faction 1 is human. Base 0 occupies (0, 0) on a synthetic 4×4 map, owns its square and serves as home base for the entire stack. Infantry use a synthetic land chassis and defensive plan. Aircraft use a synthetic air chassis and offensive plan. Vehicles begin with clear state flags. The fixture fixes the map-area square-root statistic at 56, EFFIC at zero, no nerve stapling, no assimilation, no faction-specific psych bonuses and no secret projects. The base count and map-area statistic are independently supplied inputs to these helper calls. No full empire is constructed.

## Outputs

| Field | Observation and units |
|---|---|
| `support_eligible_units` | Number of vehicles counted for support by the original. |
| `charged_units` | Number charged support this turn. Together with the eligible count this identifies how many eligible units the base supports for free. |
| `upkeep_minerals` | Whole minerals of unit support charged to the base per turn. |
| `pacifism_units` | Original unit counter used for pacifism. A count of vehicles and the number of resulting drones are separate observations. |
| `vehicle_state_flags` | One integer state bitfield after both calls for each input vehicle, in input slot order. |
| `psych_rows` | Five original intermediate rows in display order. Each holds integer citizen counts named `talents`, `drones` and `superdrones`. Superdrones are included in the drone count. |
| `final` | The three citizen counts read independently from the base record after mood processing returns. |

The five rows show the initial population and faction conditions, then psych spending, facilities, police or pacifism, and the final citizen state after the remaining adjustments. Effects can occur at different stages. For example, Punishment Sphere can clear the final row even when the previous row still contains drones.

The 1,048 distinct cases vary SUPPORT against population and roster length, move a Clean Reactor unit through each position in a stack, and cross POLICE with mixed rosters and Brood Pit presence. They also cover all six difficulty levels, psych-spending boundaries, positive and negative TALENT, faction base-count thresholds and all 64 facility subsets at two psych levels. The original evidence is in `observations/smacx-gog-2.0-economy-garrison.json` relative to the behavior-test root.

The scope ends at base support and citizen counters. Terrain yields, assignment of home bases or specialists, deployed and foreign units, convoys, actual treasury or production posting, riot and golden-age transitions, and facility or project construction are outside this contract.
