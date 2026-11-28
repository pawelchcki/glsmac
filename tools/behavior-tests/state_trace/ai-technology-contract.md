# Original University technology grants and research selection

This case repeats the [seeded Gaians/Citizen opening](ai-opening-contract.md).
It follows the first city through MY2103 using the normal Hold and Turn Complete
inputs. Each of the five checkpoints contains all seven factions, their units,
bases, production, technology ownership, research targets, and lab points.
`university_research_trace.events` at the last checkpoint preserves the native
call and ownership write order across setup and the two round advances.

## Observed order

| Phase | Original path | University result |
| --- | --- | --- |
| Setup, native turn 0 | `setup_player` calls `tech_achieved` directly. | Information Networks (2) becomes owned. The research target is unset and accumulated labs are zero. |
| First round, native turn 1 | `production_phase` reads the faction's configured count of one free selection and calls `tech_advance`. Its nested `tech_selection` sets the target and returns Applied Physics (3). `tech_advance` clears the target and calls `tech_achieved` with that ID. | Applied Physics becomes owned before `tech_advance` returns 3. The settled MY2102 state has an unset target and zero accumulated labs. |
| Second round, native turn 2 | `tech_research` calls `tech_selection` with an unset target and two accumulated labs. | `tech_selection` returns Planetary Networks (32) and the faction's target becomes 32. The MY2103 ownership list remains Information Networks and Applied Physics. |

The stock University rules supply the fixed starting technology and the
additional selectable technology. The original setup and year-one production
call sites distinguish those two effects. The first round has no accumulated
labs at its observed selection. The second-round selector leaves its target
active and produces no ownership change. The loaded game's technology
definitions provide all three displayed names.

## Observation

The [original debugger launcher](ai-first-round-order-contract.md) creates the
pinned GOG SMACX 2.0 original under debug. The observer arms after the normal
seed readback and before the player confirms the leader. It checks each direct
call's loaded target, the acquisition ownership store, and the saved caller
stack at each return. The watched faction comes from the call argument and
matches the active faction in both rounds. Slot 0 at startup means the caller
runs before the University becomes active. The observer reads target, labs and
all 89 technology ownership bytes. Each ownership-write event verifies that
exactly the University bit in the selected row changed and that the bit is
still present on return. Changing debug registers pauses the process briefly.

The trace covers the shown University call paths only. The score and eligibility
of alternate technologies, random draws, the later completion of Planetary
Networks, other factions' within-turn calls, and elapsed time remain open.

Use the [opening capture dependencies](ai-opening-contract.md#capture), select
`cases/ai-technology.json`, and use `-m state_trace.ai_technology_original` in
the reference command. Keep the helpers' diagnostics and fresh runtime artifacts
outside the checkout. The reference runner requires two matching fresh runs.
