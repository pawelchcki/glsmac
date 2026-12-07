# Social policy, treasury and base economy

`chained_scenarios.economy.v1` follows a human faction confirming a policy, hurrying production and recalculating one base in GOG Alien Crossfire 2.0. All 12 checkpoints in a case come from the same Unicorn image. The original code writes the faction's pending models, switch-payment ledger, treasury, 11 pending ratings, accumulated minerals, per-turn outputs, vehicle flags and citizen counters. The runner restores the image once before starting the next case.

## Controlled inputs

The 432 cases cross six four-category policy choices, two difficulty levels (2 and 4), two hurry confirmations, three facility sets, two spending profiles and three garrisons. The model-0 vector starts at zero in all categories, and the original faction-wide ledger starts at zero. There are no innate bonuses or secret projects. The synthetic model-1 rules below are scenario inputs. The vector order is ECONOMY, EFFIC, SUPPORT, TALENT, MORALE, POLICE, GROWTH, PLANET, PROBE, INDUSTRY, RESEARCH.

| Policy category | Model-1 effects in rating points |
| --- | --- |
| Politics | SUPPORT +2, MORALE +1, POLICE +2 |
| Economics | ECONOMY +2, EFFIC −2, PLANET −2, INDUSTRY +2 |
| Values | EFFIC +2, SUPPORT −1, TALENT +1, GROWTH +1, PLANET +1, PROBE −1, INDUSTRY −1, RESEARCH +1 |
| Future society | EFFIC +1, POLICE −2, GROWTH +1, PLANET +2, PROBE +2, RESEARCH −1 |

The human owner is slot 1. Its nine nonspecialist residents occupy (8, 8), with a second two-person HQ at (0, 0) on a flat 16×16 staggered map. The target starts with four accumulated minerals and a Recreation Commons queued at a synthetic cost of 12 rows, a 100% hurry price and a ten-mineral early threshold. Full-payment cases start with 2,000 credits. Partial-payment cases start with 120 credits and request 32. Installed facilities are either empty, Energy Bank and Hologram Theatre, or Tree Farm and Network Node.

Per-turn mineral intake is 32. All 21 base-radius slots have their worked bit set for the environmental scan. Every non-base square has a road and thermal borehole. These are controlled ecological inputs, independent of the population and supplied intake. Native life is 1, the technology ranking is 36 and the clean-mineral adjustment is zero. Energy intake and psych slider are paired as (18, 10%) and (54, 40%), with 30% labs throughout. The three home garrisons are empty, infantry with Clean Reactor infantry, and a linked stack of infantry, aircraft, infantry, police infantry, infantry and aircraft. The last roster exercises both vehicle support and police effects.

## Recorded checkpoints

| Step | Original boundary and recorded units |
| --- | --- |
| `switch_quote` | Inside the human confirmation handler at `0x4AEF4C`, after `social_upheaval` and the ledger adjustment. Energy cost and treasury are whole credits. |
| `switch_payment` | At `0x4AF0CA`, after the original's single-player energy transfer. Reads the ledger, treasury and four submitted models. |
| `policy_ratings` | At `0x4AF0FB`, after `social_calc` writes all 11 pending ratings. The four current-model indices show the distinction between submission and next-turn activation. |
| `hurry_quote` | The base window runs `0x418F4D` to `0x41904B`. Reads the full credit quote, target and accumulated minerals, and the same faction treasury. |
| `hurry_payment` | Continue from full confirmation at `0x4196CF` or partial confirmation at `0x419673` to `0x419743`. The quote register and frame locals survive. Reads treasury, accumulated minerals and the partial-hurry flag. |
| `energy_split`, `energy_facilities`, `energy_final` | One invocation of `base_energy` reaches `0x4EBA5A`, `0x4EC16D` and `0x4EC39A`. Reads economy, psych, labs, intake, consumption, HQ inefficiency and surplus in per-turn points at each stage. |
| `support` | `base_support` at `0x4E9550` returns the updated global counters for eligible, charged and pacifism units, mineral upkeep, and one state-flags word per vehicle in roster order. |
| `radius_scan` | Execute the 21-square radius loop `0x4E934C` to `0x4E9544`. Read the base's intermediate native terraforming weight before conversion into eco-damage. |
| `minerals` | After `base_minerals` at `0x4E9CB0`, read mineral intake, consumption, inefficiency, surplus, final mineral surplus and the final native eco-damage counter. Consumption includes the original support charge. |
| `psych` | After `base_psych` at `0x4EA540`, read the energy stage's psych spending, five intermediate citizen rows, and three final population counters. Each triplet is [talents, drones, superdrones]. |

The selected policy costs 108 credits in the two-category, difficulty-4 partial-payment cases. In `econ-0110-d4-32-tree_node-e18-u6`, the policy leaves 12 credits. The hurry handler consumes those 12 and raises accumulated minerals from 4 to 7. The same case produces 5 support minerals, 27 surplus minerals, 74 eco-damage and final citizen counts [2, 5, 0]. The matched no-switch control spends 32 credits on the hurry, reaches 12 accumulated minerals, charges 4 support minerals and finishes with [1, 5, 0].

The confirmation dialog supplies an affirmative answer to the expected UPHEAVAL prompt. The terminal screen refresh in the treasury transfer has a no-op display service. The base window's confirmation boundary receives the declared full or partial choice. All economic decisions and payments execute original instructions. The runner schedules the support, radius scan, mineral and psych calls after energy allocation so that support flows into the mineral ledger and psych spending flows into citizen counts. Hurry minerals are stored production, and per-turn intake is a separate field. Policy discovery, activation at next upkeep, rendered dialogs, production completion, tile assignment, end-turn posting, drone riots and Golden Ages are outside this contract.
