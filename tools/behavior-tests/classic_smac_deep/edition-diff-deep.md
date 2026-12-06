# Classic SMAC and Alien Crossfire deep comparison

Of **20,486** Classic cases with identical public inputs and the same contract in SMAX, **19,564 match on the complete output**. Another **654** agree on every comparable artillery field and have two additional scratch flags in the SMAX archive. The remaining **268** have observed value differences in movement quotes, probe-rate returns, scores or research choices. [Comparison code](edition_matrix.py) · [Offline regression tests](../test_classic_smac_deep_diff_original.py)

| Suite and algorithm | Exact | SMAX-only field | Different values | Classic only | SMAX only |
| --- | ---: | ---: | ---: | ---: | ---: |
| diplomacy · `diplomacy.classic_two_party_atrocity.v1` | 0 | 0 | 0 | 778 | 0 |
| diplomacy · `diplomacy.council_votes_and_eligibility.v1` | 874 | 0 | 0 | 0 | 257 |
| diplomacy · `diplomacy.friction_mood_patience.v1` | 1,081 | 0 | 0 | 0 | 0 |
| diplomacy · `diplomacy.two_party_atrocity.v1` | 0 | 0 | 0 | 0 | 842 |
| diplomacy · `probe.base_mind_control_price.v1` | 1,245 | 0 | 0 | 0 | 0 |
| diplomacy · `probe.morale_and_mission_rates.v1` | 977 | 0 | 70 | 0 | 1,022 |
| combat-world · `combat.artillery_strengths.v1` | 0 | 654 | 0 | 0 | 0 |
| combat-world · `combat.interceptor_dispatch.v1` | 1,215 | 0 | 0 | 0 | 0 |
| combat-world · `unit.prototype_ability_cost.v1` | 255 | 0 | 0 | 460 | 696 |
| combat-world · `unit.upgrade_energy_quote.v1` | 761 | 0 | 0 | 0 | 0 |
| combat-world · `world.movement_step_cost.v1` | 1,549 | 0 | 50 | 0 | 0 |
| ai-map · `map.seeded_bonus_pod.v1` | 1,664 | 0 | 0 | 0 | 0 |
| ai-map · `map.tile_climate_edit.v1` | 512 | 0 | 0 | 0 | 0 |
| ai-map · `map.tile_elevation.v1` | 2,258 | 0 | 0 | 0 | 0 |
| ecology-garrison · `economy.base_eco_damage.v1` | 428 | 0 | 0 | 0 | 0 |
| ecology-garrison · `economy.garrison_support_psych.v1` | 906 | 0 | 0 | 0 | 142 |
| ai-mapgen · `ai.design_armor_budget.v1` | 72 | 0 | 0 | 0 | 217 |
| ai-mapgen · `ai.design_best_reactor.v1` | 97 | 0 | 0 | 0 | 0 |
| ai-mapgen · `ai.design_pick_chassis.v1` | 673 | 0 | 0 | 0 | 0 |
| ai-mapgen · `ai.design_weapon_budget.v1` | 553 | 0 | 0 | 0 | 96 |
| ai-mapgen · `faction.score_and_rankings.v1` | 1,141 | 0 | 72 | 0 | 0 |
| ai-mapgen · `map.zone_of_control.v1` | 1,425 | 0 | 0 | 0 | 0 |
| ai-mapgen · `technology.ai_valuation_and_selection.v1` | 1,878 | 0 | 76 | 0 | 242 |
| **Total** | 19,564 | 654 | 268 | 1,238 | 3,514 |

Each row counts a Classic case once. The SMAX-only column counts archive rows without a Classic peer under the same contract. Both records must pass request and per-case fingerprint validation, declare exactly two runs and identify the correct executable SHA-256. The join key uses the versioned algorithm and canonical JSON input, including field types and list order. Equivalent inputs with conflicting outputs fail validation. Case IDs locate witnesses independently of the join. The comparison checks the full typed output tree, including mutated state, display fields and the final RNG seed.

