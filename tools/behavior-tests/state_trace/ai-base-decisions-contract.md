# Original AI production decisions in Mission Year 2101

This case repeats the [seeded Gaians/Citizen opening](ai-opening-contract.md),
holds the ready human Scout, and advances one round through the visible Turn
Complete control. Both checkpoints retain all seven factions, including units,
bases, production, and research. `production_trace.events` at `year-2102` records
chronological native call boundaries between those settled checkpoints.

## Ownership and call boundaries

The observer uses the [original hardware debugger launch](ai-first-round-order-contract.md)
and arms the original main thread after Hold. It checks the complete GOG SMACX
2.0 executable fingerprint and verifies all three direct call targets in the
loaded image. It checks the matching return stack at each boundary. It verifies
base coordinates, queue head, and mineral count through the native base table.
At the upkeep call it checks the original current city slot and pointer against
the base record. For selection and commit, it checks the original city argument,
the independently read base owner and position, and the active faction. The
original human-player mask distinguishes a rival selection from its human
control. The record publishes established persistent base IDs and game state.

`production-entry` and `production-return` bracket the call to `base_production`
from base upkeep. The signed ABI result is published as `return_code`.
`selection-entry` and `selection-return` bracket the `base_build` call on the
observed `base_reset` path. In this context it returns a project ID. The observer
verifies the original instructions that pass that returned value as the project
argument to `base_change`. `commit-entry` independently reads the actual
argument while the queue still shows the previous project. `commit-return` reads
the new queue head from the same city record. Project names use the game's native
definitions sampled at the checkpoints. Hardware pauses affect wall-clock timing.

## Observed route

During native turn 1, each of the six rivals in slot order starts upkeep on
Scout Patrol with 5 minerals. `base_production` returns code 0, leaves Scout
Patrol at the queue head, and changes the mineral count to 6. The subsequent
selector returns Colony Pod for that same city. The original commit call receives
Colony Pod and its return has Colony Pod at the queue head with 6 minerals. The
rival's commit appears before the next observed city's upkeep. The University
runs a second selection and commit before the next faction's upkeep. Colony Pod
is already queued when the second call begins and remains queued when it returns.
During native turn 2, the human Gaian base retains Formers through its upkeep
call, gains one mineral, and returns code 0. The watched rival selection and
commit path has no human events in this capture.

The trace measures one call path for all six rivals, including the repeated
University selection. Why the University reselects, the candidates and their
scores, random draws, other queue positions, other callers, later turns, elapsed
time, and the meanings of other production return codes remain open.

## Capture

Use the [opening capture dependencies](ai-opening-contract.md#capture). Select
`cases/ai-base-decisions.json` and use `-m state_trace.ai_base_decisions_original`
in the reference command. Use fresh private artifacts and an observation path
outside the checkout. The reference runner requires two matching independent
executions. The separate diagnostic queue write pilot remains private.
