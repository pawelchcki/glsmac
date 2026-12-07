# Planetary climate, fungal bloom checks and planetpearls

The 3,144 cases of `planet_events.climate.v1` expose seven decisions and state changes in the GOG Alien Crossfire 2.0 executable. Each operation starts with a fresh synthetic fixture. Original instructions supply every branch, counter, resource balance and tile change reported in the [recording](../observations/smacx-gog-2.0-planet-events-climate.json).

| Operation | Cases | Observation interval |
| --- | ---: | --- |
| `bloom_gate` | 560 | From the entry of `base_ecology` to its return path or the start of its bloom-site search |
| `warming` | 1,008 | From the human/difficulty check after a bloom in `base_ecology` to the bypass or the first warming notice-formatting call |
| `council` | 126 | From the entry of `council_action` to the first formatting call under the dispatched shade or melt proposal |
| `schedule` | 280 | One pending-change check at turn upkeep, ending before the climate refresh call or at the bypass |
| `shoreline` | 328 | One tile iteration in `world_shorelines`, from the contour lookup through the return of `alt_set` |
| `spawn` | 306 | From the residual post-bloom spawn check to its bypass, the first refused vehicle allocation, or the first slot reservation |
| `pearls` | 536 | The reward tally in `battle_kill`, followed by the energy-credit section of `battle_fight_2` on the same tally |

## Bloom search and warming escalation

The bloom input supplies the base owner's slot, pending PLANET rating, already-computed base eco-damage, and starting faction accumulator. The original updates the accumulator. At the single CRT random call the fixture supplies the declared integer `random_draw` in 0–32,767. Original execution then yields the reduced roll, comparison threshold, and the decision to begin searching for a tile. The matrix crosses eco-damage values through 200 with rolls at and around equality, negative to positive PLANET, perihelion, the game-done and final-score flags, and the no-native-life scenario switch. For damage 99, roll 49 and PLANET +3, the recorded threshold is 99 with ordinary game state and 49 during perihelion. Only the ordinary case starts a site search. Tile selection, bloom creation and RNG distribution are outside this gate. Base eco-damage production is covered by the [economy adapter](../economy/economy_ecology_original.py).

The warming checkpoint assumes the earlier bloom processing has reached the escalation check. It takes the existing warming counter, the frequency-rule numerator and denominator, current sea level, magnitude setting, clean-mineral modifier, owning faction, human mask, global difficulty, Council sea-level adjustment and four schedule fields. Only the selected faction record is needed. The outputs preserve the updated warming counter, Council adjustment, all four schedule words, and whether the original reached the notice-formatting call. The number of cases includes all seven slots and six difficulties, frequency numerator zero, signed sea levels on either side of zero, levels 99–101, and modifiers near 18 and 24. A previously pending fall can cancel a newly issued rise. Reaching the scheduling branch can therefore leave zero pending change.

## Council and turn scheduling

The Council fixture supplies an enacted proposal ID, its previous enactment count and turn, the current native turn, the magnitude of an ice-cap change, the four schedule words, and the existing signed Council sea-level adjustment. The original dispatches proposal 5 (Launch Solar Shade), 6 (Increase Solar Shade), or 7 (Melt Polar Caps) through its own jump table. The output names the reached branch and records the action count, last-action turn, Council adjustment and schedule. Magnitudes 1–100 combine with pending changes of either sign and zero. Votes, proposal availability and announcements precede or follow this interval.

The turn schedule uses signed native contour units for `pending` and `sea_level`. The `step`, `progress` and `threshold` fields use the scheduler's integer progress scale. Each case observes these five fields after one check and records whether the original is about to call `world_climate`. Fixtures cover both directions, no pending change, zero increment, progress below/at/above threshold and increments larger than threshold. This checkpoint ends before world regeneration, turn UI or a second schedule check.

## Shoreline tile mutation

The fixture places an unoccupied tile at (3, 3) on an 8 × 8 staggered map, on turn 2. It supplies old altitude band 2 or 3, five lower climate bits, unsigned contour, signed sea level and an item mask. Rockiness is fixed at 2, ownership is unclaimed, and the tile has no landmark, base or vehicle. Each faction starts with a distinct visible-item bit. The draw-state word starts at zero.

The original reads the pinned PE's initial contour-band table and applies the new band to the tile. The output includes band, contour, lower climate bits, rockiness byte, item mask, all seven factions' visible-item masks in slot order and final draw-state word. The matrix includes the contour-byte extremes, adjusted contours near every band transition, each non-occupancy item bit in isolation, and a combined mask. With starting band 3, contour 45 and the combined mask, sea level +1 floods the tile into band 2 and changes all seven visible-item words. At sea level −1 it stays in band 3 and the seven input words survive. The fixed table is the executable's initial data. Installed worlds can load different band thresholds. Further shoreline iterations, terrain-wide climate passes, occupied tiles and rendered elevation displays have separate boundaries. The [full-turn shoreline evidence](../state_trace/sea-level-turn-contract.md) samples a loaded world.

## Native spawning after a bloom

The residual spawn check in `base_ecology` receives the chosen bloom coordinate and the number of earlier spawns. It reads the tile's base and vehicle flags, occupant slot, region ID, the affected faction's base count for that region and clean-mineral modifier, and the affected base's population. The matrix crosses land and sea regions, zero/positive regional base counts, occupied and unoccupied tiles, population and prior-spawn limits. When the original requests a random draw to choose a prototype, it receives the explicit 0–32,767 CRT return value supplied by the fixture. The remaining selection logic and the expansion flag check run in the executable.

Each output records whether the original requested a draw and, if it called `veh_init`, the four arguments on the original stack. The calls include Mind Worms, Isles of the Deep, Locusts and Spore Launchers owned by faction zero. For a request, `veh_init` executes to its capacity failure return or to the vehicle-count store before record initialization. A count of 2,047 reaches a reservation of slot 2,047, while 2,048 returns failure and preserves the count. The fixture stops after this first request. The earlier nearby-tile traversal and creation of a fully initialized vehicle remain outside the interval.

## Native husk reward

The defeated vehicle is a Mind Worm, Isle of the Deep, Locusts of Chiron, Sealurk or Spore Launcher prototype. The fixture supplies defeated and killer owner slots, turn, the two lifecycle flag bits, one lifecycle state bit, prior combat tally, collecting faction's PLANET (both pending and active fields set to the supplied rating), starting credits and the caller's credit-enable input. `life_flags` is the two-bit value 0–3; `life_state_bit` selects the native vehicle state bit at position 8. The caller's recipient slot and its balance are explicit. Each case enters after combat has already determined a defeated vehicle.

The original kill block invokes its own vehicle-morale and wild-lifecycle helpers when eligible. The sample records the returned grade, or `null` when that call is bypassed, and the written tally in energy credits. The credit block then reads that exact tally from the caller's frame. The final observation is the recipient balance before the refresh call or at its bypass. Faction eligibility, disabled credit, a prior tally of 30 and PLANET −4/0/+4 have paired controls. At turn 80 a wild Mind Worm killed by a playable faction adds 20 to the tally at each of those PLANET ratings. Across the lifecycle matrix, the sample includes grades 0–6 and new single-kill awards of 10–70 credits. Combat resolution, vehicle deletion, multi-kill stack traversal, Fungal Towers and the husk popup are outside these intervals.
