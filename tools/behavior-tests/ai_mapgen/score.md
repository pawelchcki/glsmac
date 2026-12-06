# Faction score, might and rankings

The 1,213 cases cover two calls. Each starts in a fresh emulator. The 1,019
score cases run `compute_score` to completion for a faction with one home base
and one foreign base. The 194 ranking cases run `rankings` to completion and
read the state of all eight slots, including inactive factions and Planet.

## Score fixture

The actor occupies slot 1–7. The rival occupies the next slot, wrapping 7 to 1.
Both are alive. Base 0 belongs to the actor and base 1 to the rival. The
per-faction population total equals its base population, in citizens. The
current-base pointer starts at the rival base. The base-compute cache is valid
for the home base. When the original selects the home base, the original
`base_compute` takes its cache-hit path. `commerce` is the rival slot's cached
commerce income and `sanctions` controls the actor's sanctions counter.
All seven faction definitions are human-species definitions.

The case supplies a leading count of owned technology rows, accumulated
Transcendent Thoughts, a count of home projects in the first 32 project slots,
and the Ascent to Transcendence's location (absent, home or rival). All 89
technology definitions have zeroed synthetic prerequisite fields. An owned
prefix of 89 exercises the last ownership byte. Other projects are absent.
The actor starts with the specified credits and the home base can be marked
as an objective. There are no vehicles or terrain objectives. Scenario scoring
uses one of the marked-base, population, technology or credit objective modes,
an explicit point weight, a victory threshold, a second threshold of 9,999,
and a fixed threshold bonus of 375 points.

Both directions can have a pact. In the submitted case only the rival also
has the surrendered flag towards the actor. Cooperative victory, Iron Man,
the scenario and cheated state bits, and the achieved-conquest state can be
varied independently. Conquest is enabled. `turn` is the elapsed turn integer.
`player_flags` is one raw scoring flag on the actor (0, 0x20000, 0x40000 or
0x100000). The suite does not establish which events set those flags.
`native_life` is the map's 0–2 native-life setting. `faction_difficulty`
is the actor's own 0–5 difficulty field.

The output includes all nine stored component integers, their stored subtotal,
the final stored faction score, the bonus pool, the eight bonus-population
scratch integers, and the selected base slot. Slot 0 of the bonus-population
array holds the combined weight on the Ascent path. The ninth component is
retained as `reserved` because its meaning is undetermined. Negative native-life
adjustments and score writes after the subtotal are retained. For example, with
87 owned rows, abundant life and Iron Man, the subtotal is 117 and the stored
score is 234. With the cheated bit set the same fixture stores 117.

## Might and ranking fixture

Population and active counts are seven-element lists in faction slot order
1–7. Planet is slot 0. Bit `1 << slot` denotes a participant in each alive,
human or technology owner mask. This fixture has no bases, no vehicles,
no completed projects, and no active diplomacy. The separate population
totals and accumulated objective counters are synthetic ledger inputs. Both
use the case's population vector. Sorted cases request an update of the actual
rank tables. Unsorted cases request only the might update.

Ordinary might fixtures have two living factions in slots 1 and 2. Technology
0 has four weights of 1, 2, 3 and 4. All other rows are unowned. One predefined
design has cost 5, no prerequisite and the given weapon offense. Its active
count for each faction comes from the case. A custom active prototype carries
the same weapon for the strongest-weapon scan. The unit counts include values
on both sides of 250. Objective-only cases enable scenario objective ranking,
use a threshold of 1 and objective weight 0, and cover seven living factions
and two sparse rosters, including separated ties and human-mask changes.
Diplomatic victory is disabled, base counts are zero and the Voice of Planet
is absent, so the endgame diplomacy checks return without firing an event.

Rank output includes all faction might scratch values, the signed 16-bit
history row, both directions of the rank table, first and last human factions,
and the game-state flags. For turns 0 and 999 the history row is the current
row. For turn 1000 the probe reads the last valid row (999), initially filled
with −3. The other sentinels are −2 for unfilled rankings and zero for initial
might. Sorting consumes the reported might scratch values. Ties, empty slots
and the post-sort values are preserved as the original wrote them.

The score and ranking calls operate on independent fixtures. This evidence
covers their calculation and state writes. Base-income recomputation,
prototype development, live turn evolution, triggering victory, score-window
rendering, highest-score opponent contests and AI diplomatic responses require
separate contracts.
