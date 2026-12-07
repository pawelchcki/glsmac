# Former work estimate and elevation fee

This suite records 1,016 single-Former estimates and 532 elevation fee quotes from GOG Alien Crossfire 2.0. Each result comes from a fresh guarded Unicorn instance running the pinned executable. Each estimate has a second independent call for the Former’s work contribution. Only the fee’s four-byte base-search scratch field can change outside the stack.

## Work estimate

`world.former_work_estimate.v1` returns the signed integer `remaining_turns` from the estimate mode of `action_terraform` at `0x004C9B00`, and `contribution_points` from `contribution` at `0x004C9A50` for the supplied order. Work points are raw counter units. An ordinary unmodified Former contributes two points on a farm. The time estimate accounts for work already stored and available movement this turn. A zero estimate is observable. Synthetic work counters that exceed the requirement can produce negative estimates, which the recording preserves.

| Input | Meaning |
| --- | --- |
| `action` | Rule slot 0–18 in the table below |
| `altitude` | Integer map class 0–7. Classes 0–2 select the synthetic sea Former, and 3–7 the land Former |
| `rockiness` | Integer 0 flat, 1 rolling, 2 rocky |
| `items` | Array of distinct tile flags chosen from `farm`, `road`, `river`, `forest` and `fungus`. Omitted flags are clear |
| `rule_turns` | Integer 1–32 in each referenced ordinary terrain rule row |
| `advanced_rule_turns` | Integer 1–32 in the Soil Enricher and Mag Tube rule rows. The selected prerequisites allow automatic promotion of an existing land farm or a road |
| `super_former`, `fungicidal` | Boolean design ability bits |
| `weather_paradigm`, `xenoempathy_dome` | Boolean ownership by the Former’s faction. Each absent project has no host base |
| `moves_spent` | Movement thirds already spent, 0–3. Each synthetic undamaged chassis has one movement point per turn |
| `work_done` | Raw unsigned byte 0–255 of accumulated work in the vehicle |

| Slot | Order | Slot | Order |
| ---: | --- | ---: | --- |
| 0 | Farm / Kelp Farm | 10 | Remove Fungus |
| 1 | Soil Enricher | 11 | Plant Fungus |
| 2 | Mine / Mining Platform | 12 | Condenser |
| 3 | Solar Collector / Tidal Harness | 13 | Echelon Mirror |
| 4 | Forest | 14 | Thermal Borehole |
| 5 | Road | 15 | Aquifer |
| 6 | Mag Tube | 16 | Raise Land / Sea Floor |
| 7 | Bunker | 17 | Lower Land / Sea Floor |
| 8 | Airbase | 18 | Level Terrain |
| 9 | Sensor Array | | |

Human faction 1 has one Former at (2, 2), no home base, no stack companions, morale level 2, neutral faction morale and no Maritime Control Center. The prototype occupies predefined slot 1 with a terraforming weapon. The nominal terrain rows are synthetic and can be edited independently of the executable. Cases exercise both movement endpoints and their neighbors, odd rates, project stacking, existing road and farm flags, terrain penalties, and progress-counter boundaries. All land and sea action queries exercise the estimate interface directly. Action availability, technology acquisition, sea order legality, assigning the order, cooperative work, completion, rendered menu text and physical tile changes are outside the contract.

## Elevation fee

`world.elevation_fee.v1` calls `terraform_cost` at `0x004C9420` for human faction 1 on tile (2, 2). The fee helper used by elevation commands has no raise/lower direction parameter. The output `energy_credits` is the integer quote. `final_base_search_distance` is the signed raw search scratch value after the final original base lookup. The no-match sentinel is 9999. The base-search metric and the fee’s own distance calculation have distinct units and uses. All original base searches execute on the supplied ordered records.

| Input | Meaning |
| --- | --- |
| `altitude` | Raw altitude class 0–7 of the target |
| `fungus` | Boolean tile fungus bit |
| `flat_map` | Boolean. A flat map has horizontal edges, a cylindrical map wraps horizontally. Both use a 256 × 256 native coordinate grid |
| `bases` | Ordered array of zero to three distinct bases. Each has integer staggered `x` and `y` in 0–255 of equal parity, `owner` 1 (actor) or 2 (foreign), and `population` 1–64 |
| `doctrine_air_known` | Boolean. Faction 2 owns Doctrine: Air Power when set. Otherwise the technology has no owners |
| `discount` | Boolean terraforming faction-rule flag on faction 1 |
| `pact` | Boolean directed pact flag from faction 1 to faction 2 |

The matrix covers every altitude class, fungus at multiple depths, missing/own/foreign/mixed bases, near and distant placements, horizontal wrapping, asymmetric populations, influence from foreign bases, pact status, discount, saturated fees and base list ordering. These calls observe neither command authorization nor the UI’s choice of when to request a quote. They exclude debiting energy, territorial permission, the resulting elevation and neighboring tiles.

## Reproduction

From the repository root, generate a fresh case file or direct a new repeated capture to a separate output path.

```sh
python3 tools/behavior-tests/generate_world_terraform.py --output /tmp/world-terraform.json
python3 tools/behavior-tests/compare.py record --repeat 2 --timeout 120 \
  --cases /tmp/world-terraform.json --output /tmp/world-terraform-observations.json \
  --command 'tools/behavior-tests/.venv/bin/python tools/behavior-tests/world_rules/world_terraform_original.py --exe /path/to/terranx.exe'
```

The observation metadata binds the executable, adapter, shared runner and oracle. The cases and evidence use the repository’s version 1 comparison protocol. The suite supplies original reference observations only.
