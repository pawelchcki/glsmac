# Wave 6 diplomacy and Council candidate

This report covers the GLSMAC candidate built from base `d8adb040e7223de994f5c2168752e831fc7363ee` on `feat/traced-w06-diplomacy-council`. The two independent replay drivers read the frozen case inputs and observations. Their pass counts refer to the specific projections below. The GSE regression lane and application-only checks have separate totals.

## Player-facing behavior

- Moving into contact can open an incoming transmission. Players can decline, exchange technology or maps, buy another faction's frequency, make a Treaty, or return to the map. The drawer handles repeat visits and displays the current relationship and vote weight. The incoming Officer offers the main viewscreen, Close the Channel and a faction leader profile. Technology offers provide a Datalinks view using the live technology definitions. Both informational views preserve the pending choice.
- Further business includes gifts of credits, technologies, transferable units and bases, loan offers, protests about troops, threats, joint-attack agreements, Call Off Vendetta and Battle Plans. Confirmation changes the live treasuries, ownership, technology table, unit positions and knowledge masks. Battle Plans can defer without issuing an attack order.
- A player can propose or dissolve a Pact, cancel a Treaty, declare Vendetta, offer a truce or surrender. Dissolution repatriates eligible units of each partner. Battle against a treaty partner breaks the agreement and changes the victim's disposition. Pact partners can share stacks and coastal ports, use allied sensors, bases and airbases for support, and inspect allied units and production. Treaty and Pact commerce accrues to real base income. Infiltration opens the intelligence report.
- The editor stages directed status, personality and strategy changes. Commlink and treaty status are reciprocal in the observed editor path. Sunspots interrupt new contacts, Commlink and Council calls through the last configured year. The editor can record atrocity grievances. With the Charter in force a grievance suppresses commerce between the two factions and affects goodwill.
- The Council uses the active roster, contacts, current date, technology, live base populations and applicable voting bonuses. It supports human ballots, computer votes, Governor elections, an incoming Yang election, vetoes, Supreme Leader victory, Repeal/Reinstate U.N. Charter, Global Trade Pact, Salvage Unity Fusion Core, Launch Solar Shade and Melt Polar Caps. Results remain observable until acknowledgment. The award changes each seated treasury by 500. Climate effects update terrain. Calling rights and proposal cooldowns survive later turns.
- Pending diplomatic events have revision checks and rollback receipts. The network world snapshot carries persistent state and active conversations/ballots. Test-only fixture controls supply declared opening conditions, advance the calendar in elapsed-time tests, and read state back from a running game.

## Evidence and limits

| Coverage | What the comparison measures |
| --- | --- |
| Directed flag helpers | Set, clear, masked queries, repeat writes and the 50-turn counter across the seven-by-eight matrix, including the native-life column. |
| First contact and subsequent negotiation | Accepted and refused calls, frequency sale, barter, demands, expense/counterbarter replies, map exchange and both Treaty replies. The state replay compares the recorded fields, energy and owned technologies for all seven factions where available. |
| Gifts, loans, threats, Pact and Vendetta | Transfers and cancellation/retention stages, joint attack, Call Off Vendetta and conditional withdrawal. The loan case verifies the offered 83 credits, stated 2-credit/100-year schedule and immediate 11/250 to 94/167 balances. Scheduled debt collection remains unimplemented. |
| Battle Plans and capital guard | Bilateral known tile masks, traded maps and guarded units through MY2102. In the 1,600-tile fixture the two allies each go from 21 to 42 known tiles on confirmation. The native counter drops from 50 to 49. In the separate capital guard cases the Hive's wartime Scout holds and its queue retains Scout Patrol. At peace it moves east and the queue switches to Colony Pod. |
| Classic editor and Hive dialogs | Actual chooser, partner, labels, checkboxes, Cancel, reverse readback and six contact rows through the control harness. Hive acceptance and refusal use the controls, including Treaty refusal highlight without commitment. Where recorded the driver compares the rendered roles, row count, selected row, open/closed state and directed words. |
| Council | All seven seats, ballots and weights, per-motion tallies, candidate/winner, cooldowns, contact introductions, treasury awards and agenda changes where observed. Policy motions count factions. Elections use weight. Against seven opposing votes 17 fails, while 18, 20, 21 and 22 pass. The candidate uses integer-truncated three quarters. The traces establish the listed outcomes for this electorate only. |

