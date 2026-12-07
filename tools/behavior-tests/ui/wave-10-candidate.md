# Wave 10 candidate verification

The starting revision was `561870b2f8a59ce125e499b5fec854dd981daa5f` on `feat/traced-w10-mp-queues-editor`. The inputs are the clean contracts and their recorded cases and observations. Each Python replay reads the original JSON and obtains the candidate result separately from GLSMAC.

## Recorded comparisons

A checkpoint can contain many observations, including geometry, labels, faction state and controls. The following counts identify the fields or actor records actually compared. A sampled checkpoint does not establish a match for the entire screen.

| Multiplayer observation | Executed comparison |
| --- | --- |
| classic-pbem-transfer | 5/5 published censuses with seven seats, 21 bases, 64 units and home assignments. All three activation movement changes match. A separate recipient process loaded a byte-identical copy of the sender's candidate save. The replay compares the covered handoff, filename, folder, cancel and selection. |
| classic-hotseat-dogpile-believer | 6/6 stages, 5/5 city rows and 9/9 technology rows. All eight overview fields, four policies and two relationships match, including 300 credits. |
| classic-hotseat-dogpile-round | Both objective counts (11 Hive, 0 Spartan), both privacy screens, five warning selections, canceled turn and the following Hive campaign at MY2252 with 449 credits. The closing call and objective overlays use the mounted presenter. |
| classic-hotseat-dogpile-seeded | Three independent recipient processes with the declared seeds. Each matches 21/21 bases and 44/44 human unit names and positions. See the separate Believer result below. |
| classic-hotseat-dogpile-world | 2/2 censuses with all 21 bases and 64 units. The replay compares occupancy and supported terrain fields on 2,048/2,048 tiles in each census. The order matches cover 61/64 Hive and 60/64 Spartan opening records. Altitudes, unrepresented raw tile flags and raw order 24 remain unverified. |
| multiplayer-locations | 10/10 semantic checkpoints and 6/79 element rectangles (the outer windows). |
| multiplayer-setup | 10/10 semantic checkpoints including the transport, role, selection and cancel paths. |
| tcp-loopback | 16/16 semantic checkpoints and 12 outer frames. Host and Join input, retry and return to title run through the mounted menus with an injected failed-provider callback. No successful lobby appears in the original recording. |

The PBEM test copies a candidate archive between local directories. The observation establishes the in-game transfer surfaces. The verification does not exercise email transport, an original-format save, GPU pixels or a DirectPlay provider.

### Seeded Believer AI

| Declared seed | Recorded units | Candidate units | Matched name and position | Remaining difference |
| ---: | ---: | ---: | ---: | --- |
| 1 | 19 | 20 | 18/19 | An extra Probe Team survives and the eastern Chaos Rover ends on a different tile. |
| 2 | 20 | 20 | 18/20 | A Chaos Squad and the eastern Chaos Rover end on different tiles. |
| 3 | 22 | 20 | 19/22 | The two Unity Rovers are absent and the eastern Chaos Rover ends on a different tile. |

Full Believer roster and position equality is **0/3 seeds**. The scoped checks assert all bases, both human armies, the stable twelve-unit Believer subset and the naval design replacement at (6,28). The direct replay prints the missing and extra units at each seed. A separate run with `--require-exact-ai` exited 1 on this shipping runtime after testing all three seeds. The recording establishes the final actor changes but contains no intermediate action establishing how the extra rovers arrived or the probe disappeared.

The subsequent investigation on `feat/traced-features` joins each seeded roster to the separately recorded [corrected home slots](classic-dogpile-home-slots.md). Both Unity Rovers appearing under seed 3 have no home base. The missing seed-1 Probe Team is the one based at From On High. The map gains the explicit resource bit at (32,28) in all three runs. No explicit pod bit changes. Only seed 3 adds the pod-disabled bit at (29,29), (33,29) and (30,30). The public map rows omit the saved map seed and elevation needed to recover implicit pod placement. The records also omit intermediate Probe missions, pod draws and base production queues.

