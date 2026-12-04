# Wave 11 candidate replay

The GOG Alien Crossfire 2.0 recordings and the two GOG Classic stock Explore recordings supply 14 cases and 134 checkpoints. The drivers read the frozen JSON files and compare the fields below with a running GLSMAC WASM world. Each checkpoint count measures its stated projection. The capture diagnostics and the continuous campaign have additional measured differences.

| Recording | Cases | Checkpoints matched | Fields compared |
| --- | ---: | ---: | --- |
| ai-base-capture-elimination | 1 | 7/7 | Seven cities, living factions, installations, assimilation, dormant research, notice text, conquest payments, 12 ordered rival/Planet dispatches, six complete unit-position rosters and the transfer-entry inventory |
| ai-technology | 1 | 5/5 | 35 faction research ledgers, capital populations, production projects, mineral stocks, unit inventories and three committed University research states |
| ai-university-research-variant | 2 | 8/8 | Four checkpoints per diplomatic state, 56 faction research ledgers, populations, projects, mineral stocks, unit inventories, bilateral relations and six committed University states |
| classic-stock-pod-guide | 1 | 8/8 | 84 comparisons of active selection, unit HUD and native Pod position, repeated guide, dismissal controls, capital and campaign |
| classic-stock-pod-west | 1 | 5/5 | 64 comparisons of west movement and selection, nutrient guide, button and illustration bounds, spent orders, elevation, terrain, capital project and founding refusal |
| planetary-supreme-leader-below-threshold | 1 | 17/17 | 153 field groups across population edits, agenda, ballot and outcome |
| planetary-supreme-leader-boundary | 2 | 32/32 | Population 17 matches 15 checkpoints and 124 field groups. Population 18 matches 17 and 153 |
| planetary-supreme-leader-threshold | 1 | 17/17 | 153 field groups through the ballot, victory and memorial |
| planetary-supreme-leader-vote | 1 | 7/7 | 69 field groups across the Commlink, agenda, ballot and failed measure |
| social-energy-allocation | 1 | 13/13 | 128 field groups across live rates, locks, active arrows, bar widths and treasury |
| social-engineering-politics | 2 | 15/15 | Four checkpoints and 20 field groups for the unavailable choice. Eleven and 55 for the available choice |

## Fidelity boundaries

**Capture and research.** Capture runs during the invader's orders and consumes its movement. Both research selection and the capital guard consider living rivals when testing for an active war. The capture replay supplies the seven opening positions and the adjacent encounter. Troop positions match at all six comparable boundaries. The pre-transfer candidate hook observes the invader before its approach. At that boundary the replay compares roster identities and the payment across the transfer. Across all seven checkpoints, 24/49 absolute treasuries, 384/392 directed relationship words and 46/49 research ledgers agree. At MY2103 the Hive has two extra labs, and Morgan and Sparta choose different research targets. The committed University transitions are comparable in all three research runs. The recording also contains internal call timing that the candidate does not expose.

**Classic Explore.** The fixture assigns Sparta to its local player slot, starts the declared stock world and its Workshop, advances two ordinary turns, then drives the mounted controls and native selection cycle. It supplies food, population and minerals at the MY2113 production boundary on a synthetic surrounding map. The two observed treasury increments and the Pod production, project rollover, move and refusal run in the candidate. The explored square is recorded as Flat & Rainy at 502 m. The nearby nutrient bonus is placed one square south based on the icon's position in the two viewport observations. The recordings provide no native coordinate for that bonus. The HUD replay checks logical control bounds, three lines and the highlighted label. Font rasterization, map sprites, the diagonal guide connector, camera motion, full guide prose and audio remain outside the projection.

**Council and Social Engineering.** The Council fixture supplies contacts, technologies and the initial world. It invokes the native population edit and checks each increment. The replay covers mounted Commlink, ballot controls, weights, tallies, dismissal and observed endings. The social replay checks the mounted controls after the native policy event and its acknowledgment. The projections end at the last recorded control and exclude pixel rasterization and unrelated world actors.

## Earlier waves

