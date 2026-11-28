# Original Hive AI Former Forest assignment and completion

This case uses the [seeded flat-arid Gaians/Citizen fixture](ai-opening-contract.md)
and all seven original factions. Before startup, the private Hive faction input
adds `UNIT, 1` and `TECH, Ecology`. The original setup creates one Hive Formers
and grants Centauri Ecology alongside its stock Doctrine Loyalty. The player
holds human units and ends each turn normally. The fixture supplies a unit and
technology. The original AI controls the unit's movement, order and work.

The first-city checkpoint has the extra Hive Formers idle at (1, 3). At MY2102
it has reached (1, 1), where its first tracked work takes place. The observer
arms after Hold at MY2103, when the native unit is idle on the observed tile.
The seven checkpoints retain all players, bases, research and units, including
each unit's native order, work counter, and movement spent. The fixture grants
the observed Formers at setup. Other scenarios cover ordinary production.

## Observed work lifecycle

During native turn 3, `enemy_move` writes order code 8 for this unit. The
existing `enemy_veh` call proceeds to `action_terraform` with action ID 4 and
mode argument 1. The loaded original action table names this action Forest,
and identifies its tile item bit as `0x200000`.

| Native Hive turn | Work at entry | Work at return | Tile items at return |
| --- | --- | --- | --- |
| 3 | 0 | 2 | `0x101006` |
| 4 | 2 | 4 | `0x101006` |
| 5 | 4 | 6 | `0x101006` |
| 6 | 6 | 0 | `0x301006` |

The original clears the order at completion and adds exactly the Forest bit to
the measured tile. The work routine returns 1 in that call and the unit remains
on the tile with three movement thirds spent. The settled MY2107 checkpoint
confirms both the changed tile and the idle Formers with a zero work counter.

The existing hardware debugger verifies the loaded call edges and order stores,
the unit's owner, design, and record offset, and the caller stack on return.
The guest's native tile reads at each work call are checked against independent
settled map reads. `rival_former_work.events` at MY2107 contains the assignment,
work calls and exact completion. Source selection scores, eligibility of other
work, full unaltered faction startup and timing remain open.

Use the [opening capture dependencies](ai-opening-contract.md#capture), select
`cases/ai-rival-former.json`, and use `-m state_trace.ai_rival_former_original` in
the reference command. The reference runner requires two fresh matching launches.
Keep raw captures outside the checkout.
