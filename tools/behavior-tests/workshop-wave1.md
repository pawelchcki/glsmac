# Design Workshop Wave 1 verification

The candidate uses recorded Classic and Alien Crossfire Workshop cases, their JSON observations, and GLSMAC source. The TypeScript tests read 46 of the 48 requested recordings. The geometry replay also reads the main geometry and native widget-tree recordings. Coverage refers to selected, executable projections from each recording. Many checkpoints include additional original state outside those comparisons. The original cases and observations are unchanged.

## Implementation and evidence

| Area | Candidate behavior | Verification |
| --- | --- | --- |
| Equipment | Reads installed chassis, weapons, armor, reactors and ability prerequisites. Filters equipment by technology, chassis, role and occupied ability slot. Calculates a movement, hit-point and mineral preview. Applying a design canonicalizes ability order. | Policy tests exercise installed tables with alternate component ordinals and costs. Native tests produce signed psi equipment and distinguish attacking weapon from defending armor. Identical damage rolls require twice as many conventional hits to destroy a Fusion defender as a Fission defender. |
| Authoring | Open a cityless or city Workshop, select a stock or faction design, use it as a draft, edit it and Apply or Done to commit. Cancel discards the draft. Handles intrinsic duplicates, custom names, edits to a built design, free-slot allocation and retired design recreation. | TypeScript design-state comparisons and WASM editor event tests. Production, living units and receiving-player serialization reflect an accepted rename. |
| Prototypes | Tracks previously produced components per faction. First production charges a 50% premium on normal difficulty, grants a morale bonus and unlocks normal pricing in all cities. Citizen and a local Skunkworks waive the mineral premium. High Morale and a land Command Center affect starting morale. | Native production, independent-city price quotes, facility prerequisites, completion, home assignment, map selection, notices and production rollback. The Citizen laser examples have normal prices of 16 or 20 minerals depending on the rules profile. |
| Research | Ordinary income can grant an eligible technology, produce automatic designs and publish an Operations Director proposal. Supports review or dismissal, Auto Design Off and Auto-prune Off. | Directed Gaian research with a declared +12 faction bonus reaches Applied Physics, Mobility and Flexibility in MY2105, MY2106 and MY2108. Checks native ownership, science, proposal and eligible designs. |
| Obsolescence | Obsolete designs disappear from new city orders. A city can retain its current project. A built and obsolete design with a live unit still assigned to city production returns to service on Workshop reopen. | Native catalog and city checks, UI actions and Classic and Crossfire design projections. |
| Upgrades | An individual upgrade requires a ready unit at a friendly base and consumes its moves. Bulk upgrades preserve unit identities, owners, coordinates, home base and movement and replace source references in friendly current and waiting orders. Rejects shortfalls and stale quotes before charging. | Traced conventional pairs cost 30 and 40 credits per built unit. Two units cost 60 and 80. The operation tests inspect the treasury, current and waiting projects, other factions and rollback. |
| Retirement | Removes faction designs and live units, sends affected current projects to Stockpile Energy, and removes matching waiting orders while preserving unrelated orders, minerals and opponents. Supports recreation and first production of a reused slot. | Two-city native operation, all-player restoration test and recorded roster projections. |
| Production | Production picker and queue bind to the authoritative inventory. Authored units use their design definition, home city and reactor. Funded unit Hurry credits the city and creates a unit on normal turn processing. | Native tests check funding a 15-mineral shortfall for 82 credits, rollback, production progression, repeat project and the map HUD's Fusion stats and home name. |
| Save and restore | Save Game and Ctrl+S write versioned offline-world files. Save validates the filename, asks before overwriting, and acknowledges the published file. The file reader can inspect a saved game independently of the current game. | GSE Save controls, real archive writes and invalid-name/overwrite checks. The native receiving-world test restores all seven factions, their completed-turn flags, the held Scout’s previous order, city production and the design preview. |
| Presentation | Main Workshop, component panels, roster, presets, action controls, tooltips, proposal and milestone dialogs, and map/city entry points. | Headless tests operate the GSE controls, including keyboard, mouse, dialog cancellation and the Fusion map HUD. The case-bound replay compares 192 rectangles in seven recordings at two viewport sizes and 118 labels at 17 checkpoints in seven recordings. |