The physical census compares 248 checkpoints for all seven factions. It checks 1,736 base owners/locations, 1,736 populations, 1,736 unit owners and 1,722 in-scope unit locations. Fourteen additional MY2102 unit locations differ. Each cell below gives the doubled map coordinates (x, y). The diplomacy fixture models the Spartan opening unit as a Scout Patrol; the original has a Scout Rover.

| Faction | Recorded MY2102 | Candidate MY2102 | Affected cases |
| --- | --- | --- | --- |
| University | (14, 8) | (12, 8) | Both capital guard variants |
| Morganites | (39, 53) | (37, 53) | Battle Plans and both capital guard variants |
| Spartans | (35, 19) | (32, 20) | Battle Plans and both capital guard variants |
| Believers | (11, 13) | (9, 13) | Battle Plans and both capital guard variants |
| Peacekeepers | (16, 60) | (14, 60) | Battle Plans and both capital guard variants |

Cold title load, the saved Show Base Names preference and the 17 compact-restart checkpoints remain unsupported. The title still calls its unimplemented-action handler. The existing offline file writer saves terrain. The network download lacks a full offline roster, treasury, RNG, preference and turn-completion envelope. Its receiver calls turn advancement and runs unit/base callbacks. A local resume operation must restore those values without running opening or turn effects. No downloadable original game or private reference files are used by the replays.

Original pixel bounds, portrait artwork, layered windows, exact focus outside the tested controls, animation, sound and music timing remain unverified. The candidate tracks shared tile masks. Private per-base intelligence bytes, an end-to-end rendered fog comparison, the five listed factions' exact movement, remaining opponent AI/research choices and complete physical world equality after a round are outside these comparison totals. Multiplayer transport and host rejoin were not exercised end to end.

Faction reaction outside the captured Hive conversations, protest replies, repeat-call operations, broader surrender effects and the value of other loans are application policies. Supported gifts exclude workers with active support/work commitments and bases maintaining a worker home. The current base economy uses population-ranked trading partners. Direct unit/basing cooperation does not implement a general empire-wide mineral-support model. Perpetration and international penalties for every atrocity weapon, timed sanctions, general AI personality/strategy behavior, natural Sunspot generation, and all-player strategic movement remain open.

The Empath Guild vote bonus is applied when a base has the facility. The current production catalog does not implement general Secret Project construction. The host currently enables diplomatic victory; other scenario victory settings remain open. Climate changes use one 50-unit contour per acknowledgment and retain occupied shore tiles in their current class. The observed direction of the motions does not establish that magnitude or inundation timing. The date/population fixtures in the Council elapsed-year cases isolate calling eligibility from economic simulation.

The frozen UI/gameplay recordings identify Wine 11.20, the GOG Alien Crossfire 2.0 executable hash `01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf` and the classic editor executable hash `0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01`. These identities come from the recorded JSON metadata.

## Reproduction

