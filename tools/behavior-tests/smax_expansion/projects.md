# Secret Project effects on energy accounts and facility redundancy

`smax.project_energy_and_redundancy.v1` follows a base's economy, psych and labs through four points in the original energy update. The 1,433 cases also call the original facility-redundancy predicate for the Energy Bank and Aerospace Complex. The Planetary Energy Grid and Cloudbase Academy are the expansion projects under test. The Supercollider, Theory of Everything and Space Elevator provide local research and economy effects for the project-placement and stacking matrices.

## Fixture

Three size-one bases occupy (4, 4), (6, 4) and (8, 4) in original staggered coordinates. The first is the current base and headquarters. The first two share the chosen faction slot (1–7). The third belongs to the next slot, wrapping after seven. Factions have no treaties, research rule bonuses or alien flags. The active faction has EFFIC 0. Expansion rules are enabled. Convoy income and expenditure, specialists and statistics-upkeep mode are zero.

| Input | Meaning |
| --- | --- |
| `projects` | Each of the five named projects has one host state. The accepted states are `unbuilt` (−1), `destroyed` (−2), `local` (base 0), `same_owner` (base 1) and `foreign` (base 2). All other projects start unbuilt. |
| `facilities` | Physically installed facilities at base 0. The independent switches are Energy Bank, Network Node, Biology Lab, Fusion Lab and Research Hospital. The HQ is always present. |
| `intake`, `psych`, `labs` | Supplied whole energy units (0–12,000) and slider ticks (0–10 each, combined at most ten). A tick represents ten percentage points. |
| `mineral_surplus` | Already assessed base mineral surplus, from −32 to 255 minerals. |
| `current_stockpile`, `previous_stockpile` | Set the current and previous production fields independently to Stockpile Energy (−69) or unit 0. |

## Outputs

Each `base_energy` call begins at 0x004EB560. The four triplets are read from the same emulated base, in whole economy, psych and labs points. Machine state carries through each stop.

| Output | Observation point |
| --- | --- |
| `allocation` | Initial slider allocation at 0x004EBA5A |
| `after_projects` | After facility and project bonuses, at 0x004EC16D |
| `before_stockpile` | After slider imbalance, immediately before the Stockpile Energy check at 0x004EC32F |
| `before_mood` | After stockpile accounting and before citizen mood processing at 0x004EC39A |
| `redundant` | The two boolean results from `redundant` at 0x005BA030. A fresh call queries facility 7 (Energy Bank) or 29 (Aerospace Complex) for the active faction with the same project distribution. |

The suite includes 512 project placement and physical Energy Bank cases, 175 Cloudbase/Grid host pairs across all seven owners, 420 Stockpile production-switch and mineral-rounding cases, all 66 legal slider positions at three energy intakes, and 128 physical facility combinations with local and foreign Grid controls.

At 19 energy with five labs ticks, the baseline split was 9 economy and 10 labs. A Grid in the second base raised economy to 14. With a local Space Elevator, local Theory of Everything and local Supercollider, the base reached 18 economy and 40 labs without the Grid or an Energy Bank. With a physical Bank and a Grid elsewhere in its faction, that combination produced 28 economy and 40 labs.

At seven surplus minerals with both production fields set to Stockpile Energy, economy moved from 2 to 7 with the Grid elsewhere in the faction. It moved from 1 to 5 with a foreign Grid. Switching just one production field to Stockpile held the local Grid fixture at 2. Physical installation of an Energy Bank alone left the project redundancy predicate false.

These observations end before citizen mood and treasury posting. Constructing or destroying a project, production availability, physical facility installation, Aerospace Complex unit and orbital benefits, and Space Elevator deployment are outside this contract.

[Cases](../cases/smax-expansion-projects.json) · [Observations](../observations/smacx-gog-2.0-smax-expansion-projects.json)
