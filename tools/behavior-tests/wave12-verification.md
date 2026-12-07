# Wave 12 candidate verification

The four direct Python replays bind the named case and observation files by digest and compare recorded fields with values emitted by GLSMAC FastDebug WASM. The table covers all 39 named recordings and 11,886 passing projection comparisons. Candidate evidence covers 360 of 361 recorded checkpoints. The remaining checkpoint is a Wine startup fault. The screen group contains twelve named files. The two additional Workshop edge checks run through the existing W01 replay.

A comparison can represent a rectangle, one logical property, a PCM window classification or a complete structured list. Counts describe the checks each replay actually made. They are unsuitable as percentages of the original game's behavior.

| Recording | Passed / compared | Checkpoints sampled / recorded | Headless coverage |
|---|---:|---:|---|
| [base-operations-locations](state_trace/observations/smacx-gog-2.0-base-operations-locations.json) | 34/34 | 4/4 | Report lifecycle, highlighted production row, linked city and report controls. [Contract](state_trace/base-operations-locations.md) |
| [rendered-world-anchors](state_trace/observations/smacx-gog-2.0-rendered-world-anchors.json) | 10/10 | 2/2 | Native tile positions and addresses of HQ and Scout, east-step displacement. [Contract](state_trace/rendered-world-anchors.md) |
| [world-locations](state_trace/observations/smacx-gog-2.0-world-locations.json) | 4863/4863 | 3/3 | 1,600 tile coordinate/address triples, seven bases and units at each of three checkpoints, unit orders. Terrain payload bytes remain outside the projection. [Contract](state_trace/world-locations.md) |
| [first-city-locations](ui/observations/smacx-gog-2.0-first-city-locations.json) | 54/54 | 6/6 | City controls, chooser panels and two job rows. City-map paint and portrait ink remain open. [Contract](ui/first-city-locations.md) |
| [seeded-pod-landing-locations](ui/observations/smacx-gog-2.0-seeded-pod-landing-locations.json) | 14/14 | 8/8 | Five source-space origins and canvas rectangles anchored to the declared HQ. Intermediate sprite paint and timing remain open. [Contract](ui/seeded-pod-landing-locations.md) |
| [scout-patrol-locations](ui/observations/smacx-gog-2.0-scout-patrol-locations.json) | 8/8 | 7/7 | Patrol order, menu and native Scout path from command through the return leg. [Contract](ui/scout-patrol-locations.md) |
| [map-grid-locations](ui/observations/smacx-gog-2.0-map-grid-locations.json) | 15/15 | 7/7 | Grid options, toggles, and logical presence of grid and base borders. Pixel colors and line counts remain open. [Contract](ui/map-grid-locations.md) |
| [map-hud-locations](ui/observations/smacx-gog-2.0-map-hud-locations.json) | 6/6 | 2/2 | Menu and Commlink plates and Scout order after Hold. [Contract](ui/map-hud-locations.md) |
| [ingame-menu-locations](ui/observations/smacx-gog-2.0-ingame-menu-locations.json) | 332/332 | 13/13 | Expanded submenu plates and visible row bounds. [Contract](ui/ingame-menu-locations.md) |
| [save-load-locations](ui/observations/smacx-gog-2.0-save-load-locations.json) | 22/22 | 5/5 | Save/load selector and control bounds; sampled selector and summary state. [Contract](ui/save-load-locations.md) |
| [classic-landing-locations](ui/observations/smac-gog-classic-landing-locations.json) | 66/66 | 11/11 | Guided tour, Planetfall, base naming and return to the HUD. [Contract](ui/classic-landing-locations.md) |
| [classic-menu-viewport](ui/observations/smac-gog-classic-menu-viewport.json) | 66/66 | 5/5 | Compact menu geometry and entries at the sampled Classic steps. [Contract](ui/classic-menu-viewport.md) |
| [crossfire-menu-viewport](ui/observations/smacx-gog-2.0-crossfire-menu-viewport.json) | 31/31 | 10/10 | Compact Crossfire sliding menus and multiplayer dialogs. [Contract](ui/crossfire-menu-viewport.md) |
| [classic-random-map-setup-locations](ui/observations/smac-gog-classic-random-map-setup-locations.json) | 96/96 | 8/8 | Sliding setup controls through the random-map route. [Contract](ui/classic-random-map-setup-locations.md) |
| [classic-faction-identity-locations](ui/observations/smac-gog-classic-faction-identity-locations.json) | 96/96 | 10/10 | Setup menus, faction frame and rows, identity frame. [Contract](ui/classic-faction-identity-locations.md) |
| [classic-city-production-locations](ui/observations/smac-gog-classic-city-production-locations.json) | 137/137 | 6/6 | City and picker controls including selected cards and labels. [Contract](ui/classic-city-production-locations.md) |
| [classic-city-viewport](ui/observations/smac-gog-classic-city-viewport.json) | 108/108 | 9/9 | Compact Classic city toolbar, tabs, Tour, picker and footer. [Contract](ui/classic-city-viewport.md) |
| [crossfire-city-viewport](ui/observations/smacx-gog-2.0-crossfire-city-viewport.json) | 159/159 | 10/10 | Compact Crossfire city toolbar, tabs, picker and footer. [Contract](ui/crossfire-city-viewport.md) |
| [classic-reports-viewport](ui/observations/smac-gog-classic-reports-viewport.json) | 119/119 | 9/9 | HQ menu, report footer, seven report controls, their selection and return to the map. [Contract](ui/classic-reports-viewport.md) |
| [classic-social-locations](ui/observations/smac-gog-classic-social-locations.json) | 553/553 | 28/28 | Allocations, locks, selected model and ratings, save and load through restored state. [Contract](ui/classic-social-locations.md) |
| [classic-tutorial-preference](ui/observations/smac-gog-classic-tutorial-preference.json) | 194/194 | 20/20 | Both preference branches, draft/commit, guide and Workshop controls. [Contract](ui/classic-tutorial-preference.md) |
| [audio-visual-locations](ui/observations/smacx-gog-2.0-audio-visual-locations.json) | 96/96 | 6/6 | Mounted wide tabs and toggles, slider geometry and values, checkbox state, close and reopen. [Contract](ui/audio-visual-locations.md) |
| [crossfire-audio-visual-viewport](ui/observations/smacx-gog-2.0-crossfire-audio-visual-viewport.json) | 234/234 | 12/12 | Compact tabs, toggles, gains, draft/commit and close/reopen. [Contract](ui/crossfire-audio-visual-viewport.md) |
| [base-locator-locations](ui/observations/smacx-gog-2.0-base-locator-locations.json) | 86/86 | 13/13 | Sort controls, row and locator lifecycle, camera pan, OK, Zoom and Cancel callbacks. [Contract](ui/base-locator-locations.md) |
| [choose-production-locations](ui/observations/smacx-gog-2.0-choose-production-locations.json) | 293/293 | 11/11 | Production grid, focus, card details, accept/dismiss and city controls. [Contract](ui/choose-production-locations.md) |
| [production-queue-locations](ui/observations/smacx-gog-2.0-production-queue-locations.json) | 87/87 | 12/12 | Queue contents, card selection, detail and footer geometry through editing. [Contract](ui/production-queue-locations.md) |
| [datalinks-locations](ui/observations/smacx-gog-2.0-datalinks-locations.json) | 187/187 | 7/7 | Category selection, library/article pane geometry, footer, article identity and history. [Contract](ui/datalinks-locations.md) |
| [base-window-widget-tree](ui/observations/smacx-gog-2.0-base-window-widget-tree.json) | 175/175 | 5/5 | City/picker registrations and seven-player guard on their native game. [Contract](ui/base-window-widget-tree.md) |
| [datalinks-widget-tree](ui/observations/smacx-gog-2.0-datalinks-widget-tree.json) | 967/967 | 7/7 | Retained nodes across category, article and history navigation, plus seven-player guard. [Contract](ui/datalinks-widget-tree.md) |
| [lower-hud-widget-tree](ui/observations/smacx-gog-2.0-lower-hud-widget-tree.json) | 418/418 | 3/3 | HUD registrations and detail-map and unit-view changes. [Contract](ui/lower-hud-widget-tree.md) |
| [map-widget-tree](ui/observations/smacx-gog-2.0-map-widget-tree.json) | 730/730 | 7/7 | Top-level registrations through map, city, preferences, Workshop and reports. [Contract](ui/map-widget-tree.md) |
| [preferences-widget-tree](ui/observations/smacx-gog-2.0-preferences-widget-tree.json) | 214/214 | 5/5 | Basic and Audio/Visual pages, retained controls and dismissal. [Contract](ui/preferences-widget-tree.md) |
| [social-engineering-widget-tree](ui/observations/smacx-gog-2.0-social-engineering-widget-tree.json) | 229/229 | 5/5 | Active policy controls, ordering, selection and native draft ratings. [Contract](ui/social-engineering-widget-tree.md) |
| [original-main-audio](ui/observations/smacx-gog-2.0-original-main-audio.json) | 82/82 | 7/7 | Live Main control, preferences, actor state and one-second mixer windows. [Contract](ui/original-main-audio.md) |
| [individual-audio](ui/observations/smacx-gog-2.0-individual-audio.json) | 528/528 | 22/22 | Separate Music/SFX/Voice, stationary silence, Scout step and music before OK. [Contract](ui/individual-audio.md) |
| [technology-voice](ui/observations/smacx-gog-2.0-technology-voice.json) | 378/378 | 37/37 | On/off branches, research target and turn, reports, announcement requests and PCM from the bundled speech fallback. [Contract](ui/technology-voice.md) |
| [opening-movie-request](ui/observations/smacx-gog-2.0-opening-movie-request.json) | 7/7 | 3/4 | Ordered lookup and found/request events with a supplied resolver, skip path and selected title entry. The recorded Wine fault is excluded. [Contract](ui/opening-movie-request.md) |
| [title-credits](ui/observations/smacx-gog-2.0-title-credits.json) | 12/12 | 6/6 | Seven menu labels and selection, upward movement through both bands, Escape and click return. [Contract](ui/title-credits.md) |
| [whole-scout-blink](ui/observations/smacx-gog-2.0-whole-scout-blink.json) | 180/180 | 9/9 | Preference transactions, native Scout body and badge scene membership in the two phases, invariant world guard. [Contract](ui/whole-scout-blink.md) |

