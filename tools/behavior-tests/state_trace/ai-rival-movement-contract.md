# Original first-round rival vehicle movement

This case repeats the [seeded Gaians/Citizen opening](ai-opening-contract.md),
holds the ready human Scout and advances one round with the original Turn
Complete control. The whole world at each checkpoint matches the independent
[first-round order trace](ai-first-round-order-contract.md). The new
`rival_movement_trace.events` contains 15 faction markers, 14 action boundaries
and 56 native coordinate writes for the opening's six rival units.

## Observed movement

| Faction | Opening tile | Placed tile at each `enemy_veh` return | Movement spent in thirds at returns |
| --- | --- | --- | --- |
| Hive | (1, 3) | (3, 3) | 3 |
| University | (12, 8) | (14, 8) | 3 |
| Morgan | (37, 53) | (39, 53) | 3 |
| Sparta | (32, 20) | (34, 20), (35, 19) | 3, 6 |
| Believers | (9, 13) | (11, 13) | 3 |
| Peacekeepers | (14, 60) | (16, 60) | 3 |

Each action starts on the preceding placed tile with order code 0. Every
observed coordinate store during that action carries order code 24 and the
spent movement for the new tile. After each `enemy_veh` returns, order code 0
and the new tile are present. The Spartan Rover's first return and second
entry agree at (34, 20) with three thirds spent. All six final action returns
agree with independently read MY2102 unit state.

Each vehicle action produces two sequences of `lift-x`, `lift-y`, `drop-x`
and `drop-y` stores. In the first sequence both coordinates end outside the
map. The second sequence's final `drop-y` produces the placed tile, which
matches the action return. The trace retains the signed coordinate component
pairs at all 56 writes, including the temporary off-map values. The Spartan
subset agrees with the previous independent coordinate-watch trace.

## Observation

The pinned original debugger arms after Hold and rotates its four-byte write
watch to the current rival at faction upkeep. Each rival has one starting unit.
The main-thread observer verifies the rotating register state, the native unit
slot and design, the `enemy_turn` call to `enemy_veh`, and the saved caller stack
on return. The watch checks each coordinate write against the native `veh_lift`
or `veh_drop` store instruction and its live unit offset. The phase markers
include neutral and human upkeep. The original writes of the held human unit,
other units, later rounds, route scoring, randomness and wall-clock timing
remain open.

Select `cases/ai-rival-movement.json` with the [opening capture dependencies](ai-opening-contract.md#capture)
and use `-m state_trace.ai_rival_movement_original` for the reference command.
The reference runner requires two matching independent launches. Keep raw
capture diagnostics and runtime artifacts outside the checkout.