## Boundaries

- The evidence for retrofit prices covers Scout Patrol to Laser Squad and Laser Infantry to shielded Laser Squad. Selection among multiple retrofit targets, cross-reactor retrofits, and prices for unrelated combat pairs lack reference verification.
- Automatic design templates cover the traced discoveries and initial technology combinations. The research-cost helper covers a bounded range of human difficulty, turn and map inputs with neutral ranking and social modifiers. Other technologies, AI research, and arbitrary modded ability interactions need further evidence.
- The seven layout comparisons exercise the actual GSE editor in a headless UI. At 800×600 the Classic Done face starts five pixels farther inward and Cancel ends one pixel earlier than the candidate. The runtime exposes the installation distribution but has no Classic/Crossfire edition switch. The native widget-tree check covers the seven visible button faces at the open checkpoint. The editor test also checks the nine registered children, their order and the two hidden entries while open. Pixel ink, animated art, videos, sounds, music transitions, native caret selection, the full guided tour and closed original widget registration are outside the passing totals.
- The command-center and Skunkworks facility definitions use the installed facility table. Stockpile reassignment and mineral preservation are implemented. Ongoing Stockpile mineral-to-energy conversion and partial Hurry purchases remain outside the verified Workshop implementation.
- A seven-faction persistence test restores an independently decoded game with its Workshop, Scout order, project, participant turn state and research. The graphical Load Game controller for replacing the active world remains open. Browser persistence across a process restart was not verified. The browser rendering test requires installed original assets, which were excluded by the clean-room instructions.

## Reproduce

Run from the worktree root.

```sh
source /home/pawel/reimplementation/smac-wasm/.emsdk/emsdk_env.sh
emcmake cmake -S . -B build/wasm -DCMAKE_BUILD_TYPE=FastDebug
node tools/scripts/contracts.mjs --cpp build/wasm/generated/script-contracts.h
cmake --build build/wasm --target GLSMAC -j6
node tools/scripts/build.mjs
node tools/scripts/build.mjs --runtime-js build/wasm/bin/GLSMAC.js --stage build/wasm/bin/scripts
npm run scripts:types
npm run scripts:lint
npm run scripts:format
npm run scripts:test
node --test tools/scripts/workshop.test.mjs
python3 tools/behavior-tests/fast.py --runtime build/wasm/bin/GLSMAC.js --suite workshop-catalog-native --suite workshop-operations-native --suite workshop-research-native --suite design-workshop-ui --suite unit-combat-model --suite base-production-native --suite base-production --suite base-production-ui --suite base-work-snapshot-native --jobs 2 --default-timeout 180 --report /tmp/work-w01-delivery-focused.json
python3 tools/behavior-tests/workshop_geometry_candidate.py --runtime build/wasm/bin/GLSMAC.js
python3 tools/behavior-tests/lanes.py --lane hot --kind regression --jobs 2 --runtime build/wasm/bin/GLSMAC.js --report /tmp/work-w01-delivery.json
python3 tools/behavior-tests/fast.py --runtime build/wasm/bin/GLSMAC.js --suite technology-startup --jobs 1 --default-timeout 240 --report /tmp/work-w01-startup-fix.json
python3 tools/behavior-tests/fast.py --runtime build/wasm/bin/GLSMAC.js --suite game-modal-input --suite design-workshop-ui --suite world-size-consumer --suite mineral-rule-consumer --suite nutrient-rule-consumer --jobs 2 --default-timeout 240 --report /tmp/work-w01-input-fix.json
python3 tools/behavior-tests/fast.py --runtime build/wasm/bin/GLSMAC.js --suite nutrient-rule-consumer --jobs 1 --default-timeout 240 --report /tmp/work-w01-nutrient-fix.json
python3 tools/behavior-tests/fast.py --runtime build/wasm/bin/GLSMAC.js --suite normal-worker-routes --suite terraform-automation --jobs 1 --default-timeout 300 --report /tmp/work-w01-delivery-retry.json
python3 tools/behavior-tests/fast.py --runtime build/wasm/bin/GLSMAC.js --lane hot --jobs 2 --default-timeout 300 --report /tmp/work-w01-green-hot.json
python3 tools/behavior-tests/fast.py --runtime build/wasm/bin/GLSMAC.js --suite workshop-catalog-native --suite workshop-operations-native --suite workshop-research-native --suite design-workshop-ui --suite unit-combat-model --suite base-production-native --suite base-production --suite base-production-ui --suite base-work-snapshot-native --suite mineral-rule-consumer --suite world-size-consumer --suite nutrient-rule-consumer --jobs 2 --default-timeout 180 --report /tmp/work-w01-green-focused.json
python3 tools/behavior-tests/workshop_geometry_candidate.py --runtime build/wasm/bin/GLSMAC.js
git diff --check
git diff --cached --check
```

