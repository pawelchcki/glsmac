# Wave 7 faction turns and local multiplayer

The candidate builds on `cdab22b2` on `feat/traced-w07-ai-turns`. The reference data is the checked-in GOG Alien Crossfire 2.0 and Classic case/observation JSON. This work used their published contracts and the GLSMAC implementation. The recorded cases and observations are unchanged.

## Gameplay

- The stock Gaian opening creates seven one-citizen headquarters. Initial technologies come from faction declarations. Starting treasury includes faction ENERGY, and the active human receives the first local income. Sparta receives the installed Scout Rover. The Transcend start gives each faction a separate Colony Pod. Rival Scout projects start with five minerals at Citizen and two at Transcend.
- Closing the human round runs upkeep, production, growth and orders for each living rival in slot order. Queued consequences settle before the following faction acts. New reinforcements can act in the same round. The year boundary separates the last rival from Planet and the new human phase.
- Land patrols choose legal wrapped neighbours, spend movement using terrain costs and reveal tiles. They can open Unity Pods, hold a threatened capital and dispatch a replacement Scout. Colony routes include the Peacekeepers’ polar approach. Land Formers evaluate Forest, Mine, Road and Solar Collector jobs through the terrain rules.
- Production uses available Workshop recipes, treasury and current garrison. It covers Scout Patrols, Colony Pods, Formers, Scout Rovers, Synthmetal Sentinels and Recycling Tanks. The University can reselect its original decision during the opening round. Size-one rival capitals can keep accumulating minerals on a Pod. In the traced Citizen Gaian opening the single capital retains its last citizen when its Pod completes.
- AI row costs use difficulty and social ratings. AI research uses the installed technology table, current ownership and faction preferences. Laboratory income, the University’s free technology and breakthroughs, military hurry spending and Morgan’s move into Free Market run against authoritative state. Intermediate difficulty production discounts are policy estimates.
- Existing combat, psi, artillery, aircraft, transport, sea terraforming, crawler, probe and diplomacy systems participate in the round. The tests distinguish evaluation from attack, movement from damage and staged encounters from ordinary campaign starts.
- Local Hotseat creates two humans and five computers. The active seat owns input and its first city upkeep waits for the recipient to open the map. A black cover hides the map, accepts password enrollment or verification, and supports saving at handoff. Reload restores the recipient, held Scouts, completed seats, economy, technology, diplomacy, Council, relationships and random state. Classic early-turn confirmation starts on Cancel. The Pause at End of Turn control commits on OK and discards on Cancel. Selecting the second seat changes unit ownership and HUD focus.

## Build and verification

