# Wave 5 combat and espionage verification

The candidate builds on `09f3a05addd4e057b6a0f3fdfd46eaaf8a193001` on `feat/traced-w05-combat-probe`. The reference recordings identify GOG Alien Crossfire 2.0. This work used their published contracts, case inputs and JSON observations. All implementation and replay ran locally against GLSMAC.

## Delivered behavior and evidence

| Area | Behavior exercised |
| --- | --- |
| Conventional strengths | Weapon, armor, raw and effective morale, faction and social adjustments, Soporific Gas and Dissociative Wave. The independent Python replay compares every field at each of the 24 ordered basic-strength checkpoints. Damaged and undamaged units retain the same raw strengths. |
| Battle resolution | Reactor-sized hit pools, injury, casualties, movement consumption, faster land defender disengagement, city and Perimeter Defense, rocky terrain, fungus, artillery elevation, river crossings, bunker and sensor coverage. The Node cases exercise Blink Displacer, AAA Tracking, Air Superiority, Comm Jammer, Nerve Gas and Soporific Gas using Workshop forecasts. The GSE suites check casualty rollback, movement and roster integrity. |
| Psi | Land 3:2 and sea or air 1:1, morale, Planet, Empath and Trance. Paired Mind Worm branches choose the original evaluation destination and commitment. The 633 and 950 Empath attack returns, 448 defense, and 6-to-2 and 9-to-2 forecasts are covered. At a supplied casualty sequence the native HUD event reports powers 7 and 0, psi 3 and 2, and strength text 0.65 and 1.75. |
| Artillery | Installed heavy-artillery designs use their weapon and armor values. Targeting handles range, eligible stack members, opposing batteries, nonlethal collateral, shelter and rollback. The healthy far Scout draws six evaluations at (3,3) without damage. With the adjacent Scout at (2,6) the Hive gun chooses its headquarters at (1,3). |
| Scout encounter and patrol | Spotting, 12-to-7 odds, movement reservation, cancellation and repeated approach. Human promotion retains the casualty through acknowledgement, followed by First Planetary Battle and Monument Gallery. Direct and waypoint patrols match eight positions over four turns each. The interrupted patrol stops at (19,69). Unguarded size-one capital seizure transfers five credits, removes the city, retains the Scout through the notice, then eliminates it and blocks further turns for its owner. |
| Presentation and sound | Two battle cards show unit previews, names, faction, morale, stats and current power. Enemy battles select and center the target tile. Combat events distinguish psi, conventional, amphibious and ranged effects. Three independently synthesized PCM clips ship with the game. Voice, SFX and music have separate controls. Tests compare notification windows, embedded clip format and audible versus silent buffers from the actual sound actor. |
| Human operations | The six recorded capital menu rows, Infiltrate Datalinks, Procure Research Data, Drain Energy Reserves, production and facility sabotage, and non-capital Mind Control. Infiltration sets the unilateral 4096 bit. Drain changes the complete seven-player treasury vector to 16, 5, 10, 110, 10, 10, 10. Technology theft copies Doctrine: Loyalty and retains Hive ownership. Headquarters sabotage consumes the compromised team and preserves the mineral stock. |
| Field operations and defenses | Field subversion costs 7 credits for the measured Scout and 14 with Polymorphic Encryption. Capture changes ownership and home, and rollback restores both. Base subversion handles garrisons and incompatible production choices. Defending Probe Teams can oppose an operation. Rank and social Probe enter contest and survival policy. A surviving human probe can return to headquarters. |
| Rival probe and Hunter-Seeker | Complete Turn starts the actual AI flow. A held Scout at Gaia's Landing permits the technology download and the promoted Hive probe returns to (1,3). Hunter-Seeker protects its owner. The protected team moves from (19,69) to (18,68), pauses at Yang's call, then moves to (17,67) after Close the Channel. At MY2102 the replay compares the team, guard, technology ownership and the owners, positions and populations of all seven cities. |

## Boundaries of the comparison