Source base `d8adb040e7223de994f5c2168752e831fc7363ee` on `feat/traced-w01-workshop`. Emscripten 4.0.22, Emscripten revision `0f3d2e62bccf8e14497ff19e05a1202c51eb0c65`, CMake 4.2.3, Node 24.10.0, TypeScript 6.0.3 and Python 3.14.3.

## Iteration evidence

The first C++ compile exposed an incorrect GSE object construction macro. An early WASM check reached four catalog scenarios before encountering an older runtime without the Hurry binding. A later two-suite run passed the assertions but failed the harness's changed-runtime check. Three preliminary hot runs were stopped when the candidate changed, after 6, 17 and 12 passing suites respectively. None counts as a completed regression. The final regression uses a frozen runtime and GSE source snapshot.

Other intermediate failures exposed a GSE array-reference issue, indexing a function result directly in the new facility test, a stale generated script package, and the original resource receiver trying to define an already marked no-resource entry. The format and lint checks also caught unfinished edits. The candidate fixes the underlying code or fixture and reruns the affected checks. Known rectangle discrepancies retain their original expected values. Intermediate successful focused runs recorded 25 scenarios / 148 assertions across four suites and 50 / 227 across five suites. The initial city regression passed three of four suites with 57 / 330 in the passing suites. Each of the two failed single-suite catalog attempts contributed zero to the passing totals. After repair its 11 scenarios and 58 assertions passed.

An existing base-production UI test caught hidden Hurry and Queue buttons registered for a base that did not support them. The controls now follow the selected base’s actual capabilities. All four related suites passed the rerun with 73 scenarios and 402 assertions. A new Save UI test initially used invalid GSE indexing syntax. The corrected editor suite passed 13 scenarios with 53 assertions.

The first complete hot pass also exposed an unconditional call to the optional rules section enumeration API at startup. The candidate now supports the established rows-only provider. Its existing 11-scenario startup suite passed 74 assertions on the corrected scripts.

The modal-input regression detected an extra global key listener. Map shortcuts now dispatch through a single handler shared with quit and terraforming. Both game-modal-input (11 scenarios, 40 assertions) and the Workshop editor (13 / 53) passed. Among three additional consumers of the startup module, world size (7 / 72) and minerals (7 / 58) passed. The nutrient consumer exposed missing default editor state when rendering a city section independently. Initializing the editor references on the screen object restored all 8 scenarios and 64 assertions.

## Final candidate checks