Run from the repository root. Generated files are confined to ignored output paths. The local verification used Emscripten 4.0.22, a FastDebug build and two-worker focused suites.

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
git diff --check
```

The Python adapters below drive the WASM through its GSE worker and compare projections with the checked-in observations. The units listed in the result column are specific to each adapter. They should not be added together as an overall fidelity score.

For the commands below, `R` is the WASM JavaScript entry point, `T` is the behavior-test runner directory and `S` is its state-trace directory.

```sh
R=build/wasm/bin/GLSMAC.js
T=tools/behavior-tests
S=$T/state_trace
python3 "$T/fast.py" --runtime "$R" --suite ai-world-round --suite ai-expansion-census --suite ai-land-orders --suite ai-opening-economy --suite wave7-hotseat --jobs 2 --report /tmp/w07-final-five.json
python3 "$T/fast.py" --runtime "$R" --suite ai-world-round --suite ai-expansion-census --suite wave7-hotseat --suite base-production-economy --jobs 2 --timeout 300 --report /tmp/w07-round-final.json
python3 "$T/fast.py" --runtime "$R" --suite ai-opening-economy --suite computer-production --jobs 2 --timeout 180
python3 "$T/fast.py" --runtime "$R" --suite ai-land-orders --jobs 2 --timeout 90
python3 "$S/ai_world_round_candidate.py" --runtime "$R"
python3 "$S/ai_economy_candidate.py" --runtime "$R"
python3 "$T/ai_land_orders_candidate.py" --runtime "$R"
python3 "$S/hotseat_candidate.py" --runtime "$R"
python3 "$S/rival_colony_replay.py" --runtime "$R"
PYTHONPATH="$T" python3 "$S/crawler_posting_candidate.py" --runtime "$R"
python3 "$T/unit_domains_candidate.py" --runtime "$R"
python3 "$T/combat/replay_encounters.py" --runtime "$R"
python3 "$S/probe_research_replay.py" --runtime "$R"
python3 "$T/diplomacy/replay.py" --runtime "$R" --case ai-hive-battle-plans
python3 "$T/diplomacy/replay.py" --runtime "$R" --case ai-hive-capital-guard
python3 "$T/ui/base_governor_candidate.py" --runtime "$R"
python3 "$S/social_policy_replay.py" --runtime "$R"
python3 "$T/fast.py" --runtime "$R" --suite exploration-sites --suite former-work --jobs 2
node --test tools/scripts/ai-controller.test.mjs
node --test tools/scripts/ai-land-orders.test.mjs
node --test tools/scripts/hotseat.test.mjs
```

Additional suite-only commands used during iteration and final verification included:

```sh
python3 "$T/fast.py" --runtime "$R" --suite wave7-hotseat --jobs 2 --timeout 150 --report /tmp/w7-hotseat-final.json
python3 "$T/fast.py" --runtime "$R" --suite ai-land-orders --jobs 2 --timeout 90 --report /tmp/w07-morgan-sentinel-build14.json
python3 "$T/fast.py" --runtime "$R" --suite ai-world-round --suite ai-expansion-census --jobs 2 --report /tmp/w07-f2.json
python3 "$T/fast.py" --runtime "$R" --suite ai-world-round --suite ai-expansion-census --suite ai-land-orders --suite base-production-economy --jobs 2 --timeout 180 --report /tmp/w07-f11.json
python3 "$T/fast.py" --runtime "$R" --suite ai-world-round --suite ai-expansion-census --suite ai-land-orders --suite ai-opening-economy --suite wave7-hotseat --suite base-production-economy --suite computer-production --jobs 2 --timeout 300 --report /tmp/w07-all-focused.json
```

The independent verifier smoke compiled its temporary driver with `c++ -std=c++23 -Isrc -x c++ - src/game/backend/turn/SeatPassword.cpp -o "$work/seat"`, then ran the resulting executable. The driver compared the verifier against 4,096 iterations of Python's `hashlib.sha3_256` for the salt bytes 0–15 and password `local seat`.

Early colony, crawler, domain and combat runs used an immutable copy of the incremental binary at `/tmp/w07-unit-runtime.1IvYdS/GLSMAC.js`. The Battle Plans, guard and probe comparisons used `/tmp/w07-military-build9-4fuvhdfq/GLSMAC.js`. Both came from this branch. GSE source was snapshotted for each run. Shell output was redirected to temporary logs, and the focused suite runner also emitted temporary JSON reports. No full-lane sweep was run.

## Results

| Verification | Passed observations |
| --- | --- |
| Types, lint, formatting and Node | All three static checks passed. Node ran 101 tests with 101 passes. The focused AI economy, land and Hotseat Node invocations passed 13, 4 and 2 tests respectively. |
| Citizen and Transcend | Seven capitals, faction slots, technology sets and mineral stocks at both starts. Seven and fourteen opening units respectively. All seven Citizen opening balances and all seven MY2102 project and research records matched in both difficulties. |
| Native order and production | 16 ordered faction/upkeep/year events. 21 ordered city samples include every rival before and after production, all six queue changes, the repeated University commitment, and human upkeep. |
| Registered suites, final WASM | ai-world-round 3 scenarios/116 assertions, ai-expansion-census 1/380, ai-land-orders 5/16, ai-opening-economy 7/28, wave7-hotseat 4/46. The five new suites passed 20 scenarios and 586 assertions. The two adjacent economy suites passed 9/107 and 16/95. |
| Economy and research through MY2109 | 63/63 each for projects, minerals, targets, labs and technology inventories. The hurry case matched 21/21 treasuries. Free Market matched 28/28 treasuries and 28/28 each for pending and active economic models. Six additional case projections contributed 30 checkpoints and 21 distinct readbacks. |
| Economy and research through MY2132 | The integrated fixture ran 224 player-years. At 17 exported checkpoints, projects matched 114/119, mineral stocks 107/119, accumulated labs 109/119, research targets 119/119 and owned technology sets 119/119. |
| Arid settlement and vehicles | All 119 city population observations matched. All 51 Gaian/University/Believer project and stock tuples and all 17 paired human/rival Pod counts matched. All-owner inventories grouped by prototype matched in 90/119 owner-year samples. |
| Land | 283 matched comparisons across 8 recorded movement, guard, reinforcement and work cases. |
| Colony expansion and crawlers | 51 + 126 colony replay assertions. Crawler home, transfer, Hive route and intake checks passed 7 + 4 + 9 + 3. |
| Aircraft, naval units and sea improvements | 323 matched fields across 71 recorded unit-domain cases. |
| Combat and probes | 23 projections across 14 contracts plus three embedded PCM cues. The separate probe replay passed 48 + 22 assertions across two cases. |
| Diplomacy | 10 Battle Plans checkpoints, 70 unit and 70 city locations. Two Hive capital-guard cases passed six checkpoints, including 42 unit and 42 city locations. |
| Governor and social | 10 city governor checkpoints and both Classic completion selections. Two Political activation branches and Morgan Free Market passed 7 + 7 + 4 checkpoints and 66 + 66 + 68 assertions. |
| Hotseat and UI | 35 setup comparisons, seven Classic map/handoff samples, seven native recipient checks, 49 capital stocks, 49 player/capital/research rows, 49 unit/order/movement rows, six warning states and seven pause-preference states. Wrong-password reselection and both restored Scout states matched. |
| Other focused regressions | Exploration sites passed 2 scenarios/19 assertions. Former work passed 30/60. An independent native verifier check compared the SHA3 result with Python hashlib, rejected an incorrect password and round-tripped a freshly salted record, 3/3 assertions. |

Node v24.10.0, Python 3.14.3 and CMake 4.2.3 ran these checks. Final SHA-256 values are `f9dfc063f603c85e94e1d6fb9522ae8f49b40a2b542f0178e0662bf6b55cf4b4` for GLSMAC.js, `9a5249dab03c1109fe2708f12e844de63d674950e8201a85c262e92f7d53e251` for GLSMAC.wasm and `d7f5b6d2e96cc15fc532b617413ae870cccb07e60368afe98d7d3d283eb73f25` for the staged script manifest.

### Iteration results

- Build attempts 1–3 failed during concurrent native interface edits. Errors included a clang frontend crash and incorrect const access to base intake/consumption. Attempts 4–7 linked. Attempt 8 rejected a schema field using a C++ reserved word. Renaming it fixed the build. Attempts 9–15 linked. Build 15 adds rollback of child events queued during a rejected faction action.
- Early world and land suites exceeded a 30-second budget or emitted two summaries. The staged suites now use the runner's single summary. A GSE inline array-access error was corrected. The original colony replay exposed three divergent routes before the polar path correction. The final replay asserts all three endpoints.
- Interim workers rejected a stale TypeScript package or detected a changed runtime during a multi-suite run. These results were discarded. One requested test timeout of 360 seconds was rejected at argument validation and rerun with the supported maximum of 300 seconds.
- Restoring an empty shared-tile extension initially failed. Loading now accepts the serialized empty section. Hotseat tests also exposed a missing saved leader title and missing immediate feedback after Hold. The corrected archive and UI checks exercise these paths. A later census regression exposed six missing University ownership records. The additional technology granted at the first Secrets of the Human Brain breakthrough now has a tested apply/rollback path.
- The previous governor test applied production manually after normal turn dispatch had already applied it. The revised test subscribes to the real completion notice and checks the same two recorded next projects. The city-order replay initially tried to read a non-scalar event argument from the scalar completion notice. It now obtains the acting faction directly.
- A headless graphics access failed in an attempted full combat-animation run. The verified combat check supplies a first-frame animation sink and checks real turn submission, targeting, validation and battle entry. Final casualty and promotion checks use bounded resolved sequences.

## Evidence boundaries

- Normal startup chooses sites using the GLSMAC map generator. The world tests check ownership, co-location, stable sites, production and stocks. Fixed-position movement and military replays start from the recorded fixture coordinates. Original seed equivalence, intermediate position-memory writes and general target scores remain unverified.
- The all-faction opening comparisons use normalized installed-rule inputs on synthetic flat-arid terrain. Only technologies and components needed by the fixtures have complete definitions. Early difficulty observations establish different starts at Citizen and Transcend. The specialist-to-thinker production curve interpolates between measured endpoints.
- The stock arid campaign has seven surviving one-citizen capitals through MY2132. The University and Believers accumulate 36 minerals each on Colony Pod, and the only Pod is the human Gaian one at MY2132. Fertile and pre-stocked expansion tests exercise actual founding and travel. An arbitrary-map escort policy remains unverified.
- Native Scout disappearances in MY2126–2128 and changes in vehicle slots and cross-owner home records have no demonstrated cause in the clean contracts. The current implementation does not remove a vehicle solely to reproduce a year or reinterpret its valid home pointer. This affects the second Morgan Sentinel and late project, lab and support totals. The separate guarded-capital scenario tests redistribution after a patrol is already gone. Five Morgan project and mineral observations diverge in MY2128–2132. Mineral stocks diverge in four late Hive and three Peacekeeper observations. Labs diverge in six Hive and four Peacekeeper observations. The replay enforces the supported fields and reports these differences separately.
- Chopper evidence covers target evaluation and return to base. It contains no committed Chopper attack. The military comparisons include staged resolution data for damage and presentation and a headless animation sink. Prepared cases establish the observed attacker and target. Simultaneous asynchronous attacks from several factions interleaved with their economic upkeep remain unverified.
- Hotseat coverage uses the production UI scripts, a headless display fixture, native event authorization, and a real on-disk save loaded into a fresh native world in one WASM process. Pixel geometry, global input routing in a live window, audiovisual timing, startup in a separate OS process, and reload after browser storage teardown remain unverified.
- A command from one worker accidentally included a broad `ai_difficulty*` glob piped to `head -0`. It returned no reference contents. The worker did not inspect or use reference-adapter contents. Whether the shell child opened a matching file before the pipe closed is unverified.

## Files in this change

107 paths. A denotes an addition and M a modification.

```text
M	GLSMAC_data/default/factions.gls.js
M	GLSMAC_data/default/game/base_energy_allocation.gls.js
M	GLSMAC_data/default/game/bases.gls.js
M	GLSMAC_data/default/game/computer_colony.gls.js
M	GLSMAC_data/default/game/computer_combat.gls.js
M	GLSMAC_data/default/game/computer_hurry.gls.js
A	GLSMAC_data/default/game/computer_land_orders.gls.js
M	GLSMAC_data/default/game/computer_production.gls.js
M	GLSMAC_data/default/game/energy_income.gls.js
M	GLSMAC_data/default/game/event/advance_research.gls.js
M	GLSMAC_data/default/game/event/computer_base_production.gls.js
M	GLSMAC_data/default/game/event/credit_energy_income.gls.js
M	GLSMAC_data/default/game/event/explore_site.gls.js
M	GLSMAC_data/default/game/event/grant_technology.gls.js
M	GLSMAC_data/default/game/event/spawn_base.gls.js
M	GLSMAC_data/default/game/game.gls.js
M	GLSMAC_data/default/game/research.gls.js
A	GLSMAC_data/default/game/research_bonus.gls.js
M	GLSMAC_data/default/game/research_policy.gls.js
M	GLSMAC_data/default/game/unit_rules.gls.js
M	GLSMAC_data/default/game/world/default.gls.js
M	GLSMAC_data/default/ui/parts/game/bottom_bar/mini_map.gls.js
A	GLSMAC_data/default/ui/parts/game/hotseat_handoff.gls.js
M	GLSMAC_data/default/ui/parts/game/opening.gls.js
A	GLSMAC_data/default/ui/parts/game/popup/first_turn_warning.gls.js
M	GLSMAC_data/default/ui/parts/game/popup/popup.gls.js
M	GLSMAC_data/default/ui/parts/game/save_game.gls.js
M	GLSMAC_data/default/ui/parts/game/workshop/preferences.gls.js
M	GLSMAC_data/default/ui/parts/game/workshop/workshop.gls.js
A	GLSMAC_data/default/ui/parts/mainmenu/steps/hotseat.gls.js
A	GLSMAC_data/default/ui/parts/mainmenu/steps/hotseat_load.gls.js
A	GLSMAC_data/default/ui/parts/mainmenu/steps/hotseat_roster.gls.js
M	GLSMAC_data/default/ui/parts/mainmenu/steps/multiplayer_type.gls.js
M	GLSMAC_data/default/ui/parts/mainmenu/steps/select_faction.gls.js
M	GLSMAC_data/default/units/defs.gls.js
A	GLSMAC_data/tests/_ai_economy_ledger.gls.js
A	GLSMAC_data/tests/_ai_land_replay.gls.js
A	GLSMAC_data/tests/_ai_opening_world.gls.js
M	GLSMAC_data/tests/_diplomacy_replay.gls.js
A	GLSMAC_data/tests/ai_expansion_census.gls.js
A	GLSMAC_data/tests/ai_land_orders.gls.js
A	GLSMAC_data/tests/ai_opening_economy.gls.js
A	GLSMAC_data/tests/ai_world_round.gls.js
M	GLSMAC_data/tests/base_governor.gls.js
M	GLSMAC_data/tests/base_production_economy.gls.js
M	GLSMAC_data/tests/computer_production.gls.js
M	GLSMAC_data/tests/wave5_combat.gls.js
A	GLSMAC_data/tests/wave7_hotseat.gls.js
A	scripts/contracts/ai-controller.schema.json
A	scripts/contracts/hotseat.schema.json
A	scripts/game/ai-controller.ts
A	scripts/game/ai-land-orders.ts
A	scripts/ui/hotseat.ts
M	src/GLSMAC.cpp
M	src/game/FrontendRequest.h
M	src/game/backend/CMakeLists.txt
M	src/game/backend/Game.cpp
M	src/game/backend/Game.h
M	src/game/backend/GameOpening.cpp
M	src/game/backend/GameResearch.cpp
M	src/game/backend/State.cpp
M	src/game/backend/State.h
A	src/game/backend/ai/LandOrders.cpp
A	src/game/backend/ai/LandOrders.h
A	src/game/backend/ai/Production.h
A	src/game/backend/ai/Research.cpp
M	src/game/backend/base/Base.cpp
M	src/game/backend/base/Base.h
M	src/game/backend/base/BaseProduction.cpp
M	src/game/backend/base/FacilityDef.cpp
M	src/game/backend/event/Event.h
M	src/game/backend/faction/Faction.cpp
M	src/game/backend/persistence/SavedWorld.cpp
M	src/game/backend/persistence/SavedWorld.h
M	src/game/backend/technology/Bindings.cpp
M	src/game/backend/turn/CMakeLists.txt
A	src/game/backend/turn/FactionRound.cpp
A	src/game/backend/turn/Hotseat.cpp
A	src/game/backend/turn/SeatPassword.cpp
A	src/game/backend/turn/SeatPassword.h
M	src/game/frontend/Game.cpp
M	src/game/frontend/Game.h
M	src/game/frontend/base/Base.cpp
M	src/game/frontend/base/Base.h
M	src/game/frontend/base/BaseManager.cpp
M	src/game/frontend/unit/Unit.cpp
M	src/game/frontend/unit/Unit.h
M	src/game/frontend/unit/UnitManager.cpp
M	src/game/frontend/unit/UnitManager.h
M	src/gse/tests/mocks/ProductionFixture.cpp
M	src/ui/dom/Input.cpp
M	src/ui/dom/Input.h
M	src/ui/dom/Object.cpp
A	tools/behavior-tests/ai_land_orders_candidate.py
M	tools/behavior-tests/catalog.json
M	tools/behavior-tests/combat/replay_encounters.py
M	tools/behavior-tests/diplomacy/replay.py
M	tools/behavior-tests/lanes.json
M	tools/behavior-tests/state_trace/_rival_colony_replay.gls.js
A	tools/behavior-tests/state_trace/ai_economy_candidate.py
A	tools/behavior-tests/state_trace/ai_world_round_candidate.py
A	tools/behavior-tests/state_trace/hotseat_candidate.py
M	tools/behavior-tests/state_trace/rival_colony_replay.py
A	tools/behavior-tests/wave7-implementation.md
A	tools/scripts/ai-controller.test.mjs
A	tools/scripts/ai-land-orders.test.mjs
A	tools/scripts/hotseat.test.mjs
```
