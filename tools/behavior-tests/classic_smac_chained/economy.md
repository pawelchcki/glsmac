# Classic policy, treasury and base economy

The 432 cases use the same synthetic rules, six policy vectors, two difficulty levels, two hurry confirmations, three facility sets, two spending profiles and three garrisons as the SMAX economy chain. Each case restores a baseline with a nine-person base, a two-person headquarters and a human owner in slot 1. The original code writes the faction and base records throughout the case. Each of its 12 ordered checkpoints includes the fields and units in the [paired economy contract](../chained_scenarios/economy.md).

| Checkpoint | Classic execution and readback |
| --- | --- |
| `switch_quote` | Start the Social Engineering window handler at `0x4C2BA0`. At `0x4C2BEF`, read the adjusted policy price and opening treasury in credits. |
| `switch_payment` | At `0x4C2D17`, read the treasury, switch-payment ledger and four pending model indices after the transfer. |
| `policy_ratings` | Stop at `0x4C2D47` after the original rating calculation. Read the 11 pending ratings and the four current model indices. |
| `hurry_quote` | Execute `0x41EFD7` through the stop at `0x41F0DD`. Read the credit price, target minerals, current stored minerals and remaining treasury. |
| `hurry_payment` | Continue from full confirmation at `0x41F808` or partial confirmation at `0x41F7B2`. Both consume the original quote and stack locals. Read the remaining treasury, stored minerals and partial flag at `0x41F87A`. |
| `energy_split`, `energy_facilities`, `energy_final` | Run base energy from `0x500880`. At `0x500C97`, `0x501363` and `0x501555`, read economy, psych, labs, total intake, consumption, surplus and inefficiency in points per turn. |
| `support` | After the full call at `0x4FEB20`, read eligible and charged unit counts, upkeep minerals, pacifism and each vehicle’s state flags in roster order. |
| `radius_scan` | Run the radius loop from `0x4FE915` to `0x4FEB17`, then read the native terraforming weight. |
| `minerals` | After the full call at `0x4FF1E0`, read intake, consumption, inefficiency, surplus, final mineral surplus and the eco-damage counter. |
| `psych` | After the full call at `0x4FFA00`, read psych spending, five intermediate citizen rows and final counts. Each row orders talents, drones and superdrones. |

The only substituted services are an affirmative response to the UPHEAVAL prompt and a screen refresh at the end of the single-player treasury transfer. The base window receives the declared confirmation choice. The captured interval ends before next-turn activation, production completion or end-turn credit posting.

At difficulty 4 in `econ-0110-d4-32-tree_node-e18-u6`, the policy cost 108 of the opening 120 credits. The hurry handler spent the remaining 12 and raised stored minerals from 4 to 7. Support consumed 5 of the 32 minerals produced per turn. The matched no-switch control spent 32 credits on hurrying, reached 12 stored minerals and consumed 4 support minerals. All 5,184 checkpoint pairs matched across the two original editions, including the unit flags and intermediate citizen counts.