Configuration, contract generation, the GLSMAC target and runtime staging completed. Type checking, ESLint and Prettier each passed. The full Node command passed 53 of 53 tests, including the 43 tests in the separately rerun Workshop file. The final two-worker hot regression run passed all 84 suites, 830 scenarios and 6,738 assertions. The 12 focused and supplemental suites passed 147 scenarios and 841 assertions. These runs overlap.

The first complete hot run passed 80 of 84 suites, with 794 scenarios and 6,334 assertions in the passing suites. Two startup and UI regressions were repaired. Two worker automation suites exceeded their 120-second default deadlines. Both later passed in isolation and again in the complete run. The final run allowed up to 300 seconds for suites without a declared deadline. No suite expectation or repository deadline was changed.

<details>
<summary>All 84 hot regression suites</summary>

| Suite | Scenarios | Assertions |
| --- | ---: | ---: |
| aquifer-capacity | 1 | 5 |
| aquifer-plan-reuse | 3 | 19 |
| aquifer-routing | 2 | 15 |
| automatic-end-turn | 6 | 36 |
| base-growth-regression | 5 | 18 |
| base-growth-worker-links | 12 | 93 |
| base-operations | 3 | 40 |
| base-operations-lifecycle | 3 | 53 |
| base-operations-selection | 2 | 11 |
| computer-production | 16 | 95 |
| design-workshop-ui | 13 | 53 |
| duplicate-faction-identity | 9 | 206 |
| energy-receipt-lifecycle | 10 | 235 |
| former-level | 7 | 21 |
| former-work | 30 | 60 |
| game-modal-input | 11 | 40 |
| ingame-menu | 10 | 65 |
| interface-tour-controls | 5 | 75 |
| land-resource-sources | 17 | 48 |
| land-unit-production | 13 | 40 |
| mag-tube-movement | 4 | 39 |
| native-input-state | 9 | 64 |
| natural-first-city-lifecycle | 7 | 51 |
| normal-worker-routes | 1 | 129 |
| normal-worker-tubes | 1 | 50 |
| opening-dialog | 4 | 14 |
| opening-native | 7 | 37 |
| pod-landing-controls | 6 | 34 |
| research-controls | 13 | 83 |
| research-cost-native | 4 | 68 |
| research-native | 11 | 95 |
| research-science | 15 | 96 |
| research-setup | 8 | 22 |
| script-stages | 3 | 23 |
| sea-worker-home-port | 2 | 136 |
| startup-production | 3 | 16 |
| startup-production-epoch | 2 | 25 |
| startup-production-profiles | 4 | 56 |
| startup-production-source-profiles | 4 | 56 |
| startup-production-zero-credit | 2 | 18 |
| startup-rule-sources | 25 | 75 |
| state-trace-snapshot | 1 | 12 |
| technology-sources | 16 | 55 |
| technology-startup | 11 | 74 |
| terraform-automation | 13 | 161 |
| terraform-automation-lifecycle | 7 | 46 |
| terraforming-controls-all | 22 | 154 |
| terraforming-cooperation | 35 | 248 |
| terraforming-cooperation-capacity | 1 | 11 |
| terraforming-cooperation-observation | 1 | 532 |
| terraforming-cooperation-owners | 1 | 151 |
| terraforming-cooperation-preview | 1 | 62 |
| terraforming-height | 21 | 75 |
| terraforming-native | 46 | 215 |
| terraforming-primitives | 32 | 224 |
| terraforming-rules | 11 | 48 |
| terraforming-support | 4 | 10 |
| terrain-geometry | 2 | 282 |
| terrain-journal-lifecycle | 10 | 84 |
| texture-filter | 5 | 42 |
| trace-float-transport | 3 | 31 |
| typescript-boundary | 9 | 41 |
| ui-interactions | 64 | 423 |
| unit-automation-state | 30 | 75 |
| unit-disband-authority | 6 | 39 |
| unit-disband-controls | 7 | 47 |
| unit-disband-native | 8 | 60 |
| unit-disband-shortcut-controls | 6 | 23 |
| unit-menu-context-orders | 1 | 11 |
| unit-menu-order-lifecycle | 8 | 17 |
| unit-menu-orders | 7 | 74 |
| unit-menu-rows | 4 | 352 |
| unit-recycling-controls | 6 | 25 |
| unit-recycling-native | 17 | 83 |
| unit-stack-health | 2 | 31 |
| unit-work-state | 21 | 33 |
| unit-workshop | 12 | 42 |
| worker-order-cancellation | 23 | 73 |
| worker-routes | 4 | 14 |
| workshop-catalog-native | 11 | 58 |
| workshop-observation-native | 4 | 23 |
| workshop-operations-native | 8 | 78 |
| workshop-research-native | 1 | 16 |
| world-single-player-setup | 15 | 168 |

