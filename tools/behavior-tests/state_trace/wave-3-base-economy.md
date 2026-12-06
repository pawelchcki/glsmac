# Wave 3 base and economy candidate

The candidate extends the native base, player, unit, production and saved-state codecs on `feat/traced-w03-base-economy`. Its starting commit was `09f3a05addd4e057b6a0f3fdfd46eaaf8a193001`. The reference inputs were the clean contracts, cases and observations in this repository. All replay counts below refer to candidate runs. A passing checkpoint covers only the fields read at that checkpoint.

## Delivered behavior and comparison boundaries

| Area | Behavior exercised | Comparison boundary |
|---|---|---|
| City production | An active project plus eight waiting slots, insert, reorder, delete, template application, immediate updates, independent row and card focus, cancellation, promotion, rollover, unit and facility completion notices. A revoked prerequisite remains visible until promotion. Named templates belong to the faction. | Replays cover compact queue editing, queued Tanks, invalidation, default and named templates in two cities, and old and new save contents. Queue promotion validates prerequisite, ownership and installation state again. |
| Saves | Template names and recipes, city queues and Governor settings survive writing candidate save archives and restoring them into fresh native managers. | The archive test starts a new WASM process and checks the same three files. The production main-menu Load Game action still requires general playable-world loading. The Dogpile replay exercises corrected home relationships through the candidate roster and HUD. It does not import an original save file. |
| Hurry | Quote, refuse unaffordable full payment, accept full or partial payments, cap overpayment, truncate purchased minerals proportionally, handle empty stock and project premiums, fence stale or repeated payments and undo the payment and city stock together. | Observed Formers quote 32. Paying 10 leaves one credit and raises stock from 9 to 11. Voice costs 7,536 and the first Ascent quote is 51,168. Morgan and Sparta buy during opening upkeep before collection. Their bounded project-specific bid policy and reduced-bid scaling are application choices. Later AI bidding and general strategic intent are unverified. |
| Facilities and growth | Load buildable facilities from the installed declaration table, retain technology requirements, mineral rows, upkeep and faction grants. Implement Tanks and Dome base yields, Node labs, psych and commercial bonuses, forest yields, habitation limits, conventional perimeter defense and land-unit morale. Debit maintenance, exempt faction grants, and install or remove facilities in the offline editor. Scrap Tanks for 20 energy and reverse its yield effects. Enforce one sale per city per turn. Support local and faction-wide sales. Two consecutive Headquarters moves transfer the facility. | Original comparisons cover University selection, build and upkeep, city growth and new worked tile, both Headquarters relocations and the Tanks sale. Growth and selection fixtures supply declared terrain yields or technology eligibility. Bankruptcy, emergency scrapping and the effects of every catalog entry have not been established. |
| Secret projects and victory | Global uniqueness and redirection of competing queues, Hunter-Seeker probe denial, Human Genome talents, Command Nexus land-unit training, and Transit System founding population and psych. Voice of Planet unlocks Ascent. Ascent completes from ordinary production and opens the operational notice, project report, chronicle, memorial, credits and score path. | The two traced project prices, partial purchase and score of 1,536 are checked. The presentation uses candidate controls. Additional victory branches, individual effects of the entire project catalog, original movies and audio are outside the comparisons. |
| Support and crawlers | Home-base changes, per-turn mineral support, Social Engineering thresholds, Clean Reactor exemptions, ordinary and enhanced military police, scenario home assignment, Forces Supported and unit HUD labels. A crawler convoys nutrients, minerals or energy to its home, and moving or attacking cancels that order. Startup and research can unlock the stock crawler. | Replays check home transfer, Dogpile identities, scenario roster/selection, three Hive routes and resource postings. The AI replans between moves. The original intermediate command code 24 is not reproduced. |
| Governor and Base Operations | City objectives and enable/disable, multiple objectives, per-city and bulk Advanced Settings, preserved draft/cancel state, Colony Pod permission, worker ranking and post-completion decisions. Report tabs display projects, citizens and garrisons. The report can select one or all cities, rank eight Best Bases categories, highlight a city on the locator and open its native city window. | Classic and Crossfire differ on the Discover project. The explicit Classic Governor setup rule selects the Classic policy. Both Conquer branches are tested at 11 stored minerals. Enabling it promotes Colony Pod and disabling it repeats Scout Patrol. The settings dialog persists 19 options. Several advanced automation options have no independently traced downstream decision. Tile weighting and multi-city tie breaking are candidate policies. |
| Capture | An accepted human move into an undefended city transfers it after arrival. A rival can capture an adjacent undefended city during upkeep. Apply one population loss, clear stores and waiting orders, preserve the observed Network Node, remove or relocate Headquarters, update home relationships, grant the measured last-city spoils and start assimilation. Do or Die retires the defeated faction while preserving seven slots. Restart creates two Pods, one Former and one Scout. | Checked against Hive–University restart and elimination. The native fixture also checks arrival timing and Headquarters relocation to the surviving base. Restart tile selection uses a deterministic free-land search. Exact restart coordinates, later restart-dependent technology/diplomacy, size-one and defended capture, general facility survival probabilities, and the original blocking eradication presentation remain gaps. |
| Probe sabotage and recycling | The Headquarters warning, negative odds, targeted production, compromised report and acknowledgment-driven team loss preserve Hive production and mineral stock. The opening Scout regains selection. Existing city disband recycling remains available. | The targeted Headquarters denial is covered at ten checkpoints. Successful sabotage and widespread attacks remain untraced. Existing Scout/Former recycling scenarios independently compare field and city outcomes. |
| City UI, locator and HQ reports | Ctrl+B, size/name/distance sorting, Cancel, Zoom and OK. Ctrl+O retains the zoom preference on reopen; the observed Locator Zoom still opens and centers the city in either setting. The short city view keeps the three-resource strip and Support/Psych content. Compact Rename selects the old name and allows replacing it by typing. Reports show actual budgets, laboratory links, project construction, satellite prerequisites, military filters and orders. All seven footer buttons navigate between reports. | The two recorded viewport sizes provide 21 comparisons of report button bounds/selection. Laboratory dependency navigation and city controls have mounted tests. Report footer artwork uses text substitutes. The selection display, map layers, exact full widget tree, fonts, glyph pixels, gallery imagery, sounds, animations and timing do not have end-to-end equivalence evidence. |
| Planetary Council | Inherited Council policy covers eligibility, elections, cooldown, Charter vote/veto and the incoming Yang election. Wave 3 fills in welcome/interrupt notices, proposal effects, tallies, seat titles, separate ballot controls and the child candidate picker. | Five contracts comprise seven cases. UI and native projections cover 47 checkpoints. Cooldown advances the calendar and population through a fixture. The original veto against an otherwise passing tally, exact portrait/emblem graphics and complete calendar simulation remain unverified. |
| Initial production | Existing native first-city recipes, price, opening stock and allocation are exercised with stock and edited-source profiles. | The inherited control projection checks native fields. It omits the original sequence of Operations, allocation and Social panels. |