- Recorded random draws do not establish a general round algorithm or promotion probability. The resolver, reactor damage distribution, retreat threshold, terrain stacking and AI risk thresholds include candidate rules. The two casualty-presentation tests supply resolved rounds, so their results establish lifecycle and HUD behavior only.
- The two AI battery recordings show zero damage. Candidate regression tests cover player bombardment, artillery duels and shelter caps. Independent Laser versus Particle damage rolls remain unverified.
- The probe records establish the five-credit transfer, losses and the two field prices under their supplied inputs. Rounding on other balances, higher-morale escape odds, Probe-versus-Probe contests, city pricing and multiple eligible technologies use candidate policy. Riot, assassination and untraceable field capture are displayed without execution. Rival AI operations cover the recorded hostile Hive download and protected bypass. General rival mission selection, counterintelligence strategy and project editor placement remain open.
- Amphibious attack eligibility and sound are implemented for infantry on a water tile. The transport boarding, sailing and unloading lifecycle remains open. The full-game seaborne route was not exercised.
- UI assertions cover events, controls, selected rows, stage ordering and selected HUD values. Portraits, original artwork, glyph bounds, every camera and focus transition, animation timing, original waveforms and the full mixed browser/device audio stream remain unverified. The three generated samples are candidate assets. The audio test samples the actual actor callback after decoding a shipped WAV, independently of SDL device output.
- The state replay compares the named projections. It does not assert equality of every unit, player, diplomacy word, map sight field, or intermediate frame in each recording. The capital seizure fixture tests the five-credit transfer independently of AI upkeep. Its initial Hive treasury is ten. Multiplayer, cross-version save migration, and complete victory or post-elimination flows were not exercised.

## Build and verification commands

The native toolchain was Emscripten 4.0.22, CMake 4.2.3, Node v24.10.0 and Python 3.14.3. Commands ran from the worktree root. The coordinator owns the full hot sweep. One incremental build retained a previous embedded copy of the probe test. The additional embed command below regenerates it before the final link.

```sh
source /home/pawel/reimplementation/smac-wasm/.emsdk/emsdk_env.sh
emcmake cmake -S . -B build/wasm -DCMAKE_BUILD_TYPE=FastDebug
node tools/scripts/contracts.mjs --cpp build/wasm/generated/script-contracts.h
cmake --build build/wasm --target GLSMAC -j6
cmake --build build/wasm --target embed -j6 -- -B
cmake --build build/wasm --target GLSMAC -j6
node tools/scripts/build.mjs --runtime-js build/wasm/bin/GLSMAC.js --stage build/wasm/bin/scripts
npm run scripts:types
npm run scripts:lint
npm run scripts:format
npm run scripts:test
node --test tools/scripts/combat-espionage.test.mjs
python tools/behavior-tests/fast.py --runtime build/wasm/bin/GLSMAC.js --suite wave5-combat --suite wave5-probe --suite wave5-patrol --suite conventional-combat --suite combat-rollback-regression --suite gameplay-events --jobs 2
python tools/behavior-tests/combat/replay_strengths.py
python tools/behavior-tests/combat/replay_encounters.py
git diff --check
git diff --cached --check
```

| Final check | Passed | Failed |
| --- | ---: | ---: |
| Configure, C++ contract generation, native GLSMAC target and TypeScript staging | 4 | 0 |
| TypeScript type check, ESLint and Prettier | 3 | 0 |
| Node script tests | 68 | 0 |
| Combat and espionage Node tests, also included in the 68 | 15 | 0 |
| Basic-strength original replay | 6 cases, 24 ordered checkpoints | 0 |
| Encounter replay | 22 projections across 14 contracts, 3 embedded PCM clips | 0 |
| wave5-combat | 15 scenarios, 61 assertions | 0 |
| wave5-probe | 13 scenarios, 96 assertions | 0 |
| wave5-patrol | 3 scenarios, 24 assertions | 0 |
| conventional-combat | 9 scenarios, 68 assertions | 0 |
| combat-rollback-regression | 23 scenarios, 306 assertions | 0 |
| gameplay-events | 71 scenarios, 385 assertions | 0 |
| Combined GSE/WASM | 6 suites, 134 scenarios, 940 assertions | 0 |

| Delivered runtime artifact | SHA-256 or staged package |
| --- | --- |
| `GLSMAC.wasm` | `6188fb5cdc19d752d61da1f6c094edba9468f94364802562feac6d40016a4376` |
| `GLSMAC.js` | `affd03ca414cdfed43e6adee01274b8afd1d1fcbe03a028ca382d54f2ecc2bb3` |
| TypeScript module set | `packages/e3fb830f95b4776dfa464221602c55de17eba3196a817b297d98050811c9f474` |

All 46 changed GSE and WAV files matched their embedded bytes in the final WebAssembly executable.

## Development checks

The same build, staging and test commands above also ran incrementally. The following entries preserve the earlier failed checks and intermediate pass counts. A zero scenario count in a failed fast suite means its aggregate was rejected. The final counts use the completed run only. Prettier was applied with the repo-local `node_modules/.bin/prettier --write` to the edited TypeScript policy and Node test files. The existing `gameplay-events` regression was updated for the requested psi baseline and the native despawn receipt. The original cases and observations remained read-only.