</details>

### Focused and supplemental suites

| Suite | Scenarios | Assertions |
| --- | ---: | ---: |
| base-production | 12 | 115 |
| base-production-native | 27 | 103 |
| base-production-ui | 16 | 72 |
| base-work-snapshot-native | 18 | 112 |
| design-workshop-ui | 13 | 53 |
| mineral-rule-consumer | 7 | 58 |
| nutrient-rule-consumer | 8 | 64 |
| unit-combat-model | 19 | 40 |
| workshop-catalog-native | 11 | 58 |
| workshop-operations-native | 8 | 78 |
| workshop-research-native | 1 | 16 |
| world-size-consumer | 7 | 72 |

The compiled JavaScript SHA-256 is `5e06f9380b4d8f4e876992580cbdb1f5f114ea5e0f7cc3cf7f5780348937dc46`. The WASM SHA-256 is `778e2922c6e35c6762e9afa891273aa6b9953445817e2c8c9847a2d12774e07c`. The GSE and standard-JS input snapshot SHA-256 is `6127d858b37df4e882c673017216407a557f3e0d2f8467d6893d6d3dc2bf24c8`.

Wave 1 recorded the following geometry and text comparisons. Wave 12 corrected the Classic Done and Cancel edges and reran this replay. The current result is 192/192 rectangles. [Wave 12 verification](wave12-verification.md)

```text
classic-workshop-locations: 37/37 matching rectangles
GAP classic-workshop-viewport/done: original [136, 347, 236, 367], candidate [131, 347, 236, 367]
GAP classic-workshop-viewport/cancel: original [563, 347, 667, 367], candidate [563, 347, 668, 367]
classic-workshop-viewport: 35/37 matching rectangles
crossfire-workshop-viewport: 37/37 matching rectangles
crossfire-workshop-roster: 37/37 matching rectangles
design-workshop-geometry: 13/13 matching rectangles
design-workshop-nested-locations: 24/24 matching rectangles
design-workshop-widget-tree: 7/7 matching rectangles
190/192 matched, 2 known differences, 0 unexpected differences
design-workshop: 12/12 matching labels
design-workshop-creation: 6/6 matching labels
design-workshop-persistence: 5/5 matching labels
design-workshop-fusion-reactor: 21/21 matching labels
design-workshop-second-ability-eligibility: 18/18 matching labels
classic-workshop-laser: 15/15 matching labels
classic-workshop-stock-apply: 41/41 matching labels
118/118 labels matched across 17 checkpoints
```

<details>
<summary>All 53 Node test names</summary>