## Contract coverage index

Paths in the first column are relative to `tools/behavior-tests/`. Where a contract includes additional fields or visuals, the second column identifies the subset exercised in this wave.

| Clean contract names | Candidate evidence |
|---|---|
| `state_trace/ai-base-capture-contract`, `ai-base-capture-elimination-contract` | One native transfer-return projection per rule setting, plus synthetic accepted manual arrival and HQ relocation. Later years are outside those two comparisons. |
| `state_trace/ai-city-growth-contract`, `ai-facility-production-contract`, `ai-facility-completion-contract`, `ai-facility-maintenance-contract` | University growth and worked tiles, its Scout/Tanks/Formers decisions and completion, and separate rival paid/free upkeep. |
| `state_trace/ai-supply-crawler-contract`, `ai-crawler-minerals-contract`, `ai-hurry-energy-contract` | Relative movement and posting sequence, home-base intake deltas, and Morgan/Sparta production debits. |
| `state_trace/base-operations-contract`, `ui/classic-base-operations` | Mounted HQ route and roundtrip, owner isolation, Production/Citizens/Garrison, selection, Governor actions, Best Bases and map marker. Raw report paint and the city tutorial route have no full replay. |
| `state_trace/probe-sabotage`, `ui/unit-recycling-contract` | Frozen HQ denial and removal, plus four existing disband comparisons. |
| `ui/base-locator-locations`, `classic-base-locator-preference` | Sort, selection, Cancel, center, Zoom, and preference apply/reopen. Actual camera pitch, minimap clicks and absolute glyph regions were not measured in a candidate browser. |
| `ui/base-window-widget-tree`, `crossfire-city-viewport`, `crossfire-city-rename` | Short viewport panel visibility and resize, Support/Psych content, mounted editor cancellation/acceptance and replacement of a selected old name. No comparison of every registered native descendant or rendered glyph. |
| `ui/classic-advanced-governor`, `classic-city-governor`, `classic-governor-pod-eligibility` | Node policy against the Classic painted controls and project names, plus mounted Advanced Settings apply/cancel and stale-request rollback. |
| `ui/classic-city-governor-turn`, `classic-governor-base-scope`, `first-city-governor-modes` | Both post-completion project/cost readbacks, two-city selection and bulk/per-city settings, and ten Crossfire flag/project/stock/queue checkpoints. |
| `ui/classic-dogpile-home-slots`, `classic-scenario-edit-home`, `classic-home-transfer` | Corrected roster and HUD names, editor menu and support assignment, and actual two-city transfer. |
| `ui/classic-headquarters-relocation`, `classic-scenario-base-facilities`, `classic-sell-facility` | Two relocations, opening facility installation and restored yields, cancellation, refund and same-turn refusal. |
| `ui/classic-hq-reports`, `classic-military-nexus`, `classic-project-orbital-reports`, `classic-reports-viewport` | Budget and ledger, Laboratory tabs and technology links, project selection and description, satellite view switch, military filters and shared navigation. Closed-loop evidence for exact panes, original sprites, later satellites and lost-unit counts remains incomplete. |
| `ui/classic-report-icons`, `crossfire-report-icons` | Measured bounds and selection of the seven controls in the initial budget, plus HQ navigation checks. |
| `ui/classic-queue-template`, `classic-queue-persistence` | Shared per-faction template list, two city queues, archive bytes unchanged on load, older save readback and separate process reopen. |
| `ui/classic-queue-tech-invalidation`, `classic-queue-turn`, `classic-queued-facility` | Waiting preview, skipped revoked facility, Scout promotion, accepted Tanks completion and its city notice. |
| `ui/crossfire-city-queue`, `production-queue-locations` | Occupied waiting rows, first card/row focus, insertion, deletion and picker close. Direct observation comparator uses the compact route. |
| `ui/crossfire-city-hurry`, `first-city-hurry`, `first-city-hurry-full` | Mounted amount editor, canceled draft, full/partial paid treasury and minerals, sampled quote prices. |
| `ui/planetary-council-locations`, `planetary-governor-charter-choice`, `planetary-governor-cooldown`, `planetary-governor-vote`, `planetary-incoming-governor` | Seven native Council cases and their presenter models. |
| `ui/transcendence-partial-payment`, `transcendence-projects` | Voice quote, completion, Ascent eligibility and price, partial stock and treasury, final score. Full Datalinks/chronicle and credit-screen visual sequences are outside the numeric replay. |
| `ui/initial-production-controls-contract` | Eight opening control profiles, eleven startup/project fields each. |

