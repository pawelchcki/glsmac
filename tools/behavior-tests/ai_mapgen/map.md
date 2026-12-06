# Tile elevation, climate edits, resource bonuses and supply pods

These 4,434 cases address a single tile in GOG Alien Crossfire 2.0. The three contracts use a 64 × 32 map in original staggered coordinates. A valid coordinate has matching x and y parity. Only the addressed tile is initialized. The recorder permits reads from the declared fixture and stack, and checks that each original call returns within its own function.

## Surface elevation

`map.tile_elevation.v1` has 2,258 cases. The fixture supplies the packed `climate` byte, unsigned raw `contour` byte and signed `sea_level` adjustment in contour units. The eight band thresholds come directly from the verified executable's initial data. Each case records four original queries on the same initial state.

| Output | Source | Units |
| --- | --- | --- |
| `altitude` | `alt_at` | Altitude band, 0 through 7 |
| `contour` | `alt_detail_at` | Unsigned contour byte |
| `ocean` | `is_ocean` | Original integer predicate |
| `elevation_m` | `elev_at` | Signed meters relative to sea level |

At (19, 7) the matrix crosses every altitude band with all 256 contour values at the initial sea level. The lower five climate bits also vary. A further 210 cases cross five coordinates, six positive or negative sea-level adjustments, and seven contour values spanning the shoreline and extremes. The stored altitude band and contour can disagree in these deliberately synthetic cases.

## Climate, rockiness and region edits

`map.tile_climate_edit.v1` follows a three-call sequence in 512 cases. `climate_set(x, y, rain_to)`, `rocky_set(x, y, rock_to)` and `region_set(x, y, region_to)` run in that order. Each call receives the entire tile and draw-state word read back after the preceding call. The final `region_at(x, y)` reads the result through the original region accessor.

The unsigned bytes `climate`, `rocky_flags` and `region` initialize the tile. The first packs altitude, rainfall and temperature. The second holds rockiness and six lower bits. `landmarks` and `draw_state` are unsigned 32-bit tile and global fields. `rain_to` and `rock_to` supply two-bit class values. Values 0 through 2 cover ordinary arid/moist/rainy and flat/rolling/rocky classes respectively. Value 3 tests the raw field boundary. `region_to` is an unsigned region identifier.

The observation keyed by each setter contains all five fields immediately after that call. `region_at` holds the final integer region. The matrix crosses eight altitude bands, four initial rainfall classes, four requested rainfall classes and four requested rockiness classes. It includes idempotent writes, untouched flag patterns and region changes across the signed-byte boundary. World climate simulation, region discovery and rendered tile refresh are outside this sequence.

## Resource bonus and supply-pod classification

`map.seeded_bonus_pod.v1` has 1,664 cases. `altitude` initializes the tile band, `items` its unsigned 32-bit item mask, `map_seed` the saved map seed, and `no_scattering` the No Unity Scattering rule. All other rule bits are clear. The two pod-placement coefficients come from the verified executable's initial data. Every case calls `bonus_at` and `goody_at` independently on this same fixture.

`bonus_type` is 0 for none, 1 for nutrient, 2 for mineral and 3 for energy. `pod_code` preserves the raw integer return, including the distinction between 1 and 2. The 1,152 unmarked cases cross all 32 valid coordinates in an 8 × 8 window with six seeds, deep water/shelf/land and both scattering settings. A further 512 cases cross sixteen item masks, four altitude bands, two map-edge locations, zero/maximum fixture seed and both rule settings. The masks cover resource types, competing type flags, ordinary and special pods, removal and monolith precedence, and combined bonus/pod markers.

These are queries of stored map state. Resource yields when a citizen works the square, opening a pod, the distribution of seeds in a generated world, and spawning units require other contracts.