- staging selects verified packages, retains concurrent-reader generations and rejects changed compiler workers
- changed modules reuse unchanged transforms, preserve deterministic output and update only JS assets
- a failed transform invalidates both native selection and the browser package instead of using old output
- path, configuration and emitted-byte changes cannot reuse stale output
- oxc retains original TS exception locations and rejects malformed TS
- swc retains original TS exception locations and rejects malformed TS
- swc-wasm retains original TS exception locations and rejects malformed TS
- every domain schema participates in native package identity and removed schemas retire their generated modules
- contract generation rejects ambiguous types and entrypoints across domains
- optimized browser packages retain a replaceable data boundary and exact Unicode
- compact and wide Workshop controls and roster alignment
- Workshop policy handles component costs, clones, ownership, naming, technology and prototype lifecycle
- recorded stock-to-draft path resolves the intrinsic design on Apply
- recorded Laser creation and first production change the same faction design row
- recorded Fusion reactor selection, cancel and production retain the Power 2 recipe
- recorded ability slot order persists until Apply canonicalizes the recipe
- recorded research roster and obsolete state with research-auto-design
- recorded research roster and obsolete state with research-auto-design-off
- recorded research roster and obsolete state with research-auto-prune-off
- recorded retired Laser Infantry can be recreated alongside the shielded Laser Squad
- painted names and stats projected from the policy for classic-workshop-viewport
- painted names and stats projected from the policy for classic-workshop-locations
- painted names and stats projected from the policy for classic-workshop-stock-apply
- painted names and stats projected from the policy for classic-workshop-laser
- painted names and stats projected from the policy for classic-workshop-laser-production
- painted names and stats projected from the policy for classic-workshop-laser-retire
- painted names and stats projected from the policy for classic-workshop-bulk-upgrade
- painted names and stats projected from the policy for classic-workshop-individual-upgrade
- painted names and stats projected from the policy for classic-workshop-laser-obsolete
- native draft recipe projected through crossfire-workshop-rename
- native draft recipe projected through crossfire-workshop-duplicate-apply
- native draft recipe projected through crossfire-workshop-roster
- native draft recipe projected through crossfire-workshop-viewport
- native draft recipe projected through crossfire-workshop-components
- native draft recipe projected through design-workshop-component-locations
- native draft recipe projected through design-workshop-special-locations
- faction roster before and after the documented operation in design-workshop-two-base-retirement
- faction roster before and after the documented operation in design-workshop-two-base-upgrade
- faction roster before and after the documented operation in design-workshop-queued-upgrade
- faction roster before and after the documented operation in design-workshop-queued-upgrade-shortfall
- faction roster before and after the documented operation in crossfire-workshop-upgrade
- faction roster before and after the documented operation in crossfire-workshop-upgrade-insufficient
- faction roster before and after the documented operation in design-workshop-individual-upgrade
- faction roster before and after the documented operation in design-workshop-recreated-design-production
- allocation, flags and removal projected through design-workshop-built-retirement
- allocation, flags and removal projected through design-workshop-queued-retirement
- allocation, flags and removal projected through design-workshop-obsolete
- allocation, flags and removal projected through design-workshop-persistence
- allocation, flags and removal projected through design-workshop-retirement
- allocation, flags and removal projected through design-workshop-done-cancel
- painted source and target stats in the full Workshop upgrade quote
- source creation and target selection in the original upgrade trace
- available weapon grid cells and stock tooltip draft

</details>

## Changed files

The following paths are relative to the repository root. Status is relative to the source base.

### Modified (44)