## Build and verification commands

The build used Emscripten 4.0.22 (`0f3d2e62bccf8e14497ff19e05a1202c51eb0c65`), CMake 4.2.3, Node v24.10.0 and Python 3.14.3. Commands ran from the repository root.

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
node --test tools/scripts/base-management.test.mjs
node --check tools/behavior-tests/ui/queue_persistence_worker.cjs
git diff --check
```

All four npm commands passed. The full script test command passed 56 tests with zero failures or skips. Running the new Governor tests on their own passed 3/3.

```sh
rt=build/wasm/bin/GLSMAC.js
python3 tools/behavior-tests/fast.py --runtime "$rt" --suite base-management-reports --suite base-governor --suite base-facilities-conquest --suite base-probe-sabotage --suite base-production-economy --suite base-queue-persistence --suite base-unit-logistics --suite base-rename --suite base-operations --suite production-switch-native --jobs 2 --timeout 150 --report /tmp/w03-final-fast.json
export PYTHONPATH=tools/behavior-tests
python3 tools/behavior-tests/ui/base_reports_candidate.py --runtime "$rt"
python3 tools/behavior-tests/ui/base_governor_candidate.py --runtime "$rt"
python3 tools/behavior-tests/ui/base_production_candidate.py --runtime "$rt"
python3 tools/behavior-tests/state_trace/base_facility_candidate.py --runtime "$rt"
python3 tools/behavior-tests/state_trace/crawler_posting_candidate.py --runtime "$rt"
python3 tools/behavior-tests/ui/dogpile_home_candidate.py --runtime "$rt"
python3 tools/behavior-tests/state_trace/probe_sabotage_candidate.py --runtime "$rt"
python3 tools/behavior-tests/ui/queue_persistence_candidate.py --runtime "$rt"
python3 tools/behavior-tests/state_trace/probe_research_replay.py --runtime "$rt"
python3 tools/behavior-tests/ui/council_candidate.py --wasm "$rt" --suite council-locations --suite governor-vote --suite governor-cooldown --suite governor-charter-choice --suite incoming-governor
python3 tools/behavior-tests/ui/production_controls_native.py --runtime "$rt" --report /tmp/w03-opening.json --logs /tmp/w03-opening-logs
```

Additional focused runs used `fast.py --runtime "$rt" --suite <id> --jobs 2` with combinations of the suites below. Some independent runs used a private copy of that iteration's WASM to isolate them from linking. The 30-second fallback was replaced with 90, 120 or 150 seconds on workers that required longer. No full hot lane was run.

| Additional existing suite | Passed scenarios | Passed assertions |
|---|---:|---:|
| base-growth-worker-links | 12 | 93 |
| energy-receipt-lifecycle | 10 | 235 |
| queued-base-turn-native | 2 | 312 |
| design-workshop-ui | 13 | 53 |
| land-unit-production | 13 | 40 |
| unit-recycling-controls | 6 | 25 |
| workshop-research-native | 2 | 21 |
| council-policy | 5 | 41 |
| commlink-controls | 3 | 28 |
| commlink-runtime-controls | 2 | 14 |
| research-controls | 15 | 97 |

The existing recycling comparisons passed all four cases across three frozen suites.

```sh
for name in unit-recycling unit-recycling-former-city unit-recycling-scout-free; do
  python3 tools/behavior-tests/compare.py compare \
    --cases "tools/behavior-tests/ui/cases/$name.json" \
    --reference "tools/behavior-tests/ui/observations/smacx-gog-2.0-$name.json" \
    --command "python3 tools/behavior-tests/ui/unit_recycling_headless.py --runtime $rt --log /tmp/glsmac-unit-probe/$name.log" --timeout 180