Run in this worktree with Emscripten 4.0.22 (commit `0f3d2e62bccf8e14497ff19e05a1202c51eb0c65`), CMake 4.2.3, Node 24.10.0 and Python 3.14.3.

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
python3 tools/behavior-tests/diplomacy/replay.py --runtime build/wasm/bin/GLSMAC.js
python3 tools/behavior-tests/ui/council_candidate.py --wasm build/wasm/bin/GLSMAC.js
python3 tools/behavior-tests/lanes.py --lane hot --kind regression --jobs 2 --runtime build/wasm/bin/GLSMAC.js --report /tmp/w06-release-hot.json
git diff --check
```

| Delivered artifact | SHA-256 |
| --- | --- |
| GLSMAC.js | `537ed8eaaa5040df5acdda0eac4dae9f9227145bc713cf5aa3e63d2cd361c1e0` |
| GLSMAC.wasm | `aebbb9faea448f9b5ca488bacf865e1e7b06e773289c0a06160e403ad4279ad1` |
| scripts/manifest.json | `98902ef7ca1f9e81b66add1435bcf739584fcba5bb4e6f4a1954f173f65f23ec` |


## Verified results

| Check | Result |
| --- | --- |
| WASM compilation and staged standard scripts | GLSMAC built successfully; 18 TypeScript modules staged |
| TypeScript typecheck, lint and format | All three passed |
| Node script-tool tests | 10 passed, 0 failed |
| Original diplomacy and editor replays | 35 cases, 317 projected checkpoints |
| Original Council replays | 18 cases, 124 projected checkpoints, 772 comparisons |
| Final focused native-backed GSE checks | Diplomacy 5 scenarios/94 assertions; Council 5/41; Commlink controls 3/28; integrated Commlink controls 2/14 |
| Additional Datalinks round trip | 1 scenario, 6 assertions |
| Hot regression lane including corrected fixture reruns | 84 of 84 distinct suites passed, 812 scenarios and 6,710 assertions |

## Additional verification commands

The following focused invocations were used during integration. The catalogued GSE suites automatically count named scenarios and native assertions. Generated observation replays use isolated temporary scripts. Each generated route drives production events and reads the actual result.

```sh
node tools/scripts/snapshot.mjs "$PWD" > /dev/null
python3 tools/behavior-tests/diplomacy/replay.py --validate-only
python3 tools/behavior-tests/diplomacy/replay.py --runtime build/wasm/bin/GLSMAC.js --case editors
python3 tools/behavior-tests/diplomacy/replay.py --runtime build/wasm/bin/GLSMAC.js --case locations
python3 tools/behavior-tests/fast.py --runtime build/wasm/bin/GLSMAC.js --suite diplomacy-native --suite commlink-controls --suite commlink-runtime-controls --suite council-policy --suite terraforming-support --jobs 2 --timeout 150 --report /tmp/w06-final-focused.json
python3 tools/behavior-tests/fast.py --runtime build/wasm/bin/GLSMAC.js --suite diplomacy-native --jobs 1 --timeout 120 --report /tmp/w06-pact.json
python3 -m py_compile tools/behavior-tests/diplomacy/replay.py tools/behavior-tests/diplomacy/editor_replay.py tools/behavior-tests/ui/council_candidate.py
```

Additional diagnostic GSE runs on intermediate builds used the commands below.

```sh
python3 tools/behavior-tests/fast.py --runtime build/wasm/bin/GLSMAC.js --suite council-policy --jobs 1 --timeout 90 --report /tmp/w06-council-policy.json
python3 tools/behavior-tests/fast.py --runtime build/wasm/bin/GLSMAC.js --suite council-policy --jobs 1 --timeout 120 --report /tmp/w06-final-council-policy.json
python3 tools/behavior-tests/fast.py --runtime build/wasm/bin/GLSMAC.js --suite commlink-controls --suite commlink-runtime-controls --suite council-policy --suite diplomacy-native --jobs 2 --timeout 120 --report /tmp/w06-delivery-focused.json
```

| Diagnostic run | Suites passed/total | Scenarios and assertions in passing suites |
| --- | --- | --- |
| Early Council application checks | 1/1 | 3 scenarios, 21 assertions |
| Expanded Council application checks | 1/1 | 4 scenarios, 32 assertions |
| Integration check before fixture and registration fixes | 1/4 | 5 scenarios, 41 assertions |
| Five-suite check before Pact fixture correction | 4/5 | 13 scenarios, 87 assertions |
| Pact rerun | 1/1 | 5 scenarios, 94 assertions |
| Commlink and integrated control rerun | 2/2 | 5 scenarios, 42 assertions |

Early build attempts found incomplete Map declarations, an invalid write to a wrapper property, missing macro locals in native bindings, and missing terrain API declarations. All were corrected before the successful build. An incremental diagnostic build also used `cmake --build build/wasm --target GLSMAC -j6 -- -k`. Earlier TypeScript checks identified lint and formatting errors in the new Council policy. The final type, lint and format checks exited successfully. The Node test runner passed 10 of 10 tests.

The initial unrestricted `fast.py --runtime build/wasm/bin/GLSMAC.js` attempts encountered a stale script package, a base-screen mock lacking the new commerce API, and 30-second worker timeouts. The compatibility fix and staged package resolved the first two issues. A diagnostic `--jobs 2 --timeout 360` invocation exceeded the runner's 300-second ceiling. A subsequent `--jobs 2 --timeout 300` run detected a concurrent relink and was retired. A preliminary hot-lane snapshot was superseded after its focused counterpart found duplicate behavior summaries. Final verification uses the stable binary with a 300-second timeout per suite.

A missing GSE temporary for a native array, a one-direction-only Pact withdrawal and a test fixture that attempted to place a Scout on an occupied tile were found in focused tests. The final Pact case issues real movement into the partner's occupied capital and checks that the same order fails before the Pact. The original source cases and observations remained immutable.

A subsequent hot-lane run found that a naval worker could trigger first contact at an uninhabited newly allocated base, leaving its turn pending. Discovery now requires a foreign unit or a populated base. The dedicated naval-worker regression then passed both scenarios and all 136 assertions. An isolated GSE worker also exercised entry into and return from Datalinks at two different offer stages, passing all six assertions.

```sh
python3 tools/behavior-tests/fast.py --runtime build/wasm/bin/GLSMAC.js --suite sea-worker-home-port --jobs 1 --timeout 200 --report /tmp/w06-empty-outpost.json
python3 tools/behavior-tests/fast.py --runtime build/wasm/bin/GLSMAC.js --suite commlink-runtime-controls --suite commlink-controls --jobs 2 --timeout 120 --report /tmp/w06-profile-controls.json
python3 tools/behavior-tests/lanes.py --lane hot --kind regression --validate-only --report /tmp/w06-hot-catalog.json
```

The first full hot run passed 74 of 84 suites, comprising 742 scenarios and 5,915 assertions. The lane's original 120-second automation worker timed out on the shared host. A dedicated rerun completed all 13 scenarios and 161 assertions. The lane also exposed a UI startup dependency in standalone disband, recycling, menu and modal callers. The game UI now mounts Commlink when both live subsystems are available. The first focused retest of these callers passed 10 scenarios and 375 assertions.

```sh
python3 tools/behavior-tests/fast.py --runtime build/wasm/bin/GLSMAC.js --suite terraform-automation --jobs 1 --timeout 300 --report /tmp/w06-automation-retry.json
python3 tools/behavior-tests/fast.py --runtime build/wasm/bin/GLSMAC.js --suite unit-menu-rows --suite unit-disband-shortcut-controls --jobs 2 --timeout 180 --report /tmp/w06-standalone-controls.json
python3 tools/behavior-tests/fast.py --lane hot --runtime build/wasm/bin/GLSMAC.js --jobs 2 --timeout 300 --report /tmp/w06-verified-hot.json
```

On randomized terrain, the road-route fixture could choose a vacant path next to an occupied Hive capital. A genuine incoming Commlink then interrupted its unattended turn advance. The failing run had the Hive at (6, 8) and the Gaian worker at (8, 10). The route fixture now checks the neighboring tiles along the entire corridor while choosing its inputs. It moves no opponents, retains the ordinary first-contact behavior and keeps the original routing assertions.

```sh
python3 tools/behavior-tests/fast.py --runtime build/wasm/bin/GLSMAC.js --suite normal-worker-routes --suite normal-worker-tubes --jobs 2 --timeout 300 --report /tmp/w06-isolated-routes.json
```

The full 300-second hot run passed 83 of 84 suites, with 811 scenarios and 6,581 assertions in passing suites. The single failing suite was `normal-worker-routes`. After the corridor fixture change, both of its consumers passed on the same WASM binary. The road test passed 129 assertions and the tube test passed 50. Combining the latest result for each suite gives 84 passed, 0 outstanding failures, 812 scenarios and 6,710 assertions. The 50 tube assertions count once. These numbers combine the full run and the two-suite rerun.

Recorded explanations and fixture boundaries are in the [loan contract](../state_trace/ai-hive-energy-loan-contract.md), [capital guard contract](../state_trace/ai-hive-capital-guard-contract.md), [Battle Plans contract](../state_trace/ai-hive-battle-plans-contract.md), [Treaty UI contract](../ui/hive-treaty-acceptance.md), [Charter contract](../ui/planetary-charter-vote.md), [Supreme Leader boundary](../ui/planetary-supreme-leader-boundary.md) and [compact restart contract](../ui/crossfire-compact-save-restart.md).

## Changed files

The following paths are relative to the repository root. The recorded observations and case files keep their original bytes.

### Authoritative backend and frontend bridge

- `src/game/backend/CMakeLists.txt` (modified)
- `src/game/backend/Game.cpp` (modified)
- `src/game/backend/Game.h` (modified)
- `src/game/backend/base/BaseManager.cpp` (modified)
- `src/game/backend/base/BaseManager.h` (modified)
- `src/game/backend/map/tile/TerrainMutation.cpp` (modified)
- `src/game/backend/map/tile/TileManager.h` (modified)
- `src/game/backend/unit/Unit.cpp` (modified)
- `src/game/backend/unit/Unit.h` (modified)
- `src/game/backend/unit/UnitManager.cpp` (modified)
- `src/game/backend/unit/UnitManager.h` (modified)
- `src/game/frontend/base/BaseManager.cpp` (modified)
- `src/game/backend/council/Bindings.cpp` (added)
- `src/game/backend/council/CMakeLists.txt` (added)
- `src/game/backend/council/Climate.cpp` (added)
- `src/game/backend/council/Council.cpp` (added)
- `src/game/backend/council/Council.h` (added)
- `src/game/backend/diplomacy/Bindings.cpp` (added)
- `src/game/backend/diplomacy/CMakeLists.txt` (added)
- `src/game/backend/diplomacy/Cooperation.cpp` (added)
- `src/game/backend/diplomacy/Cooperation.h` (added)
- `src/game/backend/diplomacy/Knowledge.cpp` (added)
- `src/game/backend/diplomacy/Serialization.cpp` (added)
- `src/game/backend/diplomacy/State.cpp` (added)
- `src/game/backend/diplomacy/State.h` (added)
- `src/game/backend/diplomacy/World.cpp` (added)
- `src/game/backend/diplomacy/World.h` (added)

### Native fixture

- `src/gse/tests/mocks/ProductionFixture.cpp` (modified)

### Policies, wire contract and TypeScript checks

- `scripts/contracts/diplomacy.schema.json` (added)
- `scripts/game/council.ts` (added)
- `scripts/game/diplomacy.ts` (added)
- `scripts/tests/council.ts` (added)
- `scripts/tests/diplomacy.ts` (added)

### Event handlers, game rules and controls

- `GLSMAC_data/default/game/bases.gls.js` (modified)
- `GLSMAC_data/default/game/computer_production.gls.js` (modified)
- `GLSMAC_data/default/game/event/attack_unit.gls.js` (modified)
- `GLSMAC_data/default/game/event/complete_turn.gls.js` (modified)
- `GLSMAC_data/default/game/event/move_unit.gls.js` (modified)
- `GLSMAC_data/default/game/events.gls.js` (modified)
- `GLSMAC_data/default/game/terraforming_support.gls.js` (modified)
- `GLSMAC_data/default/ui/parts/game/bottom_bar/bottom_bar.gls.js` (modified)
- `GLSMAC_data/default/ui/parts/game/game.gls.js` (modified)
- `GLSMAC_data/default/ui/parts/game/menu/menu.gls.js` (modified)
- `GLSMAC_data/default/ui/parts/game/popup/base_screen.gls.js` (modified)
- `GLSMAC_data/default/ui/parts/game/popup/base_screen/economy.gls.js` (modified)
- `GLSMAC_data/default/ui/parts/game/popup/popup.gls.js` (modified)
- `GLSMAC_data/default/game/event/council_action.gls.js` (added)
- `GLSMAC_data/default/game/event/diplomacy_action.gls.js` (added)
- `GLSMAC_data/default/game/event/diplomacy_edit.gls.js` (added)
- `GLSMAC_data/default/game/pact.gls.js` (added)
- `GLSMAC_data/default/ui/parts/game/commlink.gls.js` (added)
- `GLSMAC_data/default/ui/parts/game/council_dialog.gls.js` (added)
- `GLSMAC_data/default/ui/parts/game/diplomacy_editor.gls.js` (added)
- `GLSMAC_data/default/ui/parts/game/diplomacy_text.gls.js` (added)
- `GLSMAC_data/default/ui/parts/game/popup/commlink.gls.js` (added)

### GSE application and fixture scripts

- `GLSMAC_data/tests/_council_fixture.gls.js` (added)
- `GLSMAC_data/tests/_diplomacy_editor_replay.gls.js` (added)
- `GLSMAC_data/tests/_diplomacy_replay.gls.js` (added)
- `GLSMAC_data/tests/_normal_route_corridor.gls.js` (modified)
- `GLSMAC_data/tests/commlink_controls.gls.js` (added)
- `GLSMAC_data/tests/commlink_runtime_controls.gls.js` (added)
- `GLSMAC_data/tests/council_policy.gls.js` (added)
- `GLSMAC_data/tests/diplomacy_native.gls.js` (added)

### Replay drivers, catalogs and report

- `tools/behavior-tests/catalog.json` (modified)
- `tools/behavior-tests/lanes.json` (modified)
- `tools/behavior-tests/diplomacy/editor_replay.py` (added)
- `tools/behavior-tests/diplomacy/replay.py` (added)
- `tools/behavior-tests/diplomacy/wave-6-candidate.md` (added)
- `tools/behavior-tests/ui/council_candidate.py` (added)