The replay now checks each whole inventory against the three witnessed inventories, including design, home, damage and multiplicity. On the follow-up run all three candidate inventories matched the recorded seed-2 inventory. All three matched the 17 invariant Believer positions. The stationary Hand of God Probe spent six movement thirds against nine recorded. The From On High Chaos Rover now retains its unused movement on reaching a friendly city. Its three edges spend five thirds against six recorded, down from nine when stopping discarded its remaining movement. The Righteous Sentence Chaos Rover traveled via (30,30) and (30,32) to (30,34), outside the three recorded outcomes. The default comparison rejects an unwitnessed complete outcome and reports these differences. A separate site regression exercises recovery of one independent Unity Rover from a land pod, the scenario prohibition on vehicle rewards, and rollback. The source of the two historical arrivals remains open.

| Classic city observation | Matched fields | Sampled checkpoints |
| --- | ---: | ---: |
| queue-tech-invalidation | 58/58 | 10/52 |
| queue-turn | 36/36 | 7/40 |
| queued-facility | 67/67 | 14/62 |
| governor-base-scope | 156/156 | 19/35 |
| base-locator-preference | 19/19 | 11/16 |
| military-nexus | 86/86 | 10/12 |
| project-orbital-reports | 37/37 | 10/20 |

These samples cover queue promotion after tech revocation, completion, facility installation, edits scoped to selected bases, Locator zoom and recentering, Military Nexus unit filters and early orbital and project report controls. The Military Nexus loss ledger also has candidate save/resume and rollback checks. The recorded early orbital report has empty attack targets. Populated attack lists, original glyph and sprite extents and map-pan paint remain unverified.

| Scenario or compact observation | Matched fields | Sampled checkpoints |
| --- | ---: | ---: |
| classic-scenario-base-facilities | 25/25 | 10/25 |
| classic-scenario-edit-owner | 20/20 | 9/32 |
| classic-stock-scenario-turn | 41/41 | 14/15 |
| crossfire-compact-save-restart | 21/21 | 12/17 |
| crossfire-preferences-restart | 10/10 | 7/12 |
| crossfire-city-rename | 27/27 | 11/12 |
| crossfire-report-navigation | 34/34 | 15/19 |

The replay checks save selection and summary, city and report navigation, the owner picker, facility state and stock Explore turn income and production. Fresh native processes read the same persisted profile. The WASM worker writes and reopens its own save archive and checks the candidate state of seven players. Explore uses equivalent worker plots. Exact original plot assignments, full actor identity, the complete Datalinks catalog, software exit, glyph rendering, audio and timing remain unverified.

## Gameplay outside the 22 observations

- A diplomatic loan records borrower, lender, annual installment and payments remaining. The quoted 83-credit advance carries 100 installments of two. Other principals use a candidate installment of one credit per 50 borrowed, rounded up. Collection defers a whole installment when the borrower lacks funds and ends when either participant retires. Energy Banks includes the net annual loan amount. The clean loan recording ends after acceptance. The candidate test follows the loan schedule through its hundredth payment and the following year.
- Incite Drone Riots suspends production through the following turn. Assassinate Prominent Researchers clears accumulated research. Field Untraceable Capture uses the displayed 50% capture and 0% survival odds, debits the quote, and leaves diplomatic relations untouched. Both capture branches and rollback run on native units. The city effects and their duration are candidate rules. The recorded mission menu names Incite Drone Riots and supplies no separate Genetic Plague execution.
- The setup form transfers eighteen independent flags. Victory gates, Look First, Tech Stagnation, Spoils of War, Intense Rivalry, Unity survey and scattering, random events, Time Warp, Iron Man and randomized AI settings have game consumers. The clean setup recording identifies the No Unity Survey checkbox and the prior implementation identifies Blind Research and Do or Die. The other ordinal assignments, Time Warp opening grants, AI behavior and event policy are candidate choices. A generated world checks an unsettled start, the Time Warp grants, the mission year and 128/128 surveyed tiles. Their full original campaign effects remain unverified.
- The capital context menu submits queued movement, a production delivery destination, enhancement removal, landmark naming and disband through the game event paths. Square information reads the selected tile. The clean context-menu record establishes its painted choices and the Zoom interaction. Candidate regression covers the additional route, improvement and rollback behavior.