**W04.** The farm-resource Pod trace matches all eight city/Pod checkpoints and 158 assertions. Sixteen produced Pod readbacks include their order, damage and movement spent. The Peacekeeper Pod reaches (12,64), (10,64), (8,64) in MY2112–2114. The integrated travel policy scores moisture, up to eight steps before the map boundary in a heading and a tie-break for the current heading. At y=64 there are only seven southward steps left on this map. West has eight and wins. This explains the candidate's choice. The recording establishes the route endpoints. The replay supplies the recorded production boundaries and approximates the surrounding terrain. The adjacent coastal Hive founding route also passes, with four checkpoints and 51 assertions.

**W06.** The two guard cases and the battle-plans case match 16/16 diplomatic checkpoints. Each of the 112 city owner/position samples, 112 populations and 112 unit owner/position samples matches. This includes all 14 MY2102 unit positions reported as different in Wave 6. The integrated land orders and the two-move Spartan Rover already account for them.

**W07 continuous campaign.** On the arid MY2109–2132 recording the 17 checkpoints contain 119 faction samples. Free Market makes a previously unproductive square worth working. The computer now reassigns the idle Doctor in its size-one capital and Morgan works the recorded northeast square at MY2109. The candidate measures both the number of workers and the worked-tile mask. Both match 110/119 rows, including all 17 Morgan rows. Stored nutrients match 112/119. All 119 populations, research targets and inventories of owned technologies match.

| Continuous measure | Wave 7 | Wave 11 | Remaining differences |
| --- | ---: | ---: | ---: |
| Active project | 114/119 | 114/119 | 5 |
| Stored minerals | 107/119 | 107/119 | 12 |
| Accumulated labs | 109/119 | 109/119 | 10 |
| Unit inventory by owner and prototype | 90/119 | 90/119 | 29 |

The five different projects belong to Morgan in MY2128–2132. Mineral-stock differences begin in MY2128 for Morgan, MY2129 for the Hive and MY2130 for the Peacekeepers. Lab differences begin in MY2127 for the Hive and MY2129 for the Peacekeepers.

Four starting Scouts disappear between MY2126 and MY2127 and the Believer Scout disappears the following year. The recording gives their endpoints without a combat, disband or upkeep event identifying the cause. The continuous run retains the Scouts and diverges on Morgan's reinforcement. The autonomous fixture has different absolute opening positions from the recording. Both late capitals keep their Doctors. The Hive Former plants the northern square on time. The Peacekeeper Former plants north in MY2120 and the recording shows an eastern worker in MY2129. Delaying reassignment until the upkeep after planting reproduced all 17 Hive mineral and nutrient stocks in a diagnostic run, but the Peacekeepers then used their northern forest in MY2121, eight years before the observed eastern assignment. That rule reduced overall agreement to 106/119 mineral stocks, 105/119 accumulated labs and 115/119 technology targets.

**W07 continuation with supplied inputs.** A separate replay reads the five losses and two worked-square changes from consecutive frozen states. Given those inputs, the ordinary production and garrison rules reproduce the second Morgan Sentinel in MY2130 and the switch to Recycling Tanks. All 42 subsequent owner inventories and all six Morgan project/stock pairs match. The six Morgan samples also agree on the capital or field location and the order for each Sentinel. Across the two capitals, seven subsequent observations each match for stored food, minerals, worked mask and annual lab gain. The forest timing, loss causes, absolute lab totals and cross-owner native home slots remain outside this result.

## Reproduction

The source baseline is `561870b2`. Verification used Emscripten 4.0.22, Node v24.10.0 and Python 3.14.3. The compiled GLSMAC.js SHA-256 is `1cacaad2a63e435f9fdba3978f4bac69017dd161e12b7a1aabb819ee5a124be6`. The GLSMAC.wasm SHA-256 is `a25b3d20198ade3855876ff91a5095a8564843c3fbcacf97e993b390d0eeeaee`.

The two new catalog suites and three adjacent suites passed 28/28 scenarios with 413 assertions using two workers. TypeScript type checking, lint and formatting passed. Node passed 111/111 tests. The staged TypeScript manifest SHA-256 is `ce2a316fd7304588ef057e75e0b49a37e032c3c64117cd3beda516b6a4d79cc8`.

