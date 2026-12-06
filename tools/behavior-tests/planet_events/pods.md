# Monolith interest, Unity pods and Alien Artifacts

The 2,954 cases for `planet_events.pods.v1` use the pinned GOG Alien Crossfire 2.0 executable. The recorder ran each input twice. All cases start in fresh emulators with checked instruction and data ranges. Each case has a `query` selecting one of five operations.

| Query | Cases | Original observation |
| --- | ---: | --- |
| `monolith` | 894 | Effective morale and interest in a monolith upgrade |
| `artifact_pod` | 336 | Artifact spawn request or reroll, including the faction's award counter |
| `artifact_base` | 372 | At-base study or consumption decision and the base's mineral accounts |
| `artifact_study` | 320 | Post-study flags, final random state and pending technology award |
| `artifact_leap` | 1,032 | The separate technology-leap validity predicate |

## Monolith interest

Each case calls the complete `want_monolith` predicate on vehicle 0 and independently calls `morale_veh(0, 1, 0)` on the same initial conditions. The outputs are `wants_monolith` and `effective_morale` (0–6). Faction 1 owns a predefined combat-plan prototype in slot 2. The weapon's signed offense is −1, 0 or positive, with explicitly supplied stored morale, social MORALE, faction morale, morale immunity and prior monolith upgrade. A home base, when present, is base 0 with the supplied Children's Crèche, Brood Pit and drone-riot flags. The matrices include every stored grade, both sides of the social-rating caps and combinations of home-base modifiers. The predicate does not require the caller to place a monolith on the map. Movement, tile yield, healing and completion of an upgrade belong to other operations.

## Unity pod artifact fallback

The probe starts inside `goody_box` at the artifact fallback from the production reward, with a single-player pod at (4, 2), candidate outcome 5 and first-attempt state. The earlier draw and production checks have already happened. `ocean` supplies the land/sea classification calculated earlier in the enclosing function. The fixture controls the no-artifacts rule, artifact-objective scenario flag, owning faction, active artifact count, prior pod award count and whether the exploring vehicle is an artifact. `bases` lists [owner, linked] for each base in scan order. The faction's base count equals its number of entries.

The run stops immediately before the next random selection or before `veh_init`. `spawn_arguments` is null at a reroll or the four pending arguments [prototype, faction, x, y]. `pod_awards_after` reads the original faction counter. For a land case with two owned bases, one already linked, and one unlinked foreign base, zero active artifacts produced [7, 1, 4, 2]. One active artifact produced a reroll. An exploring artifact at zero active artifacts also rerolled but incremented the award counter from 3 to 4. General pod placement, the direct artifact outcome, multiplayer balancing and the effects of spawning the vehicle remain outside this fallback.

## At-base artifact decision

The `enemy_move` block starts with an artifact at its owner's base and the Network Node lookup still pending. The facility lookup executes original code. Faction slots 1–7, base slots 0–7, human control, a Network Node, prior linkage and the Universal Translator's base ID are explicit inputs. The project is absent at −1. `production_id` is the current signed queue item, `minerals` is the accumulated mineral stock and `unit_cost_rows` is the artifact prototype's byte-sized cost. The previous item starts at −1 and the secondary mineral snapshot starts at zero.

The first reached boundary is a study call, vehicle consumption call or continuation into later movement logic. The adapter reads the pending vehicle argument and the base's mineral stock, secondary snapshot and previous item. The 99/100/101 mineral and −71/−70/−69 production matrices locate the original decision boundaries. For example, an AI artifact costing ten rows with no available study site continued at 99 minerals on item −70. At 100 minerals the original requested consumption after writing 150 to both mineral fields and −70 to the previous-item field. The contract ends before vehicle deletion, further orders or project completion.

## Artifact study and technology choice

The `study_artifact` checkpoint begins after vehicle removal, redraw and any introductory presentation, immediately before the faction and base state changes. The original updates those fields and scans its full technology table. The synthetic tech graph has roots 0 and 1, and IDs 2, 12, 39 and 80 with prerequisite pairs [0, −1], [0, 1], [2, 12] and [1, −1]. The four-bit `enabled` mask covers the latter four in that order. The six-bit `ownership` mask assigns these technologies to the supplied faction in the order 0, 1, 2, 12, 39, 80. Remaining rows have two disabled prerequisites and no owners. The expansion setting, initial faction flags and initial base link flag are explicit. A base of −1 supplies the no-base path.

The original C runtime random function reads and advances the supplied unsigned 32-bit seed. Its thread-data lookup, the Windows environment dependency, receives a pointer to a private fixture. All ranking, draws and selection execute original instructions. A successful selection returns the four pending `tech_achieved` arguments [faction, technology, source, sharing flag]. No eligible technology produces null. Every result includes the final random state, faction flags and base flags (null without a base). With faction 7 owning only the two roots and all four other rows enabled, seed 0 selected technology 12 and seed 42 selected technology 2. With all six owned, the award was absent and the seed was preserved. The resulting acquisition and its side effects are outside the checkpoint.

## Technology-leap predicate

These independent calls run the entire `valid_tech_leap(12, 1)` function. `valid_tech_leap` returns the boolean recorded from its original return value. The predicate can be called on synthetic tables independently of the selection scan. For technology 12 the two prerequisite IDs are each −2 (disabled), −1 (absent), 4 or 5. Technology 4 has ancestors 0 and 1. Technology 5 has ancestors 2 and 3. `ancestor_owners` is a four-bit mask of those ancestors owned by faction 1.

The synthetic reactor and weapon rules optionally assign technology 12 as a component unlock. One available weapon has rating 2 and the selected component index. The next index modulo 26 has the input rating and optional unlock. Other weapon rows are disabled. `faction_rank` ranges from 0 (lowest) through 7 (highest). The comparison path uses the original `weapon_budget` and ownership checks. The matrix crosses component slots including 0, 23 and 25, signed rating boundaries, prerequisite order and ownership subsets. An independent positive predicate is evidence of that helper's result only. The study cases measure technology award selection separately.
