# Manifold Nexus control and faction social ratings

`smax.manifold_nexus_roster.v1` measures which factions control a Manifold Nexus and the resulting PLANET and RESEARCH ratings in GOG Alien Crossfire 2.0. A world has nine tiles and seven playable faction slots. The 634 worlds produce 4,438 faction rows. Each row has an explicit slot ID, a boolean `has_nexus` and two signed integer ratings.

## Map and factions

| Input | Meaning |
| --- | --- |
| `tiles` | Up to nine distinct positions on a six-coordinate-wide, three-row staggered map. Rows 0 and 2 have x coordinates 0, 2 and 4. Row 1 has 1, 3 and 5. All unspecified map fields and tiles start at zero. |
| `owner`, `visibility` | Signed territory owner −1 through 7 and an independent 8-bit visibility mask. Bit 1 addresses slot 1 and bit 7 addresses slot 7. |
| `landmark`, `code`, `disabled` | The landmark bits specify none, Nexus, Unity Wreckage, Fossil Ridge or Nexus combined with Fossil Ridge. An independent landmark code (0–127) and disabled flag exercise the center and surrounding-tile distinction. |
| `alien_mask` | Independent ALIEN flags for the seven playable slots. The default assigns this flag to slots 6 and 7. |
| `innate_planet`, `innate_research` | Seven signed starting ratings per field in slot order, each from −4 to +4. The default uses the PLANET and RESEARCH values of the Consciousness, Pirates, Drones, Angels, Cult, Caretakers and Usurpers in that order. |

Each faction's other innate ratings, chosen social model indices and model effects are zero. Faction rule lists and treaty rows are empty, and the four secret projects consulted by the social calculation are unbuilt. Faction names describe the two default rating vectors only. The cases provide the ratings directly.

## Original calls

For each slot, `has_temple` at 0x005BF130 scans the fixture map and calls `whose_territory` at 0x004E3EF0. The return value supplies `has_nexus`. A separate fresh emulator calls `social_calc` at 0x005B4210 with the same map and faction state. Its own Nexus and territory queries execute. The adapter reads PLANET and RESEARCH from the resulting eleven-element rating buffer. All three original function ranges and the executable SHA-256 are in the recording.

| Matrix | Worlds | Coverage |
| --- | ---: | --- |
| Empty map | 1 | Baseline for every faction |
| Ownership and discovery | 99 | Nine owner values and eleven visibility masks at an odd-row position |
| Landmark identity | 160 | Five landmark bit patterns, four owners, four code values and both disabled states |
| Two centers | 196 | Every ordered owner pair and all four combinations of center visibility |
| Seven centers | 128 | One center visible to each owner, across all assignments of the seven ALIEN flags |
| Innate ratings | 50 | Five PLANET values crossed with five RESEARCH values at each visibility state |

With visible centers belonging to slots 1 and 7, both reported control. Slot 1 moved from PLANET 0 to +1 and kept RESEARCH +2. Alien slot 7 moved from PLANET −1 and RESEARCH 0 to 0 and +1. With two centers belonging to slot 6, revealing the second left its ratings at PLANET +2 and RESEARCH +1. A slot-6 center carrying both the Nexus and Fossil Ridge bits yielded the same control and ratings as a Nexus alone. A disabled center, or a marker with code 1, yielded the empty-map result in the paired cases.

All observations describe control and social ratings for supplied tile records in normal play mode. Landmark generation, territory acquisition, diplomacy-induced border changes, fog-of-war updates, production yields and rendered map visibility are outside this scope. The maps with multiple centers are deliberate synthetic cases.

[Cases](../cases/smax-expansion-nexus.json) · [Observations](../observations/smacx-gog-2.0-smax-expansion-nexus.json)