## Workshop control edges

At 800×600 the Classic Done plate measures `[136,347,236,367]` and Cancel measures `[563,347,667,367]`. The W01 replay compares both editions separately. Across its complete sweep, 192/192 rectangles match and 118/118 labels match over 17 text checkpoints. The explicit edition switch is `--ui-edition classic` or `--ui-edition crossfire`.

## Measurement boundaries

The declared opening fixtures exercise native player, base and unit state and selected gameplay events. The first-base flow mounts the production opening, advances thirty synthetic FLIC frames and opens the name editor after the last callback. Their projections omit some faction identity fields, native record bytes, economy fields and terrain bytes. The two widget world guards share the seven-player game passed to their panels. The research replay uses a separate declared research fixture for the chooser and breakthrough sequence and supplies turn advances and the award income.

The screen and widget replays mount production GSE handlers on a display fixture. The retained widget registry measures logical parents, ordering, selection, visibility and translated rectangles at the recorded wide viewport. Original glyph ink, full framebuffer pixels, transient slider paint, physical GPU output, complete Datalinks inventory/scroll, and opaque original control references remain unverified. Report chart contents, city pane art, unrelated map camera elevations, and animation timing between sampled frames also remain open.

Audio is measured before the device in the same SDL mixer used by the game. Map and Scout cues are newly synthesized, sampled at the engine's 22,050 Hz mono rate. The Applied Physics fallback uses an English eSpeak NG rendering of the announcement. The voice replay tests this fallback in two successive settled windows and after the stop command. Browser speech synthesis, the reference's separate 44,100 Hz stereo capture, physical playback, stream count and device latency require different instrumentation. Startup tests supply present/missing resource lookups and inspect requests. WVE decoding, playback and the Wine fault are outside those checks. Credits use GLSMAC's own text. Interval ticks establish direction and band crossings. Blink checks use actual actor instance membership with synthetic artwork. The original sprite pixels, hash, cadence and glyph ink span remain open.