Run from the repository root with the Emscripten runtime and staged TypeScript modules built. `fast.py` and the Python replays snapshot the current GSE sources.

```sh
runtime=build/wasm/bin/GLSMAC.js
bt=tools/behavior-tests
python3 "$bt/state_trace/ai_opening_variant_candidate.py" --runtime "$runtime"
python3 "$bt/ui/stock_pod_candidate.py" --runtime "$runtime"
python3 "$bt/ui/social_dialog_candidate.py" --runtime "$runtime"
python3 "$bt/ui/council_candidate.py" --wasm "$runtime" --suite supreme-leader-below-threshold --suite supreme-leader-boundary --suite supreme-leader-threshold --suite supreme-leader-vote
python3 "$bt/state_trace/rival_colony_replay.py" --runtime "$runtime"
python3 "$bt/diplomacy/replay.py" --runtime "$runtime" --case ai-hive-capital-guard
python3 "$bt/diplomacy/replay.py" --runtime "$runtime" --case ai-hive-battle-plans
python3 "$bt/state_trace/ai_economy_candidate.py" --runtime "$runtime"
python3 "$bt/state_trace/ai_world_round_candidate.py" --runtime "$runtime"
python3 "$bt/state_trace/ai_late_economy_candidate.py" --runtime "$runtime"
python3 "$bt/fast.py" --runtime "$runtime" --suite stock-colony-guides --suite ai-opening-variants --suite ai-opening-economy --suite base-facilities-conquest --suite social-model-catalog --jobs 2
npm run scripts:types
npm run scripts:lint
npm run scripts:format
npm run scripts:test
```

## Files changed

The wave changes 42 files.

| Directory | Files |
| --- | --- |
| `GLSMAC_data/default/game` | `bases.gls.js`, `computer_land_orders.gls.js`, `computer_workforce.gls.js` |
| `GLSMAC_data/default/game/event` | `edit_scenario.gls.js`, `process_base_growth.gls.js` |
| `GLSMAC_data/default/ui/parts/game/bottom_bar` | `bottom_bar.gls.js`, `object_preview.gls.js`, `tile_preview.gls.js`, `unit_stats.gls.js` |
| `GLSMAC_data/default/ui/parts/game` | `colony_guide.gls.js`, `commlink.gls.js`, `council_dialog.gls.js` |
| `GLSMAC_data/default/ui/parts/game/menu` | `planet_editor.gls.js` |
| `GLSMAC_data/default/ui/parts/game/popup` | `social_engineering.gls.js` |
| `GLSMAC_data/tests` | `_ai_capture_elimination.gls.js`, `_ai_economy_ledger.gls.js`, `_supreme_leader_fixture.gls.js`, `ai_opening_variants.gls.js`, `stock_colony_guides.gls.js` |
| `scripts/ui` | `colony-guide.ts` |
| `src/game/backend` | `Game.cpp` |
| `src/game/backend/ai` | `Research.cpp` |
| `src/game/backend/base` | `Base.h`, `Capture.cpp` |
| `src/game/backend/editor` | `ScenarioTerrain.h` |
| `src/game/backend/map` | `Map.cpp` |
| `src/game/backend/turn` | `FactionRound.cpp` |
| `src/gse/tests/mocks` | `ProductionFixture.cpp` |
| `tools/behavior-tests` | `catalog.json`, `lanes.json` |
| `tools/behavior-tests/diplomacy` | `replay.py` |
| `tools/behavior-tests/state_trace` | `_ai_late_economy_replay.gls.js`, `_rival_colony_replay.gls.js`, `ai_economy_candidate.py`, `ai_late_economy_candidate.py`, `ai_opening_variant_candidate.py`, `rival_colony_replay.py`, `wave-11-candidate.md` |
| `tools/behavior-tests/ui` | `_social_dialog_replay.gls.js`, `council_candidate.py`, `social_dialog_candidate.py`, `stock_pod_candidate.py` |
