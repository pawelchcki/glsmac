# Original Yang-initiated Governor election during Turn Complete

The original Alien Crossfire 2.0 first reproduces the seven frozen [failed Global Trade Pact checkpoints](planetary-global-trade-vote.md) in MY2101. The shared seed-1 arid map, stock factions, Planetary Economics grant and reciprocal Gaian contacts are unchanged. The player closes the returned Commlink, issues the original Hold to the sole Gaian Scout and clicks the measured Turn Complete.

The original interrupts the turn in MY2101. Its Protocol Director names Chairman Yang as the convener and Elect Planetary Governor as the agenda. The hidden Council board still holds the previous failed Trade Pact result at the notice. The Hive's original base has already changed from Scout Patrol with five minerals to Colony Pod with six. The original first year remains visible in the HUD as the notice opens. The actual notice acknowledgment opens proposal 0 with candidate slot 2, no Governor, and rival votes [2,3,4,5,6,7].

The lower Vote opens eight rows starting with Abstain. Down selects Deirdre. The actual picker OK casts Gaian vote 1. The seven completed native votes are [1,2,3,4,5,6,7]. Lal's weight is two while the others have one. The original result reads “Lal Elected” and selects Governor slot 7. The measured result OK resumes the interrupted ordinary turn, returns to the map with the Commlink closed, and reaches MY2102. The native Governor and result persist. The Gaian HUD shows 12 energy.

The record covers native and painted notice controls, ballot seats and weights, the candidate rows and selection, result locations, HUD and original turn controls. Rectangles are half-open at 1024×768. Each new checkpoint reads the seven original factions, directed diplomacy, research, actors, native base production, and the 1,600-tile census. The intervening original AI election precluded observing a clean 20-year cooldown from the previously recorded human call alone. Time and Council timestamps were left to the original. Later election intervals, human or AI non-election eligibility after elapsed years, and the rationale for Yang's decision remain outside the trace.

## Repeat the original capture

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture) and `compare.py record` with `ui/cases/planetary-incoming-governor.json`. The reference command uses `-m ui.planetary_incoming_governor_original` with a fresh private artifact directory. Two independent runs must agree.