## Reproduction

The source base was `561870b2f8a59ce125e499b5fec854dd981daa5f`. Emscripten 4.0.22, CMake 4.2.3, Node 24.10.0 and Python 3.14.3 built and ran the candidate.

The seven focused WASM suites passed 62 scenarios and 360 assertions with two workers. TypeScript type checking, ESLint and Prettier passed. All 115 Node tests passed. Earlier focused development runs also passed base-operations, ingame-menu and citizen-job-lifecycle.

| Suite | Scenarios | Assertions |
|---|---:|---:|
| design-workshop-ui | 13 | 56 |
| map-presentation | 17 | 137 |
| media-traces | 4 | 12 |
| menu-credits | 1 | 41 |
| screen-layout | 16 | 63 |
| w12-world-locations | 9 | 43 |
| widget-registry | 2 | 8 |

| Runtime input | SHA-256 |
|---|---|
| Runtime JS | `46b17ef5120460c163f3b49a99913fd7c74634f6ecda419ac2d7aec06409ed23` |
| WASM | `6baff74defbe2e285c8c227f1ee96f6bc419ecc5d8da74e1dcb03de92a0b59ec` |
| Frozen scripts | `8e3cfcedb6a81d3233e33374f6e6d9d3eb275a2479568bc78666522e9fc518a1` |