```text
GLSMAC_data/default/game/event/attack_unit.gls.js
GLSMAC_data/default/game/event/credit_research_income.gls.js
GLSMAC_data/default/game/event/initialize_technologies.gls.js
GLSMAC_data/default/game/event/process_base_production.gls.js
GLSMAC_data/default/game/event/set_base_production.gls.js
GLSMAC_data/default/game/events.gls.js
GLSMAC_data/default/game/facilities.gls.js
GLSMAC_data/default/game/faction_economy.gls.js
GLSMAC_data/default/game/game.gls.js
GLSMAC_data/default/game/research.gls.js
GLSMAC_data/default/ui/parts/game/bottom_bar/bottom_bar.gls.js
GLSMAC_data/default/ui/parts/game/bottom_bar/object_preview.gls.js
GLSMAC_data/default/ui/parts/game/game.gls.js
GLSMAC_data/default/ui/parts/game/menu/menu.gls.js
GLSMAC_data/default/ui/parts/game/popup/base_screen.gls.js
GLSMAC_data/default/ui/parts/game/popup/base_screen/bottom_bar/production.gls.js
GLSMAC_data/default/ui/parts/game/popup/base_screen/bottom_bar/queue.gls.js
GLSMAC_data/tests/unit_combat_model.gls.js
src/game/backend/CMakeLists.txt
src/game/backend/Game.cpp
src/game/backend/Game.h
src/game/backend/GameResearch.cpp
src/game/backend/Player.cpp
src/game/backend/Player.h
src/game/backend/base/Base.cpp
src/game/backend/base/Base.h
src/game/backend/base/BaseProduction.cpp
src/game/backend/base/ProductionState.h
src/game/backend/base/production/Unit.cpp
src/game/backend/base/production/Unit.h
src/game/backend/faction/Faction.cpp
src/game/backend/faction/Faction.h
src/game/backend/resource/ResourceManager.cpp
src/game/backend/technology/Research.cpp
src/game/backend/technology/Research.h
src/game/backend/unit/Def.cpp
src/game/backend/unit/Def.h
src/game/backend/unit/Unit.cpp
src/game/backend/unit/Unit.h
src/game/backend/unit/UnitManager.cpp
src/game/backend/unit/UnitManager.h
src/gse/tests/mocks/ProductionFixture.cpp
tools/behavior-tests/catalog.json
tools/behavior-tests/lanes.json
```

### Added (37)

```text
GLSMAC_data/default/game/event/set_base_production_queue.gls.js
GLSMAC_data/default/game/event/workshop_design.gls.js
GLSMAC_data/default/game/event/workshop_hurry.gls.js
GLSMAC_data/default/game/event/workshop_operation.gls.js
GLSMAC_data/default/game/workshop.gls.js
GLSMAC_data/default/ui/parts/game/map_shortcuts.gls.js
GLSMAC_data/default/ui/parts/game/menu/workshop_orders.gls.js
GLSMAC_data/default/ui/parts/game/popup/base_screen/queue.gls.js
GLSMAC_data/default/ui/parts/game/save_game.gls.js
GLSMAC_data/default/ui/parts/game/workshop/editor.gls.js
GLSMAC_data/default/ui/parts/game/workshop/milestone.gls.js
GLSMAC_data/default/ui/parts/game/workshop/modal.gls.js
GLSMAC_data/default/ui/parts/game/workshop/preferences.gls.js
GLSMAC_data/default/ui/parts/game/workshop/view.gls.js
GLSMAC_data/default/ui/parts/game/workshop/workshop.gls.js
GLSMAC_data/tests/_design_workshop_ui_fixture.gls.js
GLSMAC_data/tests/design_workshop_ui.gls.js
GLSMAC_data/tests/workshop_catalog_native.gls.js
GLSMAC_data/tests/workshop_geometry_candidate.gls.js
GLSMAC_data/tests/workshop_operations_native.gls.js
GLSMAC_data/tests/workshop_research_native.gls.js
scripts/game/workshop-abilities.ts
scripts/game/workshop-components.ts
scripts/game/workshop.ts
scripts/tests/workshop-ui.ts
scripts/tests/workshop.ts
scripts/ui/workshop.ts
src/game/backend/persistence/SavedWorld.cpp
src/game/backend/persistence/SavedWorld.h
src/game/backend/workshop/Catalog.cpp
src/game/backend/workshop/Catalog.h
src/game/backend/workshop/Hurry.h
src/game/backend/workshop/Operation.cpp
src/game/backend/workshop/Operation.h
tools/behavior-tests/workshop-wave1.md
tools/behavior-tests/workshop_geometry_candidate.py
tools/scripts/workshop.test.mjs
```
