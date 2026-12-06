# Classic tile climate, elevation, resource bonuses and supply pods

All 4,434 synthetic tile inputs from the archived Alien Crossfire map suite also run on Classic. Each case uses a 64 × 32 staggered map, equal-parity x/y coordinates, and a single initialized tile. The adapter takes the elevation thresholds and pod coefficients from the fingerprinted Classic image. Both editions return identical complete outputs for every input. [Shared inputs and field definitions](../ai_mapgen/map.md) · [Classic recording](../observations/smac-gog-classic-deep-ai-map.json)

| Original query | Cases | Controls and observations |
| --- | ---: | --- |
| Surface elevation | 2,258 | The packed climate byte, raw contour byte and signed sea-level adjustment control the tile. The four results are the stored altitude band, raw contour, integer ocean predicate and signed elevation in meters. The grid crosses all eight bands and 256 contour values at the initial sea level and includes six signed sea-level shifts. |
| Ordered tile edits | 512 | Rain, rockiness and region setters run in order. Each receives the previous tile and global draw flags. The recording reads back the climate, rockiness, region, landmark bits and draw flags after each setter, then queries the region through its accessor. |
| Resource bonus and pod | 1,664 | Raw item masks, seed, altitude, coordinates and the No Unity Scattering rule control both queries. The results are the original bonus type and pod code. Inputs include explicit markers, removed pods, monoliths, mixed flags and otherwise empty tiles. |

In `contour-0-1` the raw contour is 1, the altitude band is 0, the ocean predicate is 1 and elevation is −2,934 m. In `edit-0-0-0-1` the final region is 1, the rockiness byte is 83 and the draw-state word is 1. The checks cover individual tile queries and writes. Map creation, weather evolution, pod opening, actual resource rewards and terrain rendering are outside this fixture.

The suite runs through `classic_smac_deep.ai_map` and the shared fingerprint-gated Classic loader. The asset-free test validates all 4,434 SMAX and Classic results against their respective cases before comparing them. [Adapter](ai_map.py) · [Generator](../generate_classic_smac_deep_ai_map.py) · [Offline tests](../test_classic_smac_deep_ai_map_original.py)