## Reproduce

From the checkout, configure and build FastDebug with Emscripten 4.0.22, then stage the compiled TypeScript modules alongside the runtime.

```sh
source /home/pawel/reimplementation/smac-wasm/.emsdk/emsdk_env.sh
emcmake cmake -S . -B build/wasm -DCMAKE_BUILD_TYPE=FastDebug
node tools/scripts/contracts.mjs --cpp build/wasm/generated/script-contracts.h
cmake --build build/wasm --target GLSMAC -j6
node tools/scripts/build.mjs --runtime-js build/wasm/bin/GLSMAC.js --stage build/wasm/bin/scripts
npm run scripts:types
npm run scripts:lint
npm run scripts:format
npm run scripts:test
runtime=build/wasm/bin/GLSMAC.js
python3 tools/behavior-tests/ui/multiplayer_trace_candidate.py --runtime "$runtime"
python3 tools/behavior-tests/ui/dogpile_transfer_candidate.py --runtime "$runtime"
python3 tools/behavior-tests/ui/classic_city_reports_candidate.py --runtime "$runtime"
python3 tools/behavior-tests/ui/editor_compact_candidate.py --runtime "$runtime"
python3 tools/behavior-tests/fast.py --runtime "$runtime" --jobs 2 --timeout 300 \
  --suite wave10-multiplayer --suite wave10-dogpile --suite classic-city-reports \
  --suite editor-compact-replay --suite compact-rename-replay --suite compact-report-replay \
  --suite compact-restart-replay --suite campaign-subactions \
  --suite wave5-probe --suite diplomacy-native --suite map-presentation
```

## Verification environment

FastDebug with Emscripten 4.0.22 (`0f3d2e62b`), CMake 4.2.3, Node v24.10.0 and Python 3.14.3. The shipping runtime hashes include `GLSMAC.wasm` SHA-256 `b04e1ee3a986bc650aa7a287f859d6bff2d30baa928e8b893e1385ab7a9dd3b8`, `GLSMAC.js` SHA-256 `60c44313f3b82ab948200b3ba8da6941070db493884006cdaa2e86ccfb52862e`, and the staged TypeScript manifest SHA-256 `cd619b9bf1c47e997f034c6684d2bc82a4f9b9c2779c05d6aedbda1e25330760`.

The focused headless run passed **11/11 suites** with 61 scenarios and 457 assertions. Type checking, ESLint and Prettier passed. The Node suite passed **112/112** with zero skipped. All four Python comparator modules compiled with Python 3.14. The complete hot lane is reserved for the integration coordinator.

## Changed files

113 files in this wave, grouped by directory.

