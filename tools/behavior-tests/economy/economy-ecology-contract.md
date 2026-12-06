# Base terraforming, mineral accounts and eco-damage

`economy.base_eco_damage.v1` observes two points in one synthetic base's
calculation on GOG Alien Crossfire 2.0. The first is the signed terraforming
weight after the final 21-square radius scan inside `base_yield`. The second
is the completed mineral ledger and raw eco-damage score after `base_minerals`
returns. The mineral intake supplied to the second stage is an independent
input, so the same tile fixtures can be compared at a controlled production level.

## Fixture and inputs

Base 0 is at (8, 8) on a flat 16-by-16 map with eight staggered tiles per row.
Its population is eight and its owner is human faction 1. Unlisted tile and base
fields start at zero. Facilities are explicit installed bits. The project
locations read by the fixture are unbuilt. A new guarded emulator is created
for each case, and the two stages in that case share the same base record.

| Input | Unit or accepted values |
| --- | --- |
| `minerals` | Initial mineral intake for this base calculation, 0–200 minerals |
| `clean_mineral_modifier` | Faction's existing clean-mineral adjustment, 0–64 mineral points |
| `planet` | Pending social PLANET rating, −6 through +6 |
| `difficulty`, `native_life` | Faction difficulty 0–5, and map native-life setting 0–2 |
| `tech_ranking`, `transcendent_techs` | Supplied faction counters, 0–180 and 0–89 respectively, with transcendent count bounded by ranking |
| `convoy_in`, `convoy_out` | Mineral convoy amounts, each 0–16 minerals |
| `unit_upkeep` | Already assessed force-maintenance cost, 0–32 minerals |
| `facilities` | Distinct installed facility names from the list below |
| `tiles` | Up to 21 distinct original radius slots. Each has a `slot` index (0–20), a boolean `worked` flag and an `items` list of distinct improvements |

The supported facilities are `tree_farm`, `hybrid_forest`,
`robotic_assembly_plant`, `nanoreplicator`, `quantum_converter`,
`genejack_factory`, `centauri_preserve` and `temple_of_planet`. Tile items
are `road`, `magtube`, `mine`, `solar`, `farm`, `soil_enricher`, `forest`,
`condenser`, `echelon_mirror` and `thermal_borehole`. Omitted slots are
unworked and empty. Slot order comes from the pinned executable's two radius
coordinate tables. The concentrated worked-tile and standalone facility
fixtures also exercise combinations independently of construction prerequisites
and population-based worker assignment.

## Outputs and original execution

| Output | Observed value |
| --- | --- |
| `terraform_weight` | Signed intermediate terraforming points at the end of the radius scan |
| `mineral_intake` | Processed base intake in minerals, after the mineral helper |
| `mineral_consumption`, `mineral_inefficiency` | Mineral consumption and mineral inefficiency fields |
| `mineral_surplus`, `final_mineral_surplus` | Signed mineral surplus and the separate final-surplus field |
| `eco_damage` | Raw integer base eco-damage score. Values above 100 are retained |

The adapter enters the radius scan at `0x004E934C` and samples its destination
before `0x004E9544`. It then calls the full mineral routine at `0x004E9CB0`.
Both stages execute the pinned program's instructions, including its facility
and bit-count helpers. The observations identify each permitted code range and
the SHA-256 digests of the executable and the four Python sources used to record it.

The repeat-2 record contains 96 radius matrices, 21 single-borehole placements,
150 clean-mineral boundary cases, 64 facility combinations, 90 difficulty/life/
PLANET cases and seven convoy/upkeep ledgers. The clean-mineral cases start
from supplied faction adjustments. Adjustment accrual, founding, worker
selection, tile yield production, unit support eligibility, sanctions, event
rolls, fungal blooms and subsequent world changes are outside the contract.
Only the SMAX executable is covered.
