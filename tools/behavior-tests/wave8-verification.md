# Wave 8 implementation and verification

The candidate was built on `feat/traced-w08-victory-save-editor` from `cdab22b2`. Reference input consisted of the clean contracts and their recorded JSON cases and observations. The new tests exercise the candidate’s own code and create their own saves.

## Delivered behavior and evidence boundaries

| Area | Implemented and exercised | Remaining boundary |
| --- | --- | --- |
| Conquest and defeat | Faction elimination with Do or Die, clearing surviving faction units, base ownership, captured credits, objective counts, ordinary single-player conquest and human defeat. Conquer and Explore have reconstructed actors, homes, known terrain and turn settings. Conquer expires at its configured mission year and routes through defeat, score, Replay and continuation. | The rest of the stock map is generated. Exact seeded combat resolution, unrecorded unit designs, full strategic AI and spectator turns after elimination are outside the verified projection. |
| Council, market and Ascent | Supreme Leader passage, diplomatic victory, withdrawal of further ballots during the ending, a 1,000-credit market investment, treasury validation, a twenty-turn deadline, Ascent project completion, cooperative victory among remaining pact partners, and continuation. | The original quote is established for the measured 999/1,000-credit opening. Generalized market pricing, interruptions and other Council voting circumstances have no corresponding comparison. |
| Resignation and score | Default refusal restores the game menu. Confirmation snapshots the current city population, technologies, projects and victory modifiers. Tested totals include the Gaian retirement score of 2 and economic victory score of 873 with a 32% Archives rating. Native Hall of Fame entries persist across sessions. Rankings filter by category and faction. Replay reads changes in city ownership and positions captured at turn boundaries and saved with the campaign. | Non-Citizen rating scales lack a measured denominator. The Citizen scale is inferred from the bounded records. Replay uses city history and the current minimap. Original map paint, animated credits, epilogue art, sound, portrait and archive illustrations, and precise timing have no pixel-level or audio comparison. |
| Save, Load and restart | Candidate-format v2 archives store all seven players, local seat, completion flags, map tiles, knowledge, ecology, sunspots, climate, units and cargo, city population and stores, queues and templates, facilities and projects, Workshop designs and prototypes, technology and research, social policies, diplomacy, Council, victory, campaign markers and RNG state. Incoming data is decoded in a receiving world before replacement. Manual save, overwrite acceptance/refusal, normal title and running-game load, and restart after saving use the same archive. The file picker exposes restart on the ordinary Save command. | Coverage combines codec tests, world snapshots, UI adapters and actual independent WASM processes. There was no interactive asset-loaded frontend replay or browser-relaunch test. Transient media, pending animation frames, and every possible combination of these systems have no persistence claim. |
| Autosave and interoperability | Enabling/disabling per-turn autosave, two generations under `auto/`, recovery of older and newer slots, v1 reader, and source/target edition hooks. Candidate archives marked Classic are accepted for Crossfire. The inverse direction surfaces the recorded rejection. Native writes request an IndexedDB flush when the browser's persistent mount is present. | Original proprietary .SAV and v86 .SC bytes were not used or decoded. Independent-process tests moved only candidate files between isolated WASM filesystems. Browser durability after a crash or storage quota failure remains unverified. |
| Hotseat | New/Load Multiplayer routes, alternating two local players, concealed handoff screen, masked entry with confirmation, optional blank password, salted verifiers, wrong-password reselection, Save and Exit, and protected resume. Both held Scouts keep their identities, orders and tiles on cold load. | Covered for the Gaian/Hive two-seat route on Linux/WASM. Protected entry requires the platform’s SHA-512 crypt implementation. Further seats, network PBEM and exact HUD paint are outside the exercised route. |
| Stockpile and map preferences | The same city save produces 14 minerals for Formers or retains 12 for Stockpile after a two-mineral turn. Stockpile earns one extra treasury credit, reports it in the city, shows a conversion rate on the selection card and displays 0/0 in Base Operations. Show Base Names supports draft, confirmation, persisted title state and visible captions in a new game. | Conversion for odd mineral yields rounds down in the candidate. The original trace establishes the two-mineral rate. Native preference persistence and popup draft behavior were tested separately from rendered captions. |
| Scenario Editor | Unit damage, moves expended, morale, owner/home, objective and lurking flags, countdown and expiry, creation and tile stacks, base minerals/population, mission year and reserves. The existing faction personality, strategy, diplomacy, technology, coastal elevation, sea-level simulation and New Sargasso controls share editor state and world persistence. Special rules, objectives, parameters, custom blind research, Do or Die, governors and cooperative victory affect the corresponding candidate rules. Stock and user-authored scenario launch, .SC save/load, .MP export and map replacement are wired to the editor. Movie selection covers 33 labels with focus, paging, cancellation and reset. | The 15 special flags and 13 objective flags persist. Only traced restrictions and the implemented victory predicates have enforced behavior. Supported installed unit designs can be created. Other designs, absolute sea-level editing, unknown original map fields, original binary consumption of exported .MP, other stock folders and movie playback remain outside the verified scope. |
| Presentation contracts | UI adapter tests exercise defaults, clicks, focus where modeled, text, menu return and preserved state. Screen label/geometry contracts informed the implementation. | No exact 800×600/1024×768 raster, camera offset, viewport zoom sequence, full audio/animation lifecycle, or private saved-v26 recorder replay was verified. The v26 reference archive is a recorder provenance contract. |