| Directory | Files |
| --- | --- |
| `GLSMAC_data/default/game` | `computer_land_orders.gls.js`, `custom_rules.gls.js`, `ecology.gls.js`, `events.gls.js`, `headquarters_reports.gls.js`, `military_losses.gls.js`, `probe_operations.gls.js`, `research_policy.gls.js`, `terraforming_automation.gls.js` |
| `GLSMAC_data/default/game/event` | `despawn_unit.gls.js`, `destroy_enhancement.gls.js`, `edit_technology.gls.js`, `process_base_production.gls.js`, `set_delivery_base.gls.js` |
| `GLSMAC_data/default/game/world` | `default.gls.js`, `dogpile.gls.js`, `dogpile_orders.gls.js`, `dogpile_roster.gls.js`, `explore_capital.gls.js`, `stock_scenario.gls.js` |
| `GLSMAC_data/default/ui/parts/game` | `base_locator.gls.js`, `city_production_report.gls.js`, `compact_load_summary.gls.js`, `diplomacy_text.gls.js`, `dogpile_seat.gls.js`, `hotseat_handoff.gls.js`, `load_game.gls.js`, `research.gls.js`, `save_game.gls.js`, `victory.gls.js` |
| `GLSMAC_data/default/ui/parts/game/bottom_bar` | `mini_map.gls.js` |
| `GLSMAC_data/default/ui/parts/game/menu` | `base_context.gls.js`, `base_context_orders.gls.js`, `unit_logistics.gls.js` |
| `GLSMAC_data/default/ui/parts/game/popup` | `base_operations.gls.js`, `base_screen.gls.js`, `budget.gls.js`, `campaign_reports.gls.js`, `headquarters.gls.js`, `intelligence.gls.js`, `probe_operations.gls.js`, `unit_logistics.gls.js` |
| `GLSMAC_data/default/ui/parts/game/popup/base_screen/bottom_bar` | `queue.gls.js` |
| `GLSMAC_data/default/ui/parts/game/popup/base_screen` | `edit_base.gls.js`, `facility_actions.gls.js` |
| `GLSMAC_data/default/ui/parts/game/workshop` | `workshop.gls.js` |
| `GLSMAC_data/default/ui/parts/mainmenu/steps` | `customize_rules.gls.js`, `dogpile.gls.js`, `hotseat.gls.js`, `hotseat_load.gls.js`, `hotseat_roster.gls.js`, `multiplayer_type.gls.js`, `select_faction.gls.js`, `select_rules.gls.js` |
| `GLSMAC_data/tests` | `_base_operations_fixture.gls.js`, `_base_rename_inputs.gls.js`, `_natural_startup_mechanics.gls.js`, `_probe_field_fixture.gls.js`, `base_production_economy.gls.js`, `base_rename.gls.js`, `campaign_subactions.gls.js`, `classic_city_reports.gls.js`, `compact_rename_replay.gls.js`, `compact_report_replay.gls.js`, `compact_restart_replay.gls.js`, `dogpile_transfer.gls.js`, `editor_compact_replay.gls.js`, `multiplayer_trace.gls.js`, `wave5_probe.gls.js` |
| `scripts/game` | `espionage.ts` |
| `scripts/ui` | `orbital-survey.ts` |
| `src` | `GLSMAC.cpp` |
| `src/game/backend` | `Game.cpp`, `Game.h`, `GameOpening.cpp` |
| `src/game/backend/base` | `Base.cpp`, `Base.h`, `BaseProduction.cpp`, `Capture.cpp`, `Governor.cpp` |
| `src/game/backend/council` | `Bindings.cpp` |
| `src/game/backend/diplomacy` | `Bindings.cpp`, `Serialization.cpp`, `State.cpp`, `State.h`, `World.cpp`, `World.h` |
| `src/game/backend/editor` | `DogpileTerrain.h`, `ScenarioTerrain.h` |
| `src/game/backend/espionage` | `Sabotage.cpp`, `Subversion.cpp` |
| `src/game/backend/persistence` | `MapPreferences.h`, `SavedWorld.cpp` |
| `src/game/backend/rules` | `CustomRules.h`, `Rules.cpp`, `Rules.h` |
| `src/game/backend/turn` | `Dogpile.h`, `FactionRound.cpp`, `Hotseat.cpp` |
| `src/game/backend/unit` | `Unit.cpp`, `Unit.h` |
| `src/game/backend/victory` | `Bindings.cpp`, `Victory.cpp` |
| `src/gse/tests/mocks` | `ProductionFixture.cpp` |
| `tools/behavior-tests` | `catalog.json`, `lanes.json` |
| `tools/behavior-tests/ui` | `classic_city_reports_candidate.py`, `dogpile_transfer_candidate.py`, `editor_compact_candidate.py`, `map_preferences_profile.cpp`, `multiplayer_trace_candidate.py`, `wave-10-candidate.md` |
| `tools/scripts` | `combat-espionage.test.mjs` |