| Focused suite selection | Status during iteration |
| --- | --- |
| `conventional-combat` | 1/1 suites passed, 9 scenarios, 68 assertions |
| `wave5-probe` | 0/1 suites passed, 0 scenarios, 0 assertions |
| `wave5-probe` | 0/1 suites passed, 0 scenarios, 0 assertions |
| `wave5-probe` | 0/1 suites passed, 0 scenarios, 0 assertions |
| `wave5-probe` | 1/1 suites passed, 5 scenarios, 53 assertions |
| `gameplay-events` | 0/1 suites passed, 0 scenarios, 0 assertions |
| `gameplay-events` | 1/1 suites passed, 71 scenarios, 385 assertions |
| `wave5-combat` | 0/1 suites passed, 0 scenarios, 0 assertions |
| `wave5-combat` | 0/1 suites passed, 0 scenarios, 0 assertions |
| `wave5-combat` | 0/1 suites passed, 0 scenarios, 0 assertions |
| `wave5-combat` | 1/1 suites passed, 5 scenarios, 19 assertions |
| `wave5-combat` `conventional-combat` `wave5-probe` `gameplay-events` `combat-rollback-regression` | 4/5 suites passed, 108 scenarios, 812 assertions |
| `wave5-combat` `wave5-probe` | 2/2 suites passed, 14 scenarios, 95 assertions |
| `wave5-combat` | 1/1 suites passed, 6 scenarios, 24 assertions |
| `wave5-probe` | 0/1 suites passed, 0 scenarios, 0 assertions |
| `wave5-patrol` `wave5-probe` | 1/2 suites passed, 11 scenarios, 88 assertions |
| `wave5-patrol` | 1/1 suites passed, 3 scenarios, 24 assertions |
| `conventional-combat` `wave5-probe` `wave5-patrol` `gameplay-events` `wave5-combat` `combat-rollback-regression` | 4/6 suites passed, 104 scenarios, 747 assertions |
| `conventional-combat` `wave5-probe` | 2/2 suites passed, 22 scenarios, 166 assertions |
| `wave5-combat` | 0/1 suites passed, 0 scenarios, 0 assertions |
| `wave5-combat` | 1/1 suites passed, 12 scenarios, 45 assertions |
| `conventional-combat` `wave5-patrol` `wave5-probe` `gameplay-events` `combat-rollback-regression` `wave5-combat` | 6/6 suites passed, 132 scenarios, 929 assertions |
| `wave5-combat` | 1/1 suites passed, 13 scenarios, 51 assertions |
| `wave5-combat` | 1/1 suites passed, 14 scenarios, 55 assertions |
| `conventional-combat` `wave5-patrol` `wave5-probe` `gameplay-events` `combat-rollback-regression` `wave5-combat` | 6/6 suites passed, 133 scenarios, 936 assertions |
| `wave5-probe` | 1/1 suites passed, 13 scenarios, 96 assertions |
| `conventional-combat` `wave5-patrol` `wave5-probe` `gameplay-events` `wave5-combat` `combat-rollback-regression` | 6/6 suites passed, 133 scenarios, 934 assertions |
| `wave5-combat` | 1/1 suites passed, 15 scenarios, 61 assertions |
| `conventional-combat` `wave5-patrol` `wave5-probe` `gameplay-events` `wave5-combat` `combat-rollback-regression` | 6/6 suites passed, 134 scenarios, 940 assertions |

Intermediate Node runs passed 10/10, 12/12 and 14/14 focused tests. Earlier complete runs passed 63/63, 64/65 and 66/66 before the final 68/68. The failing assertion exposed a 15-to-5 psi forecast where the record shows 6 to 2. Earlier native builds caught a private API call and a nested macro parse error. Focused runs caught stale GSE property wrappers, an invalid switch form, a JavaScript number outside the exact float32 bridge, premature turn scheduling, and the patrol tie at (21,67). Re-staging the current script package resolved failed snapshot starts. A misspelled suite selector was corrected to `conventional-combat`. The Emscripten link emitted its pthread and memory-growth performance warning.

## Exact file manifest

Paths are relative to the repository root. A denotes an addition and M a modification.


