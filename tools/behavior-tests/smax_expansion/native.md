# Wild native lifecycle and artillery eligibility

The 2,184 cases in `smax_expansion.native.v1` observe vehicle lifecycle grades and predefined-prototype artillery eligibility in GOG SMAX 2.0. All cases ran twice against the pinned executable. Each helper starts in a fresh emulator with a read-only synthetic world and a private stack.

| Query | Cases | Input and observation |
| --- | ---: | --- |
| `lifecycle` | 720 | One vehicle in slot 0 at (4, 4), its prototype slot, turn number, vehicle state and flags. The opponent slot and its major-atrocity and tectonic-detonation counts are independent inputs. The output is the integer `lifecycle` grade returned by `morale_alien`. |
| `tower` | 712 | The same lifecycle call for Fungal Tower slot 19, with an explicit position, elevation, fungus and horizontal wrap setting. All 256 subsets of central neighbors are exercised once for fungus placement and once for elevation. The location matrix covers all 32 tiles. |
| `artillery` | 752 | `can_arty` runs twice with the sea-mode argument set to 0 and 1. Its respective integer returns are `excluding_sea` and `including_sea`. Each synthetic prototype has an explicit triad, signed weapon and armor ratings, and ability mask. |

## Fixture units

- The lifecycle fixtures use game turns 0–1,000. The opponent slot ranges from 0 to 7, with 0 supplying the no-opponent argument. Both history fields use integer event counts. Masks `vehicle_state` and `vehicle_flags` are the unsigned 32-bit vehicle state and 16-bit vehicle flags. Cases cross the monolith-upgrade bit and the two lifecycle flag bits with turn boundaries.
- The 8×8 world uses original staggered coordinates. A map tile occupies bit `4*y + floor(x/2)` of each unsigned 32-bit mask. Set bits in `fungus_tiles` place fungus. The `upper_tiles` mask selects `upper_altitude` on set bits and `lower_altitude` elsewhere. Both levels are in original integer elevation bands 0–7. Other tile fields are zero. With `flat=false` east and west wrap. The original helper reads its own two neighborhood offset tables directly from the fingerprinted executable.
- The artillery fixture uses predefined prototypes 0–63. Tested slots include Scout Patrol (2), Mind Worms (8), Isle of the Deep (9), Locusts of Chiron (10), Sealurk (14), Spore Launcher (15), Battle Ogres (16–18) and Fungal Tower (19). Their component rows are synthetic so that the prototype ID, signed ratings and ability bits can vary independently. Triad 0 means land, 1 means sea and 2 means air. Heavy Artillery occupies ability mask 32768. The contract records the query result for each mode.

## Recorded examples

- At turn 45 with no history flags or opponent, Mind Worms return lifecycle 1 and Locusts return 2. A Sealurk queried against slot 7 at turn 70 returns 1 with both opponent counters zero, 2 with a tectonic detonation, and 3 with both counters positive.
- Uniform fungus at elevation band 1 gives the central Fungal Tower grade 0. Band 2 gives grade 6. With uniform band-3 fungus at the northwestern corner, the recorded grade is 1 on a flat map and 3 with horizontal wrap.
- With both component ratings −1 and Heavy Artillery set, land prototype 15 returns 1 in both sea modes. Slot 14 returns 0 in both. Sea prototype 15 under the same ratings returns 0 and 1, respectively.

The observation ends at the helper return. Tower growth and spreading, construction and capture, payload detonation effects, projectile targets and damage, resonance battle bonuses, Battle Ogre repair and post-battle promotion remain outside this contract. The recorded history counters are supplied state. No turn, detonation, battle or repair phase runs.

The package README gives reproduction commands and the standalone catalog. [Cases](../cases/smax-expansion-native.json) · [Original observations](../observations/smacx-gog-2.0-smax-expansion-native.json)