```sh
source /home/pawel/reimplementation/smac-wasm/.emsdk/emsdk_env.sh
emcmake cmake -S . -B build/wasm -DCMAKE_BUILD_TYPE=FastDebug
node tools/scripts/contracts.mjs --cpp build/wasm/generated/script-contracts.h
cmake --build build/wasm --target GLSMAC -j6
node tools/scripts/build.mjs --runtime-js build/wasm/bin/GLSMAC.js --stage build/wasm/bin/scripts
npm run scripts:types && npm run scripts:lint && npm run scripts:format && npm run scripts:test
for replay in world_layout_replay screen_layout_replay widget_registry_candidate media_trace_replay workshop_geometry_candidate; do
  python "tools/behavior-tests/${replay}.py" --runtime build/wasm/bin/GLSMAC.js || exit 1
done
python tools/behavior-tests/fast.py --runtime build/wasm/bin/GLSMAC.js --jobs 2 --timeout 180 \
  --suite w12-world-locations --suite screen-layout --suite widget-registry --suite media-traces \
  --suite map-presentation --suite menu-credits --suite design-workshop-ui
```

<details>
<summary>Changed files (101)</summary>

```text
GLSMAC_data/default/game/datalinks.gls.js
GLSMAC_data/default/game/event/move_unit.gls.js
GLSMAC_data/default/game/patrol.gls.js
GLSMAC_data/default/game/world/locations.gls.js
GLSMAC_data/default/sounds/applied-physics.wav
GLSMAC_data/default/sounds/map-ambience.wav
GLSMAC_data/default/sounds/scout-step.wav
GLSMAC_data/default/ui/parts/game/bottom_bar/bottom_bar.gls.js
GLSMAC_data/default/ui/parts/game/bottom_bar/mini_map.gls.js
GLSMAC_data/default/ui/parts/game/bottom_bar/object_preview.gls.js
GLSMAC_data/default/ui/parts/game/game.gls.js
GLSMAC_data/default/ui/parts/game/load_game.gls.js
GLSMAC_data/default/ui/parts/game/map_audio.gls.js
GLSMAC_data/default/ui/parts/game/menu/left_menu_game.gls.js
GLSMAC_data/default/ui/parts/game/menu/menu.gls.js
GLSMAC_data/default/ui/parts/game/opening.gls.js
GLSMAC_data/default/ui/parts/game/pod_landing.gls.js
GLSMAC_data/default/ui/parts/game/popup/base_locator.gls.js
GLSMAC_data/default/ui/parts/game/popup/base_operations.gls.js
GLSMAC_data/default/ui/parts/game/popup/base_screen.gls.js
GLSMAC_data/default/ui/parts/game/popup/base_screen/buttons.gls.js
GLSMAC_data/default/ui/parts/game/popup/base_screen/citizen_job.gls.js
GLSMAC_data/default/ui/parts/game/popup/base_screen/middle_area.gls.js
GLSMAC_data/default/ui/parts/game/popup/base_screen/production_grid.gls.js
GLSMAC_data/default/ui/parts/game/popup/base_screen/queue.gls.js
GLSMAC_data/default/ui/parts/game/popup/base_screen/top_buttons.gls.js
GLSMAC_data/default/ui/parts/game/popup/base_screen/viewport.gls.js
GLSMAC_data/default/ui/parts/game/popup/datalinks.gls.js
GLSMAC_data/default/ui/parts/game/popup/laboratories.gls.js
GLSMAC_data/default/ui/parts/game/popup/popup.gls.js
GLSMAC_data/default/ui/parts/game/popup/preferences.gls.js
GLSMAC_data/default/ui/parts/game/popup/report_geometry.gls.js
GLSMAC_data/default/ui/parts/game/popup/research_voice.gls.js
GLSMAC_data/default/ui/parts/game/popup/social_engineering.gls.js
GLSMAC_data/default/ui/parts/game/preferences/volume.gls.js
GLSMAC_data/default/ui/parts/game/report_panes.gls.js
GLSMAC_data/default/ui/parts/game/save_game.gls.js
GLSMAC_data/default/ui/parts/game/widget_registry.gls.js
GLSMAC_data/default/ui/parts/game/workshop/editor.gls.js
GLSMAC_data/default/ui/parts/game/workshop/modal.gls.js
GLSMAC_data/default/ui/parts/game/workshop/view.gls.js
GLSMAC_data/default/ui/parts/game/workshop/workshop.gls.js
GLSMAC_data/default/ui/parts/mainmenu/popup.gls.js
GLSMAC_data/default/ui/parts/mainmenu/sliding.gls.js
GLSMAC_data/default/ui/parts/mainmenu/steps/credits.gls.js
GLSMAC_data/default/ui/parts/mainmenu/steps/multiplayer_role.gls.js
GLSMAC_data/default/ui/parts/mainmenu/steps/multiplayer_type.gls.js
GLSMAC_data/default/ui/parts/mainmenu/steps/select_faction.gls.js
GLSMAC_data/tests/_design_workshop_ui_fixture.gls.js
GLSMAC_data/tests/_landing_location_replay.gls.js
GLSMAC_data/tests/_media_map_fixture.gls.js
GLSMAC_data/tests/_media_preferences_fixture.gls.js
GLSMAC_data/tests/_media_replay.gls.js
GLSMAC_data/tests/_research_ui_fixture.gls.js
GLSMAC_data/tests/_sliding_layout_replay.gls.js
GLSMAC_data/tests/_ui_mocks.gls.js
GLSMAC_data/tests/_widget_registry_replay.gls.js
GLSMAC_data/tests/base_operations.gls.js
GLSMAC_data/tests/media_traces.gls.js
GLSMAC_data/tests/screen_layout.gls.js
GLSMAC_data/tests/w12_world_locations.gls.js
GLSMAC_data/tests/widget_registry.gls.js
GLSMAC_data/tests/workshop_geometry_candidate.gls.js
scripts/game/social-engineering.ts
scripts/ui/city-layout.ts
scripts/ui/datalinks.ts
scripts/ui/production-grid.ts
scripts/ui/widget-tree.ts
scripts/ui/widgets/layout.ts
scripts/ui/widgets/registry.ts
scripts/ui/world-layout.ts
src/GLSMAC.cpp
src/audio/Audio.h
src/audio/PcmMonitor.h
src/audio/sdl2/SDL2.cpp
src/audio/sdl2/SDL2.h
src/config/Config.cpp
src/game/frontend/media/OpeningMovie.h
src/game/frontend/unit/Unit.cpp
src/game/frontend/unit/Unit.h
src/gse/tests/mocks/CMakeLists.txt
src/gse/tests/mocks/MediaFixture.cpp
src/gse/tests/mocks/MediaFixture.h
src/gse/tests/mocks/Test.cpp
src/gse/tests/mocks/UnitBodyCensusFixture.cpp
src/gse/tests/mocks/UnitBodyCensusFixture.h
src/loader/font/FontLoader.cpp
src/scene/actor/Sound.cpp
src/ui/dom/Sound.cpp
src/ui/dom/Sound.h
tools/behavior-tests/catalog.json
tools/behavior-tests/lanes.json
tools/behavior-tests/media_trace_replay.py
tools/behavior-tests/screen_layout_replay.py
tools/behavior-tests/wave12-verification.md
tools/behavior-tests/widget_registry_candidate.py
tools/behavior-tests/workshop-wave1.md
tools/behavior-tests/workshop_geometry_candidate.py
tools/behavior-tests/world_layout_replay.py
tools/scripts/screen-layout.test.mjs
tools/scripts/widget-registry.test.mjs
```

</details>