```text
M	GLSMAC_data/default/factions.gls.js
A	GLSMAC_data/default/game/capital_seizure.gls.js
A	GLSMAC_data/default/game/combat.gls.js
A	GLSMAC_data/default/game/combat_encounter.gls.js
A	GLSMAC_data/default/game/computer_combat.gls.js
M	GLSMAC_data/default/game/event/advance_turn.gls.js
M	GLSMAC_data/default/game/event/attack_unit.gls.js
A	GLSMAC_data/default/game/event/bombard_tile.gls.js
A	GLSMAC_data/default/game/event/combat_approach.gls.js
A	GLSMAC_data/default/game/event/combat_response.gls.js
M	GLSMAC_data/default/game/event/complete_turn.gls.js
A	GLSMAC_data/default/game/event/computer_combat.gls.js
M	GLSMAC_data/default/game/event/despawn_unit.gls.js
M	GLSMAC_data/default/game/event/move_unit.gls.js
M	GLSMAC_data/default/game/event/probe_operations.gls.js
M	GLSMAC_data/default/game/events.gls.js
M	GLSMAC_data/default/game/facilities.gls.js
M	GLSMAC_data/default/game/game.gls.js
A	GLSMAC_data/default/game/patrol.gls.js
A	GLSMAC_data/default/game/probe_defense.gls.js
M	GLSMAC_data/default/game/probe_operations.gls.js
A	GLSMAC_data/default/game/probe_patrol.gls.js
M	GLSMAC_data/default/game/probe_rules.gls.js
A	GLSMAC_data/default/game/probe_subversion.gls.js
M	GLSMAC_data/default/game/terraforming_automation.gls.js
M	GLSMAC_data/default/game/unit_rules.gls.js
M	GLSMAC_data/default/game/workshop.gls.js
M	GLSMAC_data/default/game/world/default.gls.js
A	GLSMAC_data/default/sounds/amphibious.wav
A	GLSMAC_data/default/sounds/artillery.wav
A	GLSMAC_data/default/sounds/conventional.wav
M	GLSMAC_data/default/ui/parts/game/map_shortcuts.gls.js
A	GLSMAC_data/default/ui/parts/game/menu/combat_orders.gls.js
M	GLSMAC_data/default/ui/parts/game/menu/menu.gls.js
M	GLSMAC_data/default/ui/parts/game/menu/presentation.gls.js
A	GLSMAC_data/default/ui/parts/game/popup/combat_report.gls.js
M	GLSMAC_data/default/ui/parts/game/popup/popup.gls.js
M	GLSMAC_data/default/ui/parts/game/popup/probe_operations.gls.js
M	GLSMAC_data/default/ui/parts/game/popup/research_voice.gls.js
M	GLSMAC_data/default/ui/parts/game/workshop/preferences.gls.js
M	GLSMAC_data/default/units/animations.gls.js
M	GLSMAC_data/default/units/defs.gls.js
M	GLSMAC_data/tests/gameplay_events.gls.js
A	GLSMAC_data/tests/wave5_combat.gls.js
A	GLSMAC_data/tests/wave5_patrol.gls.js
A	GLSMAC_data/tests/wave5_probe.gls.js
A	scripts/game/combat.ts
A	scripts/game/espionage.ts
M	scripts/game/workshop-abilities.ts
M	src/GLSMAC.cpp
M	src/game/FrontendRequest.h
M	src/game/backend/CMakeLists.txt
M	src/game/backend/Game.cpp
M	src/game/backend/Game.h
M	src/game/backend/TileTarget.cpp
M	src/game/backend/TileTarget.h
M	src/game/backend/Types.h
M	src/game/backend/animation/AnimationManager.cpp
M	src/game/backend/animation/AnimationSequence.cpp
M	src/game/backend/animation/AnimationSequence.h
A	src/game/backend/combat/Capital.cpp
A	src/game/backend/combat/Casualty.cpp
A	src/game/backend/espionage/Sabotage.cpp
A	src/game/backend/espionage/Subversion.cpp
M	src/game/backend/social/ProbeReturn.cpp
M	src/game/backend/unit/Def.cpp
M	src/game/backend/unit/Def.h
M	src/game/backend/unit/Unit.cpp
M	src/game/backend/unit/Unit.h
M	src/game/backend/unit/UnitManager.cpp
M	src/game/frontend/Animation.cpp
M	src/game/frontend/Game.cpp
M	src/game/frontend/Game.h
M	src/gse/tests/mocks/Test.cpp
M	src/scene/actor/Sound.cpp
M	src/scene/actor/Sound.h
M	src/ui/dom/Sound.cpp
M	tools/behavior-tests/catalog.json
A	tools/behavior-tests/combat/replay_encounters.py
A	tools/behavior-tests/combat/replay_strengths.py
A	tools/behavior-tests/combat/wave5-verification.md
M	tools/behavior-tests/lanes.json
A	tools/scripts/combat-espionage.test.mjs
```
