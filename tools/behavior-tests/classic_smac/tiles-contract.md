# Classic tile resources and Former work

The Classic recording contains 2,391 independent fixtures. Each helper starts with fresh memory from the verified Classic executable and synthetic map, rule and faction data. The recorder compared the complete batch twice on Unicorn 2.1.4 with pefile 2024.8.26. [Cases](../cases/classic-smac-tiles.json) · [Observations](../observations/smac-gog-classic-tiles.json)

| Contract | Cases | Inputs and observable units |
| --- | ---: | --- |
| Base square | 504 | All seven faction slots, base indices 0, 1 and 7, two coordinates, bare land, river land and sea. Headquarters and Recycling Tanks vary independently. Returns nutrients, minerals and energy per turn. |
| Land worker | 576 | Factions 1 and 7, all nine rainfall/rockiness pairs, eight bare, farm, mine, road and forest configurations, two source-rule profiles and ownership of the shared cap technology. Returns all three per-turn yields. |
| Land and sea worker | 743 | Staggered 8×8 world, worked square (4,4), faction 1 and empty-facility base at (2,4). The original reports the resource bonus type, each per-turn yield, its reduction-counter value and the energy helper's base-energy cache. |
| Former | 568 | Single vehicle on (2,2), action IDs 0–18, two project switches, Super Former and Fungicide Tanks, land and sea chassis, remaining movement and work already on the tile. Returns signed remaining turns and contribution points. |

The two shared contracts reproduce the existing expansion inputs, including the 4×4 world, cap ownership, source-rule profiles and independent facility flags. Every paired input and each integer output matched across the editions, covering 1,080 cases. The Classic base record occupies 304 bytes. The paired Classic fixtures write the facility bit field at offset 140 and the associated faction and position into the selected record. The nutrient, mineral and energy routines read these records through their own Classic references. [Base-square inputs](../economy/cases/base-square-resources.json) · [Land-worker inputs](../economy/cases/land-worker-resources.json)

For the larger worker contract the land profiles vary rainfall, rockiness, mine and road combinations, farm, forest, solar collector, soil enricher, condenser and borehole. Sea profiles cover three depths with kelp, platform and tidal improvements. Both include fungus, monoliths and explicit nutrient, mineral and energy bonuses. The optional cap switch sets all three synthetic cap technologies and the platform technology. Fungus cases control the faction's three already-calculated fungus ratings and PLANET separately. Numeric bonus types are returned directly by Classic. The energy and reduction scratch fields begin at zero for each call.

One mineral-bonus borehole returned 0 nutrients, 8 minerals and 2 energy. Its energy call recorded a reduction of 4. With PLANET −3 and fungus ratings of 4/5/6, a deep sea fungus square at altitude band 1 returned 1/0/0. The otherwise identical shelf square in band 2 returned 1/2/3. All triples use nutrient/mineral/energy order. [Recorded worker cases](../observations/smac-gog-classic-tiles.json)

The Former estimate entry uses a synthetic ordinary land or sea Former with one chassis move, movement multiplier 3 and reactor 1. The fixture selects Classic Terraforming Unit slot 15, with plan 9. Its vehicle has no damage, home base or stack partners. Rule turns may be overridden, including separate values for upgrading farms and roads. The ability, movement, morale and prerequisite dependencies execute original instructions. The Classic switch table is read from the pinned local image. Work done is an unsigned byte and includes 255 as an over-completion boundary. Some edited terrain and sea/action combinations are synthetic queries to the estimate helper. Legality, world mutations, work completion, additional Formers, end-turn timing, prices and interface behavior remain outside this contract.

To regenerate the synthetic cases and record the original, run from the repository root with the reference environment installed and the local Classic executable available.

```sh
python3 tools/behavior-tests/generate_classic_smac_tiles.py
PYTHONPATH=tools/behavior-tests tools/behavior-tests/.venv/bin/python tools/behavior-tests/compare.py record \
  --repeat 2 --timeout 600 --cases tools/behavior-tests/cases/classic-smac-tiles.json \
  --command 'tools/behavior-tests/.venv/bin/python -m classic_smac.tiles --exe /path/to/terran.exe' \
  --output /tmp/classic-smac-tiles-repeat2.json
PYTHONPATH=tools/behavior-tests python3 -m unittest test_classic_smac_tiles_original -v
```
