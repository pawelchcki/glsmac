# Land and sea tile resource yields

`world.tile_yields.v1` queries one tile in GOG SMAX 2.0. Each case returns all three resource yields in units per worked square per turn. The 1,240 synthetic inputs cover land and ocean elevation bands, ordinary and advanced improvements, natural landmarks, resource bonuses, independent yield-cap technologies, fungus technology effects, and base centers.

## Fixture

Faction 1 owns a single one-citizen context base in slot 0 on a flat 8 × 8 map in original staggered coordinates. Queries target (4, 4), with potential-improvement mode zero. The base occupies the query square for surface `base` and (2, 4) otherwise. Adjacent squares have no improvements except explicitly supplied mirrors and the context base. Upkeep events, governor, Merchant Exchange, faction bonuses and base status flags are clear. Dust clouds and solar flares are absent. The expansion flag is on. The resource rules use ocean 1/0/0, base 2/1/1, bonus 2/2/2, forest 1/2/1, tanks 1/1/1, improved sea 2/1/3, monolith 2/2/2 and borehole 0/6/6 in nutrient/mineral/energy order. Improved land nutrients and the roadless mine increment limit are 1. The mine nutrient modifier is −1.

| Input | Meaning |
| --- | --- |
| `altitude` | Native band 0..7, from trench, ocean and shelf through shoreline and four successively higher land bands. |
| `rainfall`, `rockiness` | Native land classes 0..2, respectively arid/moist/rainy and flat/rolling/rocky. Both fields are zero for ocean. |
| `surface` | Both media accept bare, fungus, monolith and base. Land also accepts road, farm, mine, road-mine, farm-mine, road-farm-mine, solar, farm-solar, forest, farm-soil, farm-condenser, farm-soil-condenser, borehole and mirror. Sea also accepts kelp, platform, tidal, kelp-platform and kelp-tidal. |
| `bonus` | Explicit none/nutrient/mineral/energy resource marker. Synthetic forced-type item masks are 0, 0x20000400, 0x20020400 and 0x20010400 respectively. Map bonus seed is zero. The original classification of an explicit marker is observable even on deep-water tiles. |
| `landmark` | One tile flag from none, crater, volcano, jungle, uranium, sargasso, ruins, dunes, freshwater, mesa, canyon, geothermal, ridge, borehole-cluster, nexus, unity or fossil. |
| `landmark_code`, `landmark_disabled` | Landmark sub-tile code 0..20 and disable bit. The fixtures vary codes around the crater, volcano and fossil boundaries. |
| `river`, `mirror_neighbors` | A land river flag and 0..3 same-owner adjacent echelon mirrors. Positive mirror counts require a land solar collector. |
| `techs` | Ascending unique owned slots from the technology table below. All fixture rows have no prerequisites. Other rows are disabled and unowned. |
| `planet`, `economy` | Pending signed Social Engineering ratings in −4..4 and −3..5, respectively. |
| `manifold_project` | Boolean ownership of Manifold Harmonics by the context base. |
| `facilities` | none, hq, tanks, hq-tanks, forest (Tree Farm and Hybrid Forest), or sea (Aquafarm, Subsea Trunkline and Thermocline Transducer) installed at that base. |

Technology slots 49 (Gene Splicing), 60 (Ecological Engineering) and 59 (Environmental Economics) independently gate the nutrient, mineral and energy caps. Slot 62 (Advanced Ecological Engineering) controls the sea mining increment. Slots 6 and 63 carry the nutrient fungus flag, 56, 57 and 74 carry the mineral flag, and 28, 47 and 64 carry the energy flag. Each enabled synthetic technology row uses prerequisites (−1, −1) and contains only its relevant fungus flag. The original technology-effects helper processes ownership before every query.

## Observations

| Output | Units and source |
| --- | --- |
| `bonus_type` | Original tile bonus classifier return. Codes 0..3 correspond to none, nutrient, mineral and energy. |
| `fungus_potential` | Faction nutrient, mineral and energy fields immediately after original technology-effects recomputation, in raw resource units before tile-specific modifiers. |
| `yields` | Signed integer returns of the crop, mine and energy queries, keyed by `nutrients`, `minerals`, `energy`. |
| `reduction` | Per-query final resource-reduction accumulator in resource units. It starts at zero separately for each resource call. |
| `base_energy_cache` | Raw energy scratch field immediately after the energy query. Its initial value is zero. |

The reference uses the pinned executable SHA-256 `01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf`. It executes `tech_effects` at `0x005BAE60`, `bonus_at` at `0x00592030`, and the three resource helpers at `0x004E6E50`, `0x004E7310` and `0x004E7750`. The latter can execute original facility-bitfield and technology-possession helpers. Each call starts in a fresh guarded emulator. Only the recomputed faction fields pass from technology processing into the tile queries. Solar collectors use the pinned image's read-only neighbor offset tables.

The case families include a five-altitude land climate/rockiness matrix, all land surface templates crossed with four bonus markers and two cap profiles, every ocean surface crossed with three depths, four bonuses and three technology profiles, and a separate eight-way independent cap mask. Other matrices vary landmark activity, fungus technology stacks, PLANET, Manifold Harmonics, base facilities, ECONOMY and adjacent mirror counts. Case IDs identify the matrix and factors. Inputs describe synthetic tile states and do not establish where the game can generate a landmark, which improvements can be built, or when a faction can obtain a technology.

The scope ends at these helper returns and declared scratch fields. It excludes worker assignment, turn income, settlement rules, ecological damage, map generation, scenario events, temporal effects, arbitrary improvement stacks, mixed ownership, other projects and factions, and the classic executable. Candidate agreement requires separate replay.

From the checkout root, regenerate inputs and record to a fresh destination with the local reference dependencies installed:

```sh
python3 tools/behavior-tests/generate_world_yields.py
python3 tools/behavior-tests/compare.py record --repeat 2 --timeout 300 \
  --cases tools/behavior-tests/cases/world-yields.json \
  --command 'tools/behavior-tests/.venv/bin/python tools/behavior-tests/world_rules/world_yields_original.py --exe /path/to/terranx.exe' \
  --output /tmp/smacx-world-yields.json
```
