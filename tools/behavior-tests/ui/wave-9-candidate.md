# Wave 9 candidate verification

The candidate started at `cdab22b2814f770002d86be86daed6b76d297c57` on `feat/traced-w09-map-reports-ui`. The two additional clean records for compact zoom presets and stock faction geometry came from repository revisions `98fa5e67` and `cb278a3c`. Recorded cases and observations are unchanged.

## Implementation and evidence

| Area | Candidate behavior | Verification and limits |
| --- | --- | --- |
| Map, viewport and minimap | Six menu commands and six keyboard bindings share a discrete camera. Relative zoom retains the target. Named presets give tile pitches of 96×48, 64×32, 200×100 and 8×4. Full Zoom Out suppresses captions, unit badges, tile selection and the lower viewport frame. Cities use a faction-colored marker. Empty-tile selection, Backspace, C, edge pan, World Map pointer navigation and the World/Detail switch use the frontend map. | Nine recorded pitch/origin checkpoints, 12 command-row rectangles, the east pan, two compact picks and 11 minimap frame rectangles match. GSE checks the presets and clamp endpoints. Intermediate pitches and the edge repeat interval are interpolated or chosen. Main-map GPU picking, overview terrain and marker pixels, wrap seams and seven-player state across each input still need a rendered replay. |
| Map and base grids, captions and blinking | Grid commands use explored tiles and the local base radii. The frontend receives the current production caption. Base name and production settings control caption visibility. Whole Unit Blinks switches the selected body along with the badge. | GSE checks grid transitions and preference commits. Terrain strokes, native caption placement, recurring animation frames and cadence still need framebuffer comparison. |
| Headquarters, city and research | The existing Base Operations, Military, Satellite, Projects and faction score screens share report navigation. Budget adds city income and maintenance ledgers, live reserves, an allocation control and a year caption. Laboratory adds a research card with prerequisite and dependent links, a breakthrough forecast, Technology/Bases tabs and category progress bars. The stock loan row displays zero. | The candidate matches 21 report-icon rectangles and selected states, three treasury checkpoints, six compact/wide pane bounds and seven research card/link rectangles. Existing tests exercise research transitions, military and project state, and compact city tabs. Technology emblems, category art, non-opening loan balances, the full report glyph inventory and faction ranking paint remain unverified. Category percentages extrapolate from technology ownership. |
| Preferences and audio | Game, Advanced, Warning, Warning continuation, Automation, Audio/Visual and Map pages share checkbox drafts, Cancel, OK and Restore Defaults. Hooks include base captions, edge scrolling, grid, whole-unit blink, tutorials, sliding windows, facility messages, workshop design/pruning and combat odds. The four live audio controls update Main, SFX, Music and Voice. Gamma preview supports one-step adjustment and cancel. | TypeScript compares stock rows and gamma samples with the JSON records. The simulation verifies live volume, cancel, commit, and tab changes. Four relative SFX gain bands match using the production gain function. Physical output, sustained music, full ramps, persisted preferences across restarts and downstream gameplay effects of the remaining switches are outside the verified set. |
| Setup and presentation | The Custom Rules window edits 18 rows, supports cancel and restore and passes pending supported rules to setup. Stock faction selection keeps seven name rows visible and routes to the existing identity editor. Title credits scroll and dismiss. The intro reports a movie lookup when enabled and supports a single transition after skip. The Interface Tour handles Escape. Tutorial Messages governs the first city and Workshop guides. | All 18 original custom-rule checks agree in the stock, edited and restored readings. Candidate tests exercise roster keyboard focus and credit scrolling. Blind research, Do or Die and the existing Classic Governor option have gameplay wiring. Other custom-rule drafts have UI state only. The city guide copy is candidate-authored. Identity glyph spans, actual roster paint, the opening backdrop, media playback, Tour connector, and the complete landing/first-turn route still need independent presentation comparison. |
| Menus, tooltips and widgets | Both menu sizes support a Map cascade, detailed mode, shorter menus, capital context menus and existing Workshop tooltips. The new context menu shares the existing Drop Pods validation. City Change/Hurry and World/Detail controls own their hover tips. | Both measured Map cascades, 36 labeled context rows and two production tooltip rectangles match. The GSE suite exercises selection, Escape and tooltip destruction. The original simple main-menu trace ends at the announcement. The shortened cascades beyond that point use candidate choices. Some context rows only dismiss the menu. The full native widget registries, glyph pixels, pointer hit tests and timing have no equivalent passing comparison here. |
| TCP/IP | Host collects session and player names. Join collects the player name, tries loopback, displays Game Not Found, retries on demand and returns to title. Native address entry and the existing connected lobby remain available when the transport supports them. | The mounted popup manager drives both paths using a simulated unavailable transport. The original two-process trace stopped at provider/session failure. A successful native socket connection, synchronized lobby, browser peers and native caret paint were not exercised. |

Some existing Phase A/B behavior appears in the table because the wave routes through it. The focused run did not compare every listed contract checkpoint, all-player snapshot, or rendered pixel.