## Differences in shared fields

| Contract | Cases | Observed difference |
| --- | ---: | --- |
| Probe rate return | 70 | At risk −1 both editions publish `100%`. Classic returns effective morale (2–6 here) and SMAX returns −1. All published text and grammar fields agree. |
| Movement cost | 50 | On fungus entry, conventional infantry in raw design slot 15 costs Classic 3, 9 or 12 movement subunits versus SMAX 1. Slot 19 costs 12 versus 3. The four price-pair counts are 14, 8, 14 and 14 respectively. |
| Faction score | 72 | With raw player flag 0x100000 the victory component differs, along with the total and stored score. In `flags1048576-none-coop0-turn0` the victory components are 0 and 2,000 and totals are 7 and 2,007, in Classic and SMAX order. All 194 might/rankings cases agree. |
| Research selection | 76 | 48 human choices differ in both selected ID and final seed, eight differ only in seed and eight differ only in selected ID. Twelve computer choices differ only in selected ID. In `choose-0-0-0--1-0`, Classic selects 87 with seed 3,519,870,697. SMAX selects 0 with seed 1,196,435,762. Every direct technology valuation matches. |

These comparisons preserve numeric IDs and flags. The movement witnesses use synthetic conventional infantry at slots that SMAX associates with the Spore Launcher and Fungal Tower. They establish costs for the stated inputs. At `fungus-1080`, the cost is 9 in Classic and 1 in SMAX. An independent repeat-2 control run in both editions changed only the design slot to 8, 14, 16 or 20 for each differing case. All 200 control pairs matched. The checked-in report and tests calculate their totals solely from the archived inputs. [Movement and artillery contract](combat-world.md) · [Diplomacy contract](diplomacy.md) · [AI and scoring contract](ai-mapgen.md)

## Artillery and edition-specific inputs

All 654 artillery cases agree on strengths, morale, ordered modifiers and terrain labels. Only the SMAX recording has a separate `battle_state` field, with value `[0, 0]` throughout this grid. Classic stores the measured morale values beside its display counters. The matrix preserves the absent field in the raw comparison. No comparable combat value differs. [Artillery contract](combat-world.md)

The 1,238 Classic-only rows consist of 460 ability-cost cases using Classic slot 23 and 778 atrocity cases with a distinct versioned contract. The 3,514 SMAX-only rows include expansion ability/component slots, alien Council rosters, expansion probe equipment and facilities, Brood Pits, expansion-enabled tech fixtures, and the original SMAX atrocity contract. No one-sided row contributes to an equality or difference count.

## Analogous atrocity events

The SMAX atrocity archive uses an alien actor and enables the expansion. Classic uses terrestrial factions and has no species argument. Within those different worlds, 778 fixtures share the same explicit input. In the 472 Classic calls that return naturally, all nine common output fields match the SMAX record. The other 306 Classic calls reach the sanction notice. The adapter records the pre-notice state and separately executes the original post-dismissal balance update with the observed pending duration. With that conditional balance, all nine projected fields also match. These 778 projections sit outside the shared-contract totals. The witness output preserves the pre-notice balance as well as the projection. [Atrocity checkpoints](diplomacy.md)

## Reproduce the matrix

Run from the repository root with system Python. The JSON lines for differing rows include both outputs, every differing path, the input and both case IDs. The `expected` side of a field difference is Classic and the `actual` side is SMAX. Exact, Classic-only and SMAX-only rows can also be requested using `--rows equal`, `--rows classic_only` or `--rows smax_only`.

```sh
export PYTHONPATH=tools/behavior-tests
python3 -m classic_smac_deep.edition_matrix --table
python3 -m classic_smac_deep.edition_matrix --rows different
python3 -m classic_smac_deep.edition_matrix --atrocity-projection
```
