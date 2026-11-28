# Original Planetary Council availability and Governor ballot

Both cases start the [seeded Gaian/Citizen opening](../state_trace/hive-commlink-negotiation.md)
with all seven factions and no governor. The private setup verifies that each
staged directed contact changes from 0 to 8. One case stages reciprocal contact
between the Gaians and the Hive. The other stages reciprocal contact between
the Gaians and each of the six computer factions. Computer-to-computer contact
starts clear. The original Commlink and Council controls execute the remaining
actions.

| Contact fixture | Original Council result |
| --- | --- |
| Hive only | Council opens a Protocol Director notice requiring the comm frequencies of all active players. Its OK returns to the one-row Commlink list. |
| All six contacts | Council opens a Protocol Director agenda with Elect Planetary Governor highlighted and both OK and Cancel painted. OK opens the seven-seat Council ballot. |

The Council control is registered under the Commlink window and matches its
painted face. All rendered contact rows and the votes glyphs have measured
bounds. Each Protocol Director popup registers under the upper map window and
provides the native button rectangles checked against rendered OK and Cancel.
The single agenda choice is painted inside a composite list whose native
selection is index zero. The caption, message frame, and emblem are paint
measurements.

The Governor ballot mounts the native Council window at `[122, 160, 934, 555]`.
The original registers the Vote button under the separate lower HUD. Its
native viewport rectangle matches the independently measured face. The
proposal heading, seven seat frames, portrait areas, and displayed vote
weights have painted geometry. Six seats show one vote and Lal shows two.
The trace stops on that ballot before casting a player vote. Bounds are
half-open `[left, top, right, bottom]` rectangles in unscaled 1024 × 768
viewport pixels with a top-left origin.

The recorder checks all seven factions, their observed research and world
entities, and every directed relationship slot. Opening the blocked notice
and the agenda preserves those fields. Opening the ballot changes the other
30 directed status words among the six computer factions from 0 to 8. All
other observed relationship fields and the all-player world remain fixed.
The observed governor remains unset and the native proposal, vote and pending
globals retain their initial values through the last checkpoint. Those globals
and the painted voting weights are recorded independently.

Later motions, vote casting, tallying, election outcomes, absence of a leader,
other difficulties, and natural comm-frequency discovery remain open. Raw
screenshots, narrative text, and addresses stay in private capture directories.

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture)
and `compare.py record` with `ui/cases/planetary-council-locations.json`.
The reference command uses `-m ui.planetary_council_locations_original` and a
new private `--artifacts` directory. Two independent runs must agree.
