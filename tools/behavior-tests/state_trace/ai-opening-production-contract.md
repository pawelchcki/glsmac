# Original AI first-round production under a stocked city fixture

This case uses the seeded [Gaians/Citizen opening](ai-opening-contract.md).
The original initially selects Scout Patrol for the Spartan city and places a
Scout Rover there. The fixture changes only the Spartan city's opening store
from 5 to 25 whole minerals before any checkpoint, and verifies that the full
observed world is otherwise identical immediately after that write. The human
Scout is held and the original runs an ordinary first round through Turn
Complete. All subsequent state reads are passive.

Every checkpoint uses the all-player movement, production and research fields
of the opening profile. The observer can assign a separate identity to a
new Spartan Scout Patrol whose native home base is the staged city. It requires
the original Scout Rover to retain its verified identity, unchanged identities
for every other unit and city, and exactly one appended Spartan Patrol. The
Patrol's first recorded location is its position after the full round. The
capture does not resolve the exact route or order of production and movement.
Other unit births, unit destruction and index compaction require additional
identity evidence.

Use the same dependencies, environment and command as the [opening capture](ai-opening-contract.md#capture).
Select `cases/ai-opening-production.json`, use `-m state_trace.ai_production_original`
for the reference command, and choose fresh private artifact and observation paths.
The stock opening observation continues to cover the same round with the
unmodified five minerals. Each recorded case is repeated independently twice.
