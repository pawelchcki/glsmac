# Original AI opening at Transcend difficulty

The `ai-difficulty-opening-v1` case uses the [Citizen opening](ai-opening-contract.md)
map, seed, Gaian human faction, stock seven-faction roster, standard rules and
first-round inputs. It changes the difficulty selection made in the original
setup screen from Citizen to Transcend. Each checkpoint independently reads the
live difficulty code and requires the Transcend value of 5. Both original PRNG
inputs are set to 1 at the same point before leader confirmation. Gameplay
state is initialized by the original game and observed without further writes.

The recorder captures the first city, completion of the human Hold inputs, and
the next human phase in MY2102. It includes every original player, unit and
city and the same production, worked-tile, movement, and research fields as the
Citizen contract. The comparison can establish what the original does for the
same declared inputs at these two difficulties. Differences already present
at the first checkpoint can also influence the following AI turn. Later rounds,
internal AI scoring, precise resource formulas, and other difficulties remain
outside this experiment.

Use the [opening capture dependencies](ai-opening-contract.md#capture).
Select `cases/ai-difficulty-opening.json`, use `-m state_trace.ai_difficulty_original`
in the reference command, and choose fresh private artifact and observation
paths. The reference recorder requires two identical independent runs.
