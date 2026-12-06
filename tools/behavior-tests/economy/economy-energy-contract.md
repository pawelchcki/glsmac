# Base energy allocation in Alien Crossfire 2.0

`economy.base_energy_allocation.v1` observes a single non-alien base’s energy calculation in GOG `terranx.exe`, SHA-256 `01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf`. Each case starts at the entry to `base_energy` (0x004EB560) in a fresh Unicorn x86 instance. The original code calls `black_market` (0x004EA1F0) with the fixture base selected. The adapter observes three stages of the same execution and stops immediately before the call to citizen mood processing.

## Fixture inputs

| Field | Meaning and accepted values |
|---|---|
| `width`, `flat` | Even width from 16 to 256 in original map-coordinate units. A boolean selects flat or horizontally wrapping geometry. |
| `base_xy`, `hq_xy` | Original staggered [x, y] coordinates, with matching x/y parity, x within the map width and y from 0 to 127. Equal positions put the HQ in the selected base. A different position creates a second base of the same faction with an HQ. A null HQ leaves a single base without an HQ. |
| `faction_id`, `efficiency` | Selected faction slot 1–7 and its pending integer EFFIC rating from −6 to +8. |
| `intake` | Base energy intake in whole energy units, 0–12,000, before convoy adjustments. |
| `convoy_in`, `convoy_out` | Incoming and outgoing convoy energy in whole units, 0–128 each. |
| `psych_tenths`, `labs_tenths` | Each slider ranges from 0 to 10, with sum at most 10. A tick represents ten percentage points. The balance is the economy allocation. |
| `facilities` | A list of unique installed facilities selected from `childrens_creche`, `energy_bank`, `network_node`, `biology_lab`, `hologram_theatre`, `tree_farm`, `hybrid_forest`, `fusion_lab`, `quantum_lab`, `research_hospital`, and `nanohospital`. |

The current base occupies slot zero, with population one and zero specialists. All bases have the same owner. Expansion rules are enabled, faction research bonuses and diplomacy flags are zero, all secret projects are unbuilt, and statistics-upkeep mode is off. Facility flags model installed buildings even for combinations that would require prerequisites during normal play.

## Observations

| Output | Observation point and unit |
|---|---|
| `intake`, `consumption`, `inefficiency`, `surplus` | Whole energy units read from the selected base after the HQ scan and loss calculation. Intake includes the incoming convoy. Surplus is signed. |
| `allocation` | Raw economy, psych and labs split at 0x004EBA5A, before any specialist or facility adjustments. |
| `with_facilities` | The same three counters at 0x004EC16D after facility effects. |
| `final` | The same three counters at 0x004EC39A after the slider-imbalance adjustment and before citizen mood processing. |

Each triplet holds whole base output points per turn. The contract ends before drones, talents, riots or golden ages are evaluated. Commerce, stockpiling, specialist assignment, secret project benefits, multiple candidate HQs, alien energy grids, faction-wide statistics, tile yield generation and treasury posting are outside scope. Width varies the distance geometry. The fixture makes no claim about separate map-size presets or how the game derives the incoming EFFIC rating.

## Recorded matrices

The 1,625 cases exercise all 66 legal slider positions at eleven intake values, including 9,998 through 10,000. They cover all 128 combinations of the seven requested multiplier buildings at two energy levels, plus separate Biology Lab, Hologram Theatre and Nanohospital checks. The HQ matrix crosses flat and wrapping maps at three widths with seven EFFIC ratings, both Children's Crèche states, and five HQ placements. A separate matrix crosses fifteen EFFIC ratings with eleven labs allocations. Convoy cases cover net deficits, zero surplus, and positive balances across all seven faction slots.

The repeat-2 record is `observations/smacx-gog-2.0-economy-energy.json` relative to the behavior-test root. Reproduction requires the pinned executable and optional reference dependencies. The committed unit tests verify the evidence using the Python standard library.