## Build and tests

Toolchain used Emscripten 4.0.22 (`0f3d2e62bccf8e14497ff19e05a1202c51eb0c65`), CMake 4.2.3, Node 24.10.0 and Python 3.14.3. Commands ran from the repository root. The full hot lane was excluded as requested.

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
node --test tools/scripts/score.test.mjs
node --test tools/scripts/victory.test.mjs
```

All four npm commands passed. The full Node test command passed 90/90, including the 5 score tests and 3 market tests exercised separately during development.

Each row below was selected with `python3 tools/behavior-tests/fast.py --runtime build/wasm/bin/GLSMAC.js --suite SUITE --jobs 2`. The runner also wrote individual JSON reports under the system temporary directory. The Workshop rerun used `--timeout 90` after 13 scenarios completed but process teardown exceeded the 30-second limit on the shared host.

| GSE suite | Scenarios | Native assertions |
| --- | ---: | ---: |
| victory-conditions | 8 | 250 |
| world-archive | 3 | 48 |
| scenario-editor | 9 | 100 |
| hotseat-resume | 1 | 13 |
| endgame-routes | 2 | 26 |
| stockpile-save | 1 | 10 |
| base-unit-logistics | 7 | 102 |
| commlink-controls | 3 | 28 |
| base-production-economy | 9 | 107 |
| design-workshop-ui | 13 | 56 |
| conventional-combat | 9 | 68 |

The first six are new suites. The two editor-launch assertions added after the initial combined run check that Create Scenario and Load Map reset a preceding Hotseat choice. The initial adjacent set comprised the next three. Two additional targeted regression runs covered the Workshop Save dialog and the newly exercised attack-then-capture path.

All replay commands below take `--runtime build/wasm/bin/GLSMAC.js`.

| Command | Passed comparisons |
| --- | --- |
| `python3 tools/behavior-tests/victory_replay.py` | 21 seven-faction market states, Supreme Leader votes, deadline, Explore opening, Conquer's six cities and nine units, final faction rosters. |
| `python3 tools/behavior-tests/ui/world_archive_candidate.py` | Conquer actor checkpoints 4/4 in writer and 6/6 in reader, 2/2 autosave generation histories, 2/2 edition decisions. 48 writer and 44 reader GSE assertions. |
| `python3 tools/behavior-tests/ui/queue_persistence_candidate.py` | 15/15 writer and 6/6 reader projections for queues, governors and templates, 36 and 20 native assertions. All three archive hashes survived the process boundary. |
| `python3 tools/behavior-tests/ui/scenario_editor_candidate.py` | 36/36 editor projections, 100 GSE assertions. |
| `python3 tools/behavior-tests/ui/hotseat_resume_candidate.py` | Writer and fresh reader matched the slot summary, five and four seat/year/cover projections, both orders and both candidate positions. 13 writer and 6 reader assertions. |
| `python3 tools/behavior-tests/ui/ending_candidate.py` | 14 projected score, rating, Replay and Stockpile values across three recordings. |

Other verification included `git diff --check`, `git diff --cached --check`, `node --check tools/behavior-tests/ui/queue_persistence_worker.cjs`, and `python3 -m py_compile` on the five new Python candidate replays. Targeted compiler checks used the configured Emscripten compile flags with `-fsyntax-only` on the new editor and storage code and affected runtime/fixture translation units. A temporary native C++23 preference probe ran in three processes using the same profile to disable, restore and read the map setting. A temporary Emscripten/Node probe verified SHA-512 crypt on the target runtime.

The final combined run used the same six new suite IDs with `--jobs 2 --timeout 120` and passed all 24 scenarios and 447 assertions. The resulting build and input fingerprints are below.

- `runtime_sha256` — `d47e2d37992453821410a4e0300aa0ccf33748e58665cfe0325042630a363ba1`
- `wasm_sha256` — `2e546fd14ba5696969656e4c32281efa604e18cd347712f669a076f3e7b756b4`
- `scripts_sha256` — `a835410651cec7da2fff8565e7ad650071b4e696008d9a31f7aa1ab7578363a8`

### Failures found during iteration

Early incremental builds caught a shared-source edit during compilation, invalid nested native-binding macros, a missing GSE call context, and declarations that preceded their implementations. The compiler also caught protected access to a campaign marker. Subsequent builds succeeded after those fixes.

Initial GSE runs caught duplicate behavior summaries, incorrect object/array indexing, attempts to serialize GSE field references, and a mock using a string where the native renderer supplies a color. The tests also exposed a missing popup menu dependency in a fixture, unsupported Float-to-Int conversion, a stale vehicle readback after combat, and a member compound assignment in the Stockpile display. Earlier script snapshots were rejected while the runtime or TypeScript package was being restaged. Some native suites completed their assertions and exceeded the runner deadline during cleanup. The focused suites were rerun with the corrected sources and appropriate per-suite deadlines. The first lint run rejected a bigint expression in a template string. The subsequent lint, type, format and Node runs passed.

## Changed files

The combined commit contains 51 added and 82 modified files. The list uses Git status letters.

```text
M	CMakeLists.txt
M	GLSMAC_data/default/game/event/advance_turn.gls.js
M	GLSMAC_data/default/game/event/attack_unit.gls.js
M	GLSMAC_data/default/game/event/complete_turn.gls.js
M	GLSMAC_data/default/game/event/despawn_unit.gls.js
A	GLSMAC_data/default/game/event/edit_city.gls.js
M	GLSMAC_data/default/game/event/edit_planet_terrain.gls.js
A	GLSMAC_data/default/game/event/edit_scenario.gls.js
A	GLSMAC_data/default/game/event/edit_vehicle.gls.js
A	GLSMAC_data/default/game/event/energy_market.gls.js
M	GLSMAC_data/default/game/event/process_base_production.gls.js
A	GLSMAC_data/default/game/event/review_scenario_capture.gls.js
M	GLSMAC_data/default/game/event/set_base_production.gls.js
M	GLSMAC_data/default/game/event/set_base_production_queue.gls.js
M	GLSMAC_data/default/game/event/set_social_policy.gls.js
M	GLSMAC_data/default/game/event/spawn_unit.gls.js
A	GLSMAC_data/default/game/event/victory_continue.gls.js
M	GLSMAC_data/default/game/events.gls.js
M	GLSMAC_data/default/game/game.gls.js
A	GLSMAC_data/default/game/replay.gls.js
A	GLSMAC_data/default/game/scenario.gls.js
A	GLSMAC_data/default/game/score.gls.js
A	GLSMAC_data/default/game/stockpile.gls.js
A	GLSMAC_data/default/game/world/stock_scenario.gls.js
M	GLSMAC_data/default/ui/parts/game/base_operations.gls.js
M	GLSMAC_data/default/ui/parts/game/bottom_bar/mini_map.gls.js
M	GLSMAC_data/default/ui/parts/game/bottom_bar/object_preview.gls.js
M	GLSMAC_data/default/ui/parts/game/city_production_report.gls.js
M	GLSMAC_data/default/ui/parts/game/commlink.gls.js
M	GLSMAC_data/default/ui/parts/game/diplomacy_editor.gls.js
A	GLSMAC_data/default/ui/parts/game/endgame.gls.js
M	GLSMAC_data/default/ui/parts/game/game.gls.js
A	GLSMAC_data/default/ui/parts/game/hotseat.gls.js
A	GLSMAC_data/default/ui/parts/game/load_game.gls.js
M	GLSMAC_data/default/ui/parts/game/menu/definitions.gls.js
A	GLSMAC_data/default/ui/parts/game/menu/edit_vehicle.gls.js
M	GLSMAC_data/default/ui/parts/game/menu/left_menu_game.gls.js
M	GLSMAC_data/default/ui/parts/game/menu/menu.gls.js
M	GLSMAC_data/default/ui/parts/game/menu/planet_editor.gls.js
A	GLSMAC_data/default/ui/parts/game/menu/scenario_commands.gls.js
M	GLSMAC_data/default/ui/parts/game/menu/unit_logistics.gls.js
M	GLSMAC_data/default/ui/parts/game/menu/workshop_orders.gls.js
M	GLSMAC_data/default/ui/parts/game/popup/base_screen.gls.js
M	GLSMAC_data/default/ui/parts/game/popup/base_screen/buttons.gls.js
A	GLSMAC_data/default/ui/parts/game/popup/base_screen/edit_base.gls.js
M	GLSMAC_data/default/ui/parts/game/popup/base_screen/queue.gls.js
A	GLSMAC_data/default/ui/parts/game/popup/endgame.gls.js
A	GLSMAC_data/default/ui/parts/game/popup/map_preferences.gls.js
M	GLSMAC_data/default/ui/parts/game/popup/popup.gls.js
A	GLSMAC_data/default/ui/parts/game/popup/scenario_form.gls.js
M	GLSMAC_data/default/ui/parts/game/popup/social_engineering.gls.js
M	GLSMAC_data/default/ui/parts/game/save_game.gls.js
A	GLSMAC_data/default/ui/parts/game/victory.gls.js
M	GLSMAC_data/default/ui/parts/game/workshop/preferences.gls.js
M	GLSMAC_data/default/ui/parts/game/workshop/workshop.gls.js
M	GLSMAC_data/default/ui/parts/mainmenu/mainmenu.gls.js
M	GLSMAC_data/default/ui/parts/mainmenu/steps/main.gls.js
M	GLSMAC_data/default/ui/parts/mainmenu/steps/multiplayer_type.gls.js
A	GLSMAC_data/default/ui/parts/mainmenu/steps/play_scenario.gls.js
M	GLSMAC_data/default/ui/parts/mainmenu/steps/scenario.gls.js
M	GLSMAC_data/default/units/turns.gls.js
M	GLSMAC_data/tests/design_workshop_ui.gls.js
A	GLSMAC_data/tests/endgame_routes.gls.js
A	GLSMAC_data/tests/hotseat_resume.gls.js
A	GLSMAC_data/tests/scenario_editor.gls.js
A	GLSMAC_data/tests/stockpile_save.gls.js
A	GLSMAC_data/tests/victory_conditions.gls.js
A	GLSMAC_data/tests/world_archive.gls.js
A	scripts/game/score.ts
A	scripts/game/victory.ts
M	src/GLSMAC.cpp
M	src/GLSMAC.h
M	src/game/FrontendRequest.h
M	src/game/backend/Account.cpp
M	src/game/backend/Account.h
M	src/game/backend/CMakeLists.txt
M	src/game/backend/Game.cpp
M	src/game/backend/Game.h
M	src/game/backend/Player.cpp
M	src/game/backend/State.cpp
M	src/game/backend/State.h
M	src/game/backend/base/BaseManager.cpp
M	src/game/backend/base/BaseManager.h
M	src/game/backend/base/Capture.cpp
M	src/game/backend/diplomacy/World.cpp
A	src/game/backend/editor/MapFile.cpp
A	src/game/backend/editor/MapFile.h
A	src/game/backend/editor/ScenarioTerrain.h
A	src/game/backend/editor/Vehicle.cpp
M	src/game/backend/map/Map.cpp
M	src/game/backend/map/Map.h
A	src/game/backend/persistence/BrowserStorage.h
A	src/game/backend/persistence/Hotseat.cpp
A	src/game/backend/persistence/Hotseat.h
A	src/game/backend/persistence/MapPreferences.h
M	src/game/backend/persistence/SavedWorld.cpp
M	src/game/backend/persistence/SavedWorld.h
M	src/game/backend/resource/ResourceManager.h
M	src/game/backend/settings/Settings.h
M	src/game/backend/unit/Unit.cpp
M	src/game/backend/unit/Unit.h
M	src/game/backend/unit/UnitManager.cpp
M	src/game/backend/unit/UnitManager.h
A	src/game/backend/victory/Bindings.cpp
A	src/game/backend/victory/HallOfFame.cpp
A	src/game/backend/victory/HallOfFame.h
A	src/game/backend/victory/Victory.cpp
A	src/game/backend/victory/Victory.h
M	src/game/frontend/Game.cpp
M	src/game/frontend/Game.h
M	src/game/frontend/base/Base.cpp
M	src/game/frontend/base/Base.h
M	src/game/frontend/base/BaseManager.cpp
M	src/game/frontend/base/BaseManager.h
M	src/game/frontend/unit/Unit.cpp
M	src/game/frontend/unit/Unit.h
M	src/game/frontend/unit/UnitManager.cpp
M	src/game/frontend/unit/UnitManager.h
M	src/gse/tests/mocks/ProductionFixture.cpp
M	src/types/Buffer.cpp
M	src/ui/dom/Input.cpp
M	src/ui/dom/Input.h
M	tools/behavior-tests/catalog.json
M	tools/behavior-tests/lanes.json
A	tools/behavior-tests/ui/ending_candidate.py
A	tools/behavior-tests/ui/hotseat_resume_candidate.py
M	tools/behavior-tests/ui/queue_persistence_worker.cjs
A	tools/behavior-tests/ui/scenario_editor_candidate.py
A	tools/behavior-tests/ui/world_archive_candidate.py
A	tools/behavior-tests/victory_replay.py
A	tools/behavior-tests/wave8-verification.md
A	tools/scripts/score.test.mjs
A	tools/scripts/victory.test.mjs
```
