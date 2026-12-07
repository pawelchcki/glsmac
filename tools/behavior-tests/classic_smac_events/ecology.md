# Classic native capture and planetary ecology

This suite pairs all 1,720 native capture and 3,144 climate fixtures with the same IDs, algorithms and typed inputs in Alien Crossfire. The Classic executable runs on a fresh machine for each case. The adapter limits instruction fetches, reads and writes to declared ranges. [Native capture inputs and units](../planet_events/native.md) · [Climate inputs and units](../planet_events/climate.md)

| Interval | Cases | Classic observation |
| --- | ---: | --- |
| Native capture in a movement order | 1,720 | From the attack-mode gate through transfer of the selected stack, the attempted-capture flag write, agitation, or combat hand-off. Records each original CRT draw, final seed and target owner, morale, movement spent, flags and home. |
| Bloom search gate | 560 | From base ecology entry through the accumulator update and comparison, ending at bypass or search. The fixture supplies the return of one CRT call. |
| Post-bloom warming | 1,008 | From the human/difficulty check to bypass or the first notice-formatting call. Records the warming counter, Council adjustment and four schedule fields. |
| Residual native spawn | 306 | From the post-bloom tile check through bypass or first vehicle request and pool capacity check. Records prototype ID, owner, tile, random service use and vehicle count at reservation or refusal. |
| Council schedules | 126 | From enacted proposal dispatch through the first formatting call for solar shade or polar melt. Records the signed Council adjustment, schedule, enactment count and turn. |
| Turn schedule | 280 | One upkeep check of a pending sea-level change, ending at bypass or the refresh request. Records native contour units, progress and threshold. |
| Shoreline | 328 | One unoccupied tile (3,3) on the synthetic 8×8 map, from contour lookup through altitude update. Records band, climate bits, contour, rockiness, item mask, seven faction-visible masks in slot order and draw state. |
| Planetpearls | 536 | From the battle-kill tally through the separate caller credit block on the same tally. Records the original wild lifecycle when queried, husk tally and recipient balance in energy credits. |

The capture fixtures provide a conventional attacker, a linked stack of one to eight synthetic targets, a friendly home and a nearby base. Base population and eco-damage use Classic's 304-byte rows. An isolated thread-local object holds the unsigned 32-bit CRT seed. Only the thread-data lookup is supplied by the adapter. Stack traversal, movement and morale helpers, nearest-base searches and RNG arithmetic execute in Classic. The verified recording reached 549 transfers, 615 capture failures, 196 agitation branches, 234 ordinary combat hand-offs and 126 alternate hand-offs.

The fixtures retain the numeric prototype slots used by both recordings. IDs 14, 15 and 19 represent synthetic designs on the Classic side. The expansion's Brood Pit switch has no Classic facility counterpart. The three shared project switches use Classic project slots. Effective faction ratings are fixture inputs. Slot 19 with wild owner, positive PLANET and land or sea attacker gives two observed capture failures in Classic and two ordinary-combat hand-offs in Alien Crossfire.

The Classic spawn interval has no expansion selector. Every requested Classic prototype comes directly from the vehicle-init arguments. Across 88 paired fixtures the Alien Crossfire interval consumes a random draw while Classic proceeds without it, and 64 of those pairs also differ in prototype. All other climate fields and cases agree. The intervals end before full map search, completion of spawning, post-capture combat and UI, shoreline processing of occupied tiles, or final battle resolution.

Across the complete paired set, 4,100 cases use shared controls and 764 include edition-specific inputs. The latter consist of 440 native capture or husk cases using expansion-native prototype slots, 276 spawn cases with expansion mode enabled and 48 capture cases requesting a Brood Pit. With the expansion setting off, 15 of the 30 spawn pairs still differ in use of the random service. All 4,864 Classic outputs remain in the archive. [Edition matrix](edition-diff-pe.md)
