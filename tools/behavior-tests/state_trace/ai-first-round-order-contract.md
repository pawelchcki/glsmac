# Original AI execution order at the end of Mission Year 2101

The `ai-first-round-order-v1` case repeats the seeded [Gaians/Citizen opening
fixture](ai-opening-contract.md), holds the only ready human Scout, then advances
one round using the visible Turn Complete control.

The guest debugger creates the verified original game process with the Windows
`DEBUG_ONLY_THIS_PROCESS` flag and waits for the settled post-Hold checkpoint
before arming the original main thread's 32-bit hardware registers. It observes
actual instruction entry and unit position writes without patching original
instructions. The optional adapter is pinned to GOG Alien Crossfire v2.0. Three
attach-after-launch pilots failed before the turn. Two showed an access
violation on Wine's separate attachment thread, including when its debug
registers were left alone. The supported launcher creates the game under debug
before it runs and delays all register instrumentation until after Hold.

The two checkpoints retain the full playable roster and all observed unit, base,
production, and research fields of `ai-opening-turns-v1`. The second checkpoint
adds `turn_trace`, including the watched Spartan Scout Rover's persistent ID and
ordered events. Each event includes the native `turn` and `active` faction slot.
The `faction-upkeep` and `enemy-turn` events also include the `faction` argument.
Slot 0 entries are separate from the seven playable faction slots. A
`position-write` reports both signed x/y components immediately after each
watched write. Temporary negative components describe the native record while
it is being updated. They are outside the map. The final recorded pair agrees
with a separate read of the settled unit state.

Sequences are relative to the declared first-round advance. Timing, other unit
trajectories, calls outside the three recorded entry points and the selected
unit's position range, decision scoring, random draws, and later rounds remain
open. Hardware hit handling briefly pauses the observed process. The published
sequence carries no wall-clock measurements.

Use the [opening capture dependencies](ai-opening-contract.md#capture), including
64-bit Windows embeddable Python. Select `cases/ai-first-round-order.json`, use
`-m state_trace.ai_turn_order_original` for the reference command, and choose
fresh private artifact and observation paths. Keep raw debug logs outside the
checkout. The reference runner requires two identical independent runs.