done
```

## Final focused run

All ten suites passed, totaling 85 scenarios and 652 assertions. The run used two workers.

| Suite | Scenarios | Assertions |
|---|---:|---:|
| base-facilities-conquest | 12 | 44 |
| base-governor | 5 | 48 |
| base-management-reports | 5 | 71 |
| base-operations | 3 | 40 |
| base-probe-sabotage | 1 | 31 |
| base-production-economy | 9 | 107 |
| base-queue-persistence | 1 | 36 |
| base-rename | 14 | 69 |
| base-unit-logistics | 7 | 102 |
| production-switch-native | 28 | 104 |

| Execution input | SHA-256 |
|---|---|
| GLSMAC.js | `0a7efba1618ce843c2abdf709c5a3b28650d429f56e303120ff640c158a8de96` |
| GLSMAC.wasm | `274fdf1af9c1c7365c9f5de1cde801c92d8bdd4afcf5788aaf2b5b5fc7771cb9` |
| GSE/TypeScript snapshot | `1cb1a916d9d28b590a98b833f8743ce01ebf22ef185511589163f57d5caf3610` |

## Final candidate replays

| Replay | Passing projection |
|---|---|
| base_reports_candidate | 21/21 footer rectangles with selection, 3/3 facility treasury readbacks |
| base_governor_candidate | 10/10 Crossfire city checkpoints and 2/2 Classic turn outcomes |
| base_production_candidate | 26/26 economy or queue/picker checkpoints |
| base_facility_candidate | 30/30 projected checkpoints over eight cases |
| crawler_posting_candidate | 7/7 editor selections, 4/4 home transfers, 9/9 Hive route/activation checkpoints, 3/3 yield deltas |
| dogpile_home_candidate | 321 home relationships, four displayed names over five checkpoints |
| probe_sabotage_candidate | 10/10 choice, odds, actor and target-production checkpoints |
| queue_persistence_candidate | 15/15 writer and 6/6 fresh-reader city/template projections, 56 assertions, three unchanged archive hashes |
| probe_research_replay | Two cases, ten checkpoints, 70 assertions |
| council_candidate | Seven cases, 47 checkpoints, 414 comparisons |
| production_controls_native | Eight matched, zero mismatches, zero errors |

These totals overlap. For example, the production replay reads observations emitted by the focused production suite. They should not be added together as a game-wide parity percentage.

## Iteration results

The first parallel native build saw an incomplete source list during implementation. Reconfiguration and relinking fixed the missing symbols. One later compile found a missing native Undefined header. Both were corrected before the final build. Emscripten emitted ordinary compiler warnings and its pthreads/memory-growth linker warning.

Focused runs exposed a missing suite registration, an initializer lost during parallel edits, reduced-layout fixture assumptions, an absent movement fixture, a duplicate summary, an invalid GSE string length call, repeated local variable names, property compound assignments and unsupported inline indexing. Changes to live dialogs exposed stale selection and compact-layout issues. The previous-turn Scout test reproduced an empty next project with Conquer off. The compatibility suite caught extra facility metadata in the legacy zero-argument query. These failures have corresponding fixes in the delivered code. The detailed facility fields now require an explicit argument.

The early Governor/Base Operations run passed 1/2 because the second worker exceeded the 30-second fallback during teardown. Another interim run passed 0/2 when production and crawler fixtures failed. Subsequent integrated snapshots passed 7/8, 1/3, 8/9 and 6/9 while new contracts and compatibility fixes were being added. Report-specific retries passed 0/1 while sale handling was under repair and 1/2 while the Conquer completion fixture was under repair. One worker invocation rejected a changed runtime hash during a concurrent relink. These attempts are excluded from the final passing totals. The coordinator retains responsibility for the full merged hot lane.

## Changed files

164 files (65 added and 99 modified). Paths are relative to the repository root.

```text
M GLSMAC_data/default/factions.gls.js
M GLSMAC_data/default/game/base_energy_allocation.gls.js
A GLSMAC_data/default/game/base_governor.gls.js
A GLSMAC_data/default/game/base_psych.gls.js
M GLSMAC_data/default/game/bases.gls.js
A GLSMAC_data/default/game/computer_crawler.gls.js
A GLSMAC_data/default/game/computer_hurry.gls.js
M GLSMAC_data/default/game/computer_production.gls.js
A GLSMAC_data/default/game/crawler.gls.js
M GLSMAC_data/default/game/energy_income.gls.js
M GLSMAC_data/default/game/event/add_base_pop.gls.js
M GLSMAC_data/default/game/event/advance_turn.gls.js
M GLSMAC_data/default/game/event/attack_unit.gls.js
M GLSMAC_data/default/game/event/complete_turn.gls.js
M GLSMAC_data/default/game/event/computer_base_production.gls.js
A GLSMAC_data/default/game/event/computer_crawler_action.gls.js
M GLSMAC_data/default/game/event/computer_social_policy.gls.js
M GLSMAC_data/default/game/event/credit_energy_income.gls.js
A GLSMAC_data/default/game/event/edit_unit_home.gls.js
A GLSMAC_data/default/game/event/manage_facility.gls.js
M GLSMAC_data/default/game/event/process_base_production.gls.js
A GLSMAC_data/default/game/event/save_queue_template.gls.js
A GLSMAC_data/default/game/event/sell_facilities.gls.js
A GLSMAC_data/default/game/event/set_base_governor.gls.js
M GLSMAC_data/default/game/event/set_base_production_queue.gls.js
A GLSMAC_data/default/game/event/set_unit_home.gls.js
M GLSMAC_data/default/game/event/spawn_base.gls.js
M GLSMAC_data/default/game/event/spawn_unit.gls.js
A GLSMAC_data/default/game/event/unit_convoy.gls.js
M GLSMAC_data/default/game/event/workshop_hurry.gls.js
M GLSMAC_data/default/game/events.gls.js
M GLSMAC_data/default/game/facilities.gls.js
M GLSMAC_data/default/game/game.gls.js
A GLSMAC_data/default/game/headquarters_reports.gls.js
A GLSMAC_data/default/game/opening_garrison.gls.js
M GLSMAC_data/default/game/probe_operations.gls.js
M GLSMAC_data/default/game/research.gls.js
M GLSMAC_data/default/game/research_dialog.gls.js
A GLSMAC_data/default/game/transcendence.gls.js
A GLSMAC_data/default/game/unit_home.gls.js
M GLSMAC_data/default/game/unit_rules.gls.js
M GLSMAC_data/default/game/workshop.gls.js
M GLSMAC_data/default/game/world/default.gls.js
M GLSMAC_data/default/resources.gls.js
A GLSMAC_data/default/ui/parts/game/base_locator.gls.js
M GLSMAC_data/default/ui/parts/game/base_operations.gls.js
M GLSMAC_data/default/ui/parts/game/bottom_bar/object_preview.gls.js
A GLSMAC_data/default/ui/parts/game/city_production_report.gls.js
M GLSMAC_data/default/ui/parts/game/commlink.gls.js
M GLSMAC_data/default/ui/parts/game/council_dialog.gls.js
M GLSMAC_data/default/ui/parts/game/game.gls.js
A GLSMAC_data/default/ui/parts/game/headquarters.gls.js
M GLSMAC_data/default/ui/parts/game/map_shortcuts.gls.js
M GLSMAC_data/default/ui/parts/game/menu/base_operations.gls.js
M GLSMAC_data/default/ui/parts/game/menu/menu.gls.js
M GLSMAC_data/default/ui/parts/game/menu/planet_editor.gls.js
M GLSMAC_data/default/ui/parts/game/menu/presentation.gls.js
A GLSMAC_data/default/ui/parts/game/menu/unit_logistics.gls.js
A GLSMAC_data/default/ui/parts/game/popup/advanced_preferences.gls.js
A GLSMAC_data/default/ui/parts/game/popup/base_locator.gls.js
M GLSMAC_data/default/ui/parts/game/popup/base_operations.gls.js
M GLSMAC_data/default/ui/parts/game/popup/base_screen.gls.js
M GLSMAC_data/default/ui/parts/game/popup/base_screen/bottom_bar.gls.js
M GLSMAC_data/default/ui/parts/game/popup/base_screen/bottom_bar/queue.gls.js
M GLSMAC_data/default/ui/parts/game/popup/base_screen/bottom_bar/support.gls.js
M GLSMAC_data/default/ui/parts/game/popup/base_screen/facilities.gls.js
A GLSMAC_data/default/ui/parts/game/popup/base_screen/facility_actions.gls.js
A GLSMAC_data/default/ui/parts/game/popup/base_screen/hurry.gls.js
M GLSMAC_data/default/ui/parts/game/popup/base_screen/middle_area.gls.js
M GLSMAC_data/default/ui/parts/game/popup/base_screen/middle_area/psych.gls.js
M GLSMAC_data/default/ui/parts/game/popup/base_screen/middle_area/support.gls.js
M GLSMAC_data/default/ui/parts/game/popup/base_screen/queue.gls.js
A GLSMAC_data/default/ui/parts/game/popup/base_screen/queue_templates.gls.js
M GLSMAC_data/default/ui/parts/game/popup/base_screen/rename.gls.js
M GLSMAC_data/default/ui/parts/game/popup/base_screen/top_buttons.gls.js
A GLSMAC_data/default/ui/parts/game/popup/base_screen/viewport.gls.js
M GLSMAC_data/default/ui/parts/game/popup/commlink.gls.js
A GLSMAC_data/default/ui/parts/game/popup/governor_settings.gls.js
A GLSMAC_data/default/ui/parts/game/popup/headquarters.gls.js
M GLSMAC_data/default/ui/parts/game/popup/laboratories.gls.js
M GLSMAC_data/default/ui/parts/game/popup/planet_notice.gls.js
M GLSMAC_data/default/ui/parts/game/popup/popup.gls.js
M GLSMAC_data/default/ui/parts/game/popup/probe_operations.gls.js
A GLSMAC_data/default/ui/parts/game/popup/unit_logistics.gls.js
A GLSMAC_data/default/ui/parts/game/report_location.gls.js
M GLSMAC_data/default/ui/parts/game/research.gls.js
M GLSMAC_data/default/ui/parts/mainmenu/steps/customize_rules.gls.js
M GLSMAC_data/default/ui/parts/mainmenu/steps/select_faction.gls.js
M GLSMAC_data/default/ui/parts/mainmenu/steps/select_rules.gls.js
M GLSMAC_data/default/units/defs.gls.js
A GLSMAC_data/tests/_base_facility_replay.gls.js
M GLSMAC_data/tests/_base_operations_fixture.gls.js
M GLSMAC_data/tests/_council_fixture.gls.js
M GLSMAC_data/tests/_natural_startup_mechanics.gls.js
A GLSMAC_data/tests/_probe_operations_fixture.gls.js
M GLSMAC_data/tests/_ui_mocks.gls.js
A GLSMAC_data/tests/base_facilities_conquest.gls.js
A GLSMAC_data/tests/base_governor.gls.js
A GLSMAC_data/tests/base_management_reports.gls.js
A GLSMAC_data/tests/base_probe_sabotage.gls.js
A GLSMAC_data/tests/base_production_economy.gls.js
A GLSMAC_data/tests/base_queue_persistence.gls.js
M GLSMAC_data/tests/base_rename.gls.js
A GLSMAC_data/tests/base_unit_logistics.gls.js
M GLSMAC_data/tests/commlink_controls.gls.js
A scripts/contracts/base-management.schema.json
A scripts/game/base-management.ts
M src/game/FrontendRequest.h
M src/game/backend/Game.cpp
M src/game/backend/GameColony.cpp
M src/game/backend/Player.cpp
M src/game/backend/Player.h
M src/game/backend/base/Base.cpp
M src/game/backend/base/Base.h
M src/game/backend/base/BaseManager.cpp
M src/game/backend/base/BaseProduction.cpp
M src/game/backend/base/CMakeLists.txt
A src/game/backend/base/Capture.cpp
A src/game/backend/base/Facilities.cpp
M src/game/backend/base/FacilityDef.cpp
M src/game/backend/base/FacilityDef.h
A src/game/backend/base/FacilityManagement.cpp
A src/game/backend/base/Governor.cpp
A src/game/backend/base/Governor.h
A src/game/backend/base/Hurry.h
M src/game/backend/base/ProductionState.h
A src/game/backend/base/Queue.cpp
A src/game/backend/base/Queue.h
A src/game/backend/base/SecretProjects.cpp
A src/game/backend/base/SecretProjects.h
A src/game/backend/base/UnitSupport.cpp
A src/game/backend/base/UnitSupport.h
M src/game/backend/council/Bindings.cpp
M src/game/backend/diplomacy/World.cpp
M src/game/backend/rules/Rules.cpp
M src/game/backend/rules/Rules.h
M src/game/backend/slot/Types.h
M src/game/backend/unit/Types.h
M src/game/backend/unit/Unit.cpp
M src/game/backend/unit/Unit.h
M src/game/backend/unit/UnitManager.cpp
M src/game/backend/unit/UnitManager.h
M src/game/backend/workshop/Operation.cpp
M src/game/frontend/Game.cpp
M src/gse/tests/mocks/InputFixture.cpp
M src/ui/dom/Input.cpp
M src/ui/dom/Input.h
M src/ui/dom/InputState.cpp
M src/ui/dom/InputState.h
M tools/behavior-tests/catalog.json
M tools/behavior-tests/lanes.json
M tools/behavior-tests/state_trace/_probe_research_replay.gls.js
A tools/behavior-tests/state_trace/base_facility_candidate.py
A tools/behavior-tests/state_trace/crawler_posting_candidate.py
A tools/behavior-tests/state_trace/probe_sabotage_candidate.py
A tools/behavior-tests/state_trace/wave-3-base-economy.md
A tools/behavior-tests/ui/base_governor_candidate.py
A tools/behavior-tests/ui/base_production_candidate.py
A tools/behavior-tests/ui/base_reports_candidate.py
M tools/behavior-tests/ui/council_candidate.py
A tools/behavior-tests/ui/dogpile_home_candidate.py
A tools/behavior-tests/ui/queue_persistence_candidate.py
A tools/behavior-tests/ui/queue_persistence_worker.cjs
A tools/scripts/base-management.test.mjs
```