## Environment and commands

Emscripten 4.0.22 (`0f3d2e62b`), CMake 4.2.3, Node v24.10.0 and Python 3.14.3. The tested FastDebug `GLSMAC.wasm` has SHA-256 `aa9424a9114b529e7eb69c591bd1861e1a46d96531d2c62b276e8271e307eee8`. All commands below run from the worktree root.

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
node --test tools/scripts/map-presentation.test.mjs
python3 tools/behavior-tests/fast.py --runtime build/wasm/bin/GLSMAC.js --suite map-presentation --suite research-controls --suite base-management-reports --suite ingame-menu --jobs 2 --timeout 180
python3 tools/behavior-tests/ui/map_presentation_candidate.py --runtime build/wasm/bin/GLSMAC.js
python3 tools/behavior-tests/ui/base_reports_candidate.py --runtime build/wasm/bin/GLSMAC.js
PYTHONPATH=tools/behavior-tests python3 -m unittest test_lanes test_stable_selection
git diff --cached --check
```

| Check | Result |
| --- | --- |
| Configure, contracts, WASM compile/link, script staging | Passed, including incremental rebuilds. The toolchain emitted compiler warnings. |
| TypeScript type check, ESLint, Prettier | All three passed. |
| Node tests | 84 passed, zero failed. The focused command separately passed both new tests. |
| GSE/WASM map-presentation | 16 scenarios, 133 assertions passed. |
| GSE/WASM research-controls | 15 scenarios, 97 assertions passed. |
| GSE/WASM base-management-reports | 5 scenarios, 71 assertions passed. |
| GSE/WASM ingame-menu | 10 scenarios, 65 assertions passed. |
| Final four-suite command | 4/4 suites, 46 scenarios, 366 assertions. |
| Map/controls Python replay | Nine camera pitch/origin checkpoints, one edge pan, 12 Map rows, two World Map picks, 11 frame rectangles, six report panes, seven laboratory card/link bounds, two city tooltip shells, 36 context rows, four gain bands and 18 custom-rule rows matched. |
| Report Python replay | 21/21 icon bounds and selections and 3/3 facility treasury readings matched. |
| Catalog and stable selection tests | 39 passed, zero failed. |

The focused GSE tests exercise mounted script controls, the candidate WASM runtime and shared C++ camera and mixer calculations. The UI fixture supplies events and widget properties. It produces no GPU frames or PCM capture. The hot lane was reserved for the coordinator.

### Iteration results

The following lists the build and test commands also used on intermediate revisions. A single-suite invocation uses `python3 tools/behavior-tests/fast.py --runtime build/wasm/bin/GLSMAC.js --suite map-presentation --jobs 2` with the worker timeout above on later runs. Build, stage and replay commands were repeated as the source changed.

- Early single-suite runs exposed missing suite registration, popup setup order, GSE receiver and conversion errors, an invalid quoted object key, direct indexing into a call result, and a missing fixture callable. Each failed worker counted as 0/1 suites. Successful intermediate single-suite runs included 2 scenarios/28 assertions, 5/55, 7/75 and 11/94.
- The initial mixed command substituted `--suite research-setup` for `--suite research-controls` and used the default 30-second timeout. It passed 3/4 suites, including research-setup at 8 scenarios/22 assertions. Base-management-reports timed out. A three-suite rerun with research-controls, base-management-reports and ingame-menu and a 180-second timeout passed 3/3, 30 scenarios/233 assertions.
- Intermediate four-suite runs passed 39 scenarios/319 assertions and 44/360. After the edge-pan and laboratory additions, a four-suite run passed 1/4. The other three exposed a negative operand syntax error and an invalid indexed increment. The focused map-presentation/research-controls rerun passed 2/2, 29 scenarios/226 assertions, before the final four-suite pass.
- The Node preference comparison exposed differences between Classic OCR and Crossfire spelling and the previous gamma model. The replay now normalizes the identified punctuation and two OCR spellings for Classic and checks the published grayscale values. The recorded JSON was preserved.
- The report replay and one standalone suite invocation initially failed during snapshot creation with a stale staged script package. Restaging fixed both. The map replay also exposed a GSE minimap parse error and a one-pixel floating-point floor error in the minimap frame. Both were fixed in candidate code before rerunning.

- Adding the last GSE scenarios invalidated the stable-selection inventory hash. The first final inventory run reported five failures and 28 errors. Refreshing the hash with the repository inventory function restored all 39 checks.

## Changed files

The paths below are relative to the repository root. `A` denotes a new file and `M` an edited file.

```text
M  GLSMAC_data/default/game/research_dialog.gls.js
M  GLSMAC_data/default/ui/parts/game/bottom_bar/mini_map.gls.js
M  GLSMAC_data/default/ui/parts/game/bottom_bar/object_preview.gls.js
M  GLSMAC_data/default/ui/parts/game/city_production_report.gls.js
M  GLSMAC_data/default/ui/parts/game/game.gls.js
M  GLSMAC_data/default/ui/parts/game/headquarters.gls.js
M  GLSMAC_data/default/ui/parts/game/interface_tour.gls.js
M  GLSMAC_data/default/ui/parts/game/map_shortcuts.gls.js
A  GLSMAC_data/default/ui/parts/game/menu/base_context.gls.js
M  GLSMAC_data/default/ui/parts/game/menu/left_menu_game.gls.js
A  GLSMAC_data/default/ui/parts/game/menu/map_grid.gls.js
A  GLSMAC_data/default/ui/parts/game/menu/map_view.gls.js
M  GLSMAC_data/default/ui/parts/game/menu/menu.gls.js
A  GLSMAC_data/default/ui/parts/game/menu/preference_orders.gls.js
A  GLSMAC_data/default/ui/parts/game/menu/simple_menu.gls.js
M  GLSMAC_data/default/ui/parts/game/popup/base_screen.gls.js
M  GLSMAC_data/default/ui/parts/game/popup/base_screen/bottom_bar/queue.gls.js
A  GLSMAC_data/default/ui/parts/game/popup/budget.gls.js
M  GLSMAC_data/default/ui/parts/game/popup/headquarters.gls.js
M  GLSMAC_data/default/ui/parts/game/popup/laboratories.gls.js
A  GLSMAC_data/default/ui/parts/game/popup/laboratory_diagram.gls.js
M  GLSMAC_data/default/ui/parts/game/popup/popup.gls.js
A  GLSMAC_data/default/ui/parts/game/popup/preferences.gls.js
M  GLSMAC_data/default/ui/parts/game/popup/research_voice.gls.js
A  GLSMAC_data/default/ui/parts/game/preferences/gamma.gls.js
A  GLSMAC_data/default/ui/parts/game/preferences/volume.gls.js
A  GLSMAC_data/default/ui/parts/game/report_panes.gls.js
M  GLSMAC_data/default/ui/parts/game/research.gls.js
A  GLSMAC_data/default/ui/parts/game/tooltip.gls.js
M  GLSMAC_data/default/ui/parts/game/workshop/workshop.gls.js
M  GLSMAC_data/default/ui/parts/intro.gls.js
M  GLSMAC_data/default/ui/parts/mainmenu/mainmenu.gls.js
M  GLSMAC_data/default/ui/parts/mainmenu/popup.gls.js
M  GLSMAC_data/default/ui/parts/mainmenu/steps/credits.gls.js
M  GLSMAC_data/default/ui/parts/mainmenu/steps/customize_rules.gls.js
M  GLSMAC_data/default/ui/parts/mainmenu/steps/multiplayer_host.gls.js
M  GLSMAC_data/default/ui/parts/mainmenu/steps/multiplayer_join.gls.js
M  GLSMAC_data/default/ui/parts/mainmenu/steps/multiplayer_lobby.gls.js
M  GLSMAC_data/default/ui/parts/mainmenu/steps/multiplayer_role.gls.js
M  GLSMAC_data/default/ui/parts/mainmenu/steps/multiplayer_type.gls.js
M  GLSMAC_data/default/ui/parts/mainmenu/steps/select_faction.gls.js
M  GLSMAC_data/tests/_ui_mocks.gls.js
A  GLSMAC_data/tests/map_presentation.gls.js
A  scripts/ui/preferences.ts
M  src/GLSMAC.cpp
M  src/audio/sdl2/SDL2.cpp
M  src/game/FrontendRequest.cpp
M  src/game/FrontendRequest.h
M  src/game/backend/base/BaseManager.cpp
M  src/game/frontend/CMakeLists.txt
M  src/game/frontend/Game.cpp
M  src/game/frontend/Game.h
M  src/game/frontend/base/Base.cpp
M  src/game/frontend/base/Base.h
M  src/game/frontend/base/BaseManager.cpp
M  src/game/frontend/base/BaseManager.h
M  src/game/frontend/faction/Faction.cpp
M  src/game/frontend/faction/Faction.h
M  src/game/frontend/unit/Unit.cpp
M  src/game/frontend/unit/Unit.h
M  src/game/frontend/unit/UnitManager.cpp
M  src/game/frontend/unit/UnitManager.h
A  src/game/frontend/viewport/MapGrid.cpp
A  src/game/frontend/viewport/MapGrid.h
A  src/game/frontend/viewport/MapZoom.h
M  src/game/frontend/widget/Minimap.cpp
M  src/gse/tests/mocks/Test.cpp
M  src/scene/actor/Sound.cpp
M  src/scene/actor/Sound.h
M  tools/behavior-tests/catalog.json
M  tools/behavior-tests/lanes.json
M  tools/behavior-tests/stable-selection-plan-v1.json
M  tools/behavior-tests/test_lanes.py
M  tools/behavior-tests/test_stable_selection.py
A  tools/behavior-tests/ui/map_presentation_candidate.py
A  tools/behavior-tests/ui/wave-9-candidate.md
A  tools/scripts/map-presentation.test.mjs
```
