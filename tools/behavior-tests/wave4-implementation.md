# Wave 4 implementation and verification

This change connects Social Engineering, research, diplomacy, and planetary upkeep to the running game. The comparisons below use recorded observations as expectations. A comparison that starts from a recorded encounter or a declared frontier state tests the transition from that state. It does not cover the turns leading to the fixture.

## Social Engineering and diplomacy

- Sixteen models in four categories have eleven native rating slots. Talent is retained in state and the compact screen displays the ten original visible factors. Faction modifiers, technology prerequisites and aversions limit selection. The popup previews the draft, applies energy allocation immediately, restores the initial allocation on Cancel, and submits pending models on OK. Payment uses the player's treasury, and the next turn activates pending models.
- The original projections cover the Gaian Police State OK and Cancel branches and Morgan's Free Market selection and activation. Two compact UI replays click controls at their original coordinates. The separate model catalog suite exercises untraced models, faction modifiers, all 66 valid allocations, codec round trips and rollback. The observed Gaian switch is free. Morgan pays 24. Applying a 24-credit additive tariff in other paid situations is provisional.
- First encounters and the Commlink menu open a live research channel. The event path covers barter, gifts, expenses, reciprocal requests, technology for truce, treaty, Pact and a joint attack in return for research. The directed relationship words and per-player technology inventories change separately from the visible dialogue. A Pact upload follows acknowledgment and exchanges known map indices. The map query derives current sight from bases and units and retains uploaded and surveyed indices.
- Human Probe Teams can procure research and be lost after the acquisition. A computer team can download research from an exposed capital, return to its headquarters and gain morale. Replays compare the stage, grant timing, owners, unit position, morale and retirement. Other missions, AI valuation, portrait rendering, friction, patience and mid-dialog persistence require further work.

## Research and Datalinks

- Research state stores directed targets, blind priorities, labs, discoveries, ownership and turn accounting. Host processing awards starting and completed technologies, resolves ordinary science each turn, and can transfer a technology or exchange two technologies with rollback. The accepted local breakthrough opens a report and the next directed picker or blind priorities. The receiving-game replay preserves the human's eight credited labs through the blind choice and monument, selects the successor at the observed stage and clears the labs on return to the map. A browser with an available local speech voice can announce the result. The application narration is separate from original recorded voice performance.
- Six difficulty openings, three University completions, exchanges, and a Classic technology editor inventory are covered by bounded replays. The timing comparisons include live turn advancement. Several transfer and completion comparisons initialize research immediately before the recorded transition. They do not reconstruct the preceding strategic AI decisions. Campaign and AI cost estimates and untraced initial science curves are provisional. Deterministic target selection does not establish original random scoring.
- The Datalinks query indexes installed rule rows, models, effects, technologies and factions. The mounted viewer opens all sixteen categories, navigates prerequisites and dependents, scrolls and returns through article history. Four identified Basic and Advanced Concepts articles are supplied. Full stock article text, emblems, glyph positions and the entire concept library remain unverified. Laboratory tabs and the Score report can open contextual articles. The Score comparison covers the original two modal transitions at MY2121, independently of the Economic Victory countdown.
- The Classic editor selects factions, scrolls the technology inventory, toggles ownership and returns through its breakthrough report. Its replay isolates the Applied Physics and Centauri Ecology inventory. Workshop design and equipment fidelity stays outside that result.
- The incoming channel opens an intelligence profile built from the live faction's energy, current social choices, relationships, owned technology and bases. The Dogpile projection uses a synthetic inventory of the recorded size to compare the two lists' selection, focus, clipping and scroll positions, including the final one-row page. It does not load the Dogpile scenario.

## Ecology and exploration

- The eco-damage policy consumes mineral production, terrain improvements, technology pressure, Planet, facilities and faction clean minerals. Seven-player upkeep supports fungal blooms, the Fungal Tower and Mind Worm outbreak and subsequent neutral movement. Editor technology ranking and an ecology-only provisional factor for earned discoveries can produce positive pressure.
- A saved climate schedule advances once each year. Change of sea level updates coastal elevation, flooding and emergence. Flooding removes submerged land improvements. The recorded city responses include loss below the survival threshold, survival under a Pressure Dome, and emergency survival at population six. Original captures establish the scheduled changes. Warming trigger thresholds and extrapolation beyond those captures are application rules.
- Sunspots block Commlink and Pact upload until the counter expires. The annual flare chance and duration in ordinary games are provisional. Dedicated fixtures test countdown, blocking, restoration and host rollback.
- Classic coastal editing and seeded New Sargasso placement use the map's terrain mutation path. Candidate comparisons check the surrounding contours and fungus flags for the traced seed. Custom map names are separate from physical terrain features and use the terrain snapshot codec.
- A Monolith offers repair or one morale promotion per unit. A Unity Pod offers a one-shot encounter. The host resolves eligible research, energy or map-survey rewards and the event can undo the award together with the terrain mutation. The reward weights, energy denominations and survey radius are application rules. Installed-frame colony landing and opening-guide captures concern a different kind of pod.

## Remaining end-to-end coverage

The comparisons do not run the full Dogpile local or Play-by-Email game, load its saved turn, establish the entire seeded AI roster, or reproduce its campaign objectives. The stock Explore & Expand guide, exact rendered Planetfall frame locations, stock scenario Workshop, Economic Victory, original speech waveform and artwork of the Monument gallery also lack complete candidate replays in this change. Existing opening, Workshop, unit orders and terraforming suites remain independent regression checks. Passing them cannot establish agreement for those original captures.

## Scope of the named contracts

| Recorded contract or family | Candidate boundary |
|---|---|
| social-engineering-politics, social-politics-activation, ai-morgan-free-market | Human draft and commit, cancel, changes in the ranked factors, AI pending policy, payment and activation. |
| classic-social-viewport, crossfire-social-viewport, social-energy-allocation | Compact controls, arrow and lock behavior and live allocation. |
| classic-social-locations, social-engineering-widget-tree | Application model and participant codec exercised. Full 1024-pixel glyphs and save-dialog route remain open. |
| ai-technology, ai-research-completion, ai-university-physics-completion, ai-university-research-variant, ai-university-social-completion | Starting grants, available goals, turn accounting and bounded completion projections. Alternate original AI scoring and whole intervening AI campaign remain open. |
| early-science-variants, classic-scenario-technology | Live openings and part of the editor inventory. Full Workshop readback remains open. |
| ai-hive-gift-pact, ai-hive-joint-attack, first-contact-active-channel, first-contact-tech-expenses, first-contact-tech-for-truce | Terms, transfers, directed relationships, energy/science and where recorded tile knowledge across the negotiation. |
| ai-hive-probe-theft, probe-research-data | Mission, extraction and human loss or AI retreat. |
| ai-rival-founding, ai-rival-pods | Colony Pod production, population expenditure, travel and settlement are separate from personal research. The Hive founds the eighth base at (8,68) on MY2104. Three Peacekeeper endpoints diverge: candidate (14,66), (14,68), (14,70) versus recorded (12,64), (10,64), (8,64) in MY2112–14. They are excluded from the passing comparison. |
| datalinks-category-sweep, crossfire-datalinks-compact-sweep, crossfire-datalinks-viewport, datalinks-locations, datalinks-crossrefs, datalinks-widget-tree | Article navigation, category, capacity, history and selected controls. Drawing all article bodies or reproducing every registered widget remains open. |
| crossfire-report-navigation, score-datalinks | Laboratory and Score contextual help. The economic endgame and complete report tab set remain open. |
| ecology-compute, ecology-positive, ecology-bloom, ecology-outbreak, ecology-neutral-turn | Twelve mineral calculations, grants, fungus, wildlife birth, following turn, and bounded state for bystanders. |
| sea-level-fall, sea-level-turn, flooded-shore, flooded-city | Scheduled rise and fall, elevation and water status, submerged infrastructure and the recorded city/dome responses. |
| classic-coastal-elevation, classic-natural-landmark, landmark-locations | Seeded terrain edits, state after removal, named markers and receiving-map snapshots. Full campaign Save/Load UI remains open. |
| classic-hotseat-dogpile-believer, classic-hotseat-dogpile-intelligence | The incoming contact can open a live intelligence profile. The selection/scroll replay compares ordinal behavior. Full scenario/portrait and hostile reply remain open. |
| classic-hotseat-dogpile, classic-hotseat-dogpile-world, classic-hotseat-dogpile-seeded, classic-hotseat-dogpile-round, classic-pbem-transfer | No complete candidate scenario or turn-file comparison. |
| classic-stock-pod-guide, classic-stock-pod-west, classic-stock-scenario-turn | Related production and founding mechanics have independent coverage. Scenario guide and stock scenario playback remain open. |
| pod-landing, seeded-pod-landing-locations, terraform-menu-work | Related existing regression suites cover controls. No new installed-frame or terrain menu pixel comparison. |
| technology-voice | Accepted grant starts a local browser announcement if Voice is enabled. Headless checks cover the request lifetime into the next goal. Original voice recording, physical PCM and the complete rendering are outside the comparison. |

## Source isolation

Candidate work used the clean contracts, recorded JSON and candidate sources. During Voice investigation one broad search placed its exclusions after the end-of-options marker and printed one line from the original Voice adapter. The line supplied no implementation or test logic. The Voice behavior and gate are based on the clean contract and its observation. No original executable, disassembly or asset directory was opened for this work. No case or original observation was edited.

## Reproduction

The implementation started from `d8adb040e722` on `feat/traced-w04-social-eco`. Tools used were Emscripten 4.0.22, CMake 4.2.3, Node 24.10.0 and Python 3.14.3. Commands below run from the worktree root.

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
python3 -m unittest discover -s tools/behavior-tests -p test_research_state.py
python3 -m unittest discover -s tools/behavior-tests -p test_lanes.py
python3 -m unittest discover -s tools/behavior-tests -p 'test_fast*.py'
```

The staged JavaScript SHA-256 was `9a1d1223bf407c9a58bb4368f12b590b3ec40db8cc0218102244486df44985df`. The WebAssembly SHA-256 was `cade80347704e9350fe67b1e6cc36e571a935f25efcd8fbaa65e9efeae914d7d`.

```sh
runtime=build/wasm/bin/GLSMAC.js
python3 tools/behavior-tests/state_trace/social_policy_replay.py --runtime "$runtime"
python3 tools/behavior-tests/social_compact_replay.py --runtime "$runtime"
python3 tools/behavior-tests/state_trace/probe_research_replay.py --runtime "$runtime"
python3 tools/behavior-tests/state_trace/research_channel_replay.py --runtime "$runtime"
python3 tools/behavior-tests/state_trace/pact_maps_replay.py --runtime "$runtime"
python3 tools/behavior-tests/state_trace/rival_colony_replay.py --runtime "$runtime"
python3 tools/behavior-tests/intelligence_replay.py --runtime "$runtime"
python3 tools/behavior-tests/replay_research_discovery.py --runtime "$runtime"
python3 tools/behavior-tests/planet_replay.py --runtime "$runtime"
python3 tools/behavior-tests/planet_replay.py --runtime "$runtime" --application
python3 tools/behavior-tests/fast.py --suite exploration-sites --timeout 120 --runtime "$runtime" --report /tmp/w04-sites-final2.json
python3 tools/behavior-tests/fast.py --suite social-model-catalog --runtime "$runtime" --report /tmp/w04-social-catalog.json
python3 tools/behavior-tests/fast.py --suite research-controls --jobs 1 --timeout 150 --runtime "$runtime" --report /tmp/w04-final-controls.json
python3 tools/behavior-tests/lanes.py --lane hot --kind regression --jobs 2 --runtime "$runtime" --report /tmp/w04-final-verification.json
git diff --cached --check
```

### Iteration results

- The first WASM link began before new CMake sources were registered. It failed with unresolved symbols. A subsequent development build included inconsistent native objects, detected by a WASM memory fault on the compact and policy replays. A diagnostic build used `-DCMAKE_EXE_LINKER_FLAGS=--profiling-funcs`. A missing include and later a private fixture constructor also failed during development. These were fixed, the profiling flag was cleared, and the complete configure, build and staging commands above succeeded.
- Type checking passed. Initial lint reported five non-null assertions. Formatting then identified the research cost module. Both were corrected. The four final npm commands passed, including all ten script toolchain tests.
- Early compact tests exposed a recursive popup comparison. Early exploration tests exposed a stale unit wrapper, a duplicate test summary and a GSE expression incompatible with index syntax. The corrected compact comparisons passed and the exploration suite passed two scenarios and nineteen assertions.
- The initial planet replay passed fifteen of sixteen projections. It detected a faction accumulator surviving into the following year. Later editor tests exposed an unsupported GSE string operation. The corrected planet replay passed nineteen recorded projections and 344 assertions. Three additional application scenarios passed thirteen assertions.
- Early intelligence and Voice tests exposed GSE object-literal and array access rules, single-character text splitting and a directed-picker test that tried to dismiss a mandatory selection. The final intelligence replay passed nineteen checkpoints and 73 assertions. The Voice-enabled research-controls suite passed fifteen scenarios and 97 assertions.
- Changes to reduced startup fixtures exposed incompatible direct indexing and a redundant reload of faction source data. The corrected production startup suite passed eleven scenarios and 74 assertions. Earlier research and contact runs also caught research report lifetime, pending acknowledgment, and Pact upload callback errors. The isolated Score fixture was reconciled with the Voice fixture. Final focused results are recorded below.
- Two earlier hot runs were stopped during integration to use rebuilt artifacts and revised script snapshots. Their partial counts are excluded from the release result. The inventory unit test initially found two discrepancies after two GSE suites were added. Its expected inventory was updated to 82 hot and 104 stable suites. Its final run passed all 18 tests.

- The first complete hot run passed 79 of 82 suites, 742 scenarios and 6,570 assertions, and exposed three further issues. Constructing unopened dialogs exhausted the 2 GiB WASM heap after repeated full UI sessions. Mounting six panels on demand restored the original six disband scenarios and 39 assertions. Multiple root shortcuts also violated the existing input-lifetime check. A shared keyboard dispatcher restored all eleven modal scenarios and 40 assertions. The terrain field inventory still expected fifteen named flags. The sixteenth is the requested New Sargasso feature. The assertion now checks all sixteen, its false default, and all thirteen improvements. Legacy fifteen-field terrain writes still preserve the feature bit. All 46 native terrain scenarios and 215 assertions passed. No original expectation or recording changed.

### Focused results

| Command family | Verified result |
|---|---|
| TypeScript static checks | Type checking, ESLint and Prettier passed. Script tests passed 10/10. |
| Native research state | 1/1 unittest passed. |
| Lane inventory and fast harness | 18/18 lane tests and 35/35 harness tests passed. |
| Social model catalog | 4 scenarios and 298 assertions. |
| Social policy original projections | 3 cases, 18 checkpoints and 200 assertions across seven players. |
| Compact social controls | Classic 12 checkpoints / 64 assertions and Crossfire 13 / 68. |
| Probe missions | 2 cases, 10 checkpoints and 70 assertions. |
| Research channel | 7 cases, 82 checkpoints and 2,895 assertions. |
| Standalone Pact upload | 2 original map checkpoints, undo and 30 assertions across seven factions. |
| Rival Colony Pods | 2 projections, 12 checkpoints and 174 assertions. Three Peacekeeper coordinate mismatches are logged independently. The prefix contains no occupied landing square or unique threat-based reason to choose west, and a blanket three-tile garrison exclusion contradicts a recorded University move. |
| Intelligence UI | 19 checkpoints and 73 assertions on synthetic inventories. |
| Research and Datalinks original projections | 22/22 bounded comparisons. These include six difficulty openings with 36 live checkpoints, editor inventory, full category sweeps, score context, three University completions, and the five-stage human blind report. |
| Research controls | 15 scenarios and 97 assertions, including Voice on/off. |
| Research startup compatibility | 11 scenarios and 74 assertions. |
| Planet original projections | 19 projections and 344 assertions. |
| Planet application behavior | 3 scenarios and 13 assertions. |
| Exploration sites | 2 scenarios and 19 assertions, including three distinct Pod awards. |

### Individual research and contact comparisons

```text
PASS probe-research-data (seven-player research)
PASS ai-hive-gift-pact (seven-player research)
PASS ai-hive-joint-attack (seven-player research)
PASS first-contact-active-channel (seven-player research)
PASS first-contact-tech-expenses (seven-player research)
PASS first-contact-tech-for-truce (seven-player research)
PASS ai-research-completion (ownership and post-award labs)
PASS ai-university-physics-completion (ownership and post-award labs)
PASS ai-university-social-completion (ownership and post-award labs)
PASS crossfire-datalinks-viewport (6 article, category, history and row capacity checkpoints)
PASS datalinks-crossrefs (8 article, category, history and row capacity checkpoints)
PASS crossfire-datalinks-compact-sweep (17 article, category, history and row capacity checkpoints)
PASS datalinks-category-sweep (17 article, category, history and row capacity checkpoints)
PASS hive-citizen-first-five-advances (six live science checkpoints)
PASS gaians-talent-first-five-advances (six live science checkpoints)
PASS gaians-specialist-first-five-advances (six live science checkpoints)
PASS gaians-librarian-first-five-advances (six live science checkpoints)
PASS gaians-thinker-first-five-advances (six live science checkpoints)
PASS gaians-transcend-first-five-advances (six live science checkpoints)
PASS classic-scenario-technology (eight mounted editor inventory checkpoints)
PASS score-datalinks (five score report, retained context and overlay checkpoints)
PASS ai-university-social-completion-human (five saved discovery, priorities, monument, gallery and map checkpoints)
PASS gaian-first-hive-call-accepts-technology-exchange: 8 channel checkpoints, 253 assertions
PASS gaian-incoming-hive-tech-expenses-expenses-then-gift: 10 channel checkpoints, 331 assertions
PASS gaian-incoming-hive-tech-expenses-counterbarter: 9 channel checkpoints, 299 assertions
PASS gaian-incoming-hive-tech-for-truce-pledge: 12 channel checkpoints, 389 assertions
PASS gaian-incoming-hive-tech-for-truce-reject: 11 channel checkpoints, 356 assertions
PASS gaian-original-hive-joint-attack-for-ecology: 13 channel checkpoints, 521 assertions
PASS gaian-original-hive-gift-pact-and-map-share: 19 channel checkpoints, 746 assertions
```

### Final hot regression results

All 82 suites passed on the staged native runtime and corrected GSE sources, with 805 scenarios and 6,864 assertions.

| Suite | Scenarios | Assertions |
|---|---:|---:|
| unit-stack-health | 2 | 31 |
| workshop-observation-native | 4 | 23 |
| unit-workshop | 12 | 42 |
| terraforming-cooperation-preview | 1 | 62 |
| aquifer-plan-reuse | 3 | 19 |
| terraforming-cooperation-observation | 1 | 532 |
| terraforming-cooperation-capacity | 1 | 11 |
| terraforming-cooperation-owners | 1 | 151 |
| terraforming-cooperation | 35 | 248 |
| script-stages | 3 | 23 |
| normal-worker-tubes | 1 | 50 |
| sea-worker-home-port | 2 | 136 |
| worker-order-cancellation | 23 | 73 |
| normal-worker-routes | 1 | 129 |
| mag-tube-movement | 4 | 39 |
| terraform-automation-lifecycle | 7 | 46 |
| worker-routes | 4 | 14 |
| terraforming-height | 21 | 75 |
| terraforming-support | 4 | 10 |
| terraform-automation | 13 | 161 |
| aquifer-capacity | 1 | 5 |
| aquifer-routing | 2 | 15 |
| terrain-geometry | 2 | 282 |
| terraforming-controls-all | 22 | 154 |
| terrain-journal-lifecycle | 10 | 84 |
| unit-automation-state | 30 | 75 |
| former-level | 7 | 21 |
| terraforming-primitives | 32 | 224 |
| energy-receipt-lifecycle | 10 | 235 |
| trace-float-transport | 3 | 31 |
| base-operations | 3 | 40 |
| base-operations-lifecycle | 3 | 53 |
| duplicate-faction-identity | 9 | 206 |
| base-operations-selection | 2 | 11 |
| state-trace-snapshot | 1 | 12 |
| exploration-sites | 2 | 19 |
| computer-production | 16 | 95 |
| social-model-catalog | 4 | 298 |
| research-cost-native | 4 | 68 |
| research-setup | 8 | 22 |
| research-science | 15 | 96 |
| research-native | 11 | 95 |
| research-controls | 15 | 97 |
| technology-sources | 16 | 55 |
| technology-startup | 11 | 74 |
| texture-filter | 5 | 42 |
| pod-landing-controls | 6 | 34 |
| interface-tour-controls | 5 | 75 |
| opening-native | 7 | 37 |
| opening-dialog | 4 | 14 |
| automatic-end-turn | 6 | 36 |
| unit-recycling-native | 17 | 83 |
| unit-disband-shortcut-controls | 6 | 23 |
| unit-disband-native | 8 | 60 |
| unit-recycling-controls | 6 | 25 |
| unit-disband-authority | 6 | 39 |
| unit-menu-orders | 7 | 74 |
| unit-menu-rows | 4 | 352 |
| unit-disband-controls | 7 | 47 |
| unit-menu-context-orders | 1 | 11 |
| ingame-menu | 10 | 65 |
| unit-menu-order-lifecycle | 8 | 17 |
| base-growth-worker-links | 12 | 93 |
| terraforming-rules | 11 | 48 |
| unit-work-state | 21 | 33 |
| former-work | 30 | 60 |
| land-resource-sources | 17 | 48 |
| startup-rule-sources | 25 | 75 |
| land-unit-production | 13 | 40 |
| terraforming-native | 46 | 215 |
| base-growth-regression | 5 | 18 |
| ui-interactions | 64 | 423 |
| game-modal-input | 11 | 40 |
| native-input-state | 9 | 64 |
| natural-first-city-lifecycle | 7 | 51 |
| startup-production | 3 | 16 |
| world-single-player-setup | 15 | 168 |
| startup-production-source-profiles | 4 | 56 |
| startup-production-profiles | 4 | 56 |
| startup-production-zero-credit | 2 | 18 |
| typescript-boundary | 9 | 41 |
| startup-production-epoch | 2 | 25 |

### File manifest

The following paths are relative to the repository root. `A` denotes a new file and `M` denotes a modified file.

```text
M	GLSMAC_data/default/factions.gls.js
M	GLSMAC_data/default/game/base_energy_allocation.gls.js
A	GLSMAC_data/default/game/computer_colony.gls.js
A	GLSMAC_data/default/game/datalinks.gls.js
A	GLSMAC_data/default/game/ecology.gls.js
A	GLSMAC_data/default/game/event/advance_research.gls.js
A	GLSMAC_data/default/game/event/advance_research_report.gls.js
M	GLSMAC_data/default/game/event/advance_turn.gls.js
M	GLSMAC_data/default/game/event/attack_unit.gls.js
M	GLSMAC_data/default/game/event/complete_turn.gls.js
A	GLSMAC_data/default/game/event/computer_colony_action.gls.js
A	GLSMAC_data/default/game/event/computer_social_policy.gls.js
A	GLSMAC_data/default/game/event/contact_research.gls.js
M	GLSMAC_data/default/game/event/despawn_unit.gls.js
A	GLSMAC_data/default/game/event/edit_planet_terrain.gls.js
A	GLSMAC_data/default/game/event/edit_technology.gls.js
A	GLSMAC_data/default/game/event/explore_site.gls.js
A	GLSMAC_data/default/game/event/grant_technology.gls.js
M	GLSMAC_data/default/game/event/move_unit.gls.js
A	GLSMAC_data/default/game/event/probe_operations.gls.js
A	GLSMAC_data/default/game/event/respond_to_ecology.gls.js
A	GLSMAC_data/default/game/event/schedule_climate.gls.js
A	GLSMAC_data/default/game/event/set_landmark.gls.js
A	GLSMAC_data/default/game/event/set_social_policy.gls.js
A	GLSMAC_data/default/game/event/share_pact_maps.gls.js
A	GLSMAC_data/default/game/event/transfer_research.gls.js
M	GLSMAC_data/default/game/events.gls.js
M	GLSMAC_data/default/game/facilities.gls.js
M	GLSMAC_data/default/game/faction_ratings.gls.js
M	GLSMAC_data/default/game/game.gls.js
A	GLSMAC_data/default/game/probe_operations.gls.js
A	GLSMAC_data/default/game/probe_rules.gls.js
M	GLSMAC_data/default/game/research.gls.js
A	GLSMAC_data/default/game/research_policy.gls.js
A	GLSMAC_data/default/game/social_engineering.gls.js
M	GLSMAC_data/default/game/unit_rules.gls.js
M	GLSMAC_data/default/game/world/default.gls.js
M	GLSMAC_data/default/ui/parts/game/bottom_bar/tile_preview.gls.js
M	GLSMAC_data/default/ui/parts/game/menu/menu.gls.js
A	GLSMAC_data/default/ui/parts/game/menu/planet_editor.gls.js
M	GLSMAC_data/default/ui/parts/game/menu/research_orders.gls.js
M	GLSMAC_data/default/ui/parts/game/popup/base_screen.gls.js
A	GLSMAC_data/default/ui/parts/game/popup/datalinks.gls.js
A	GLSMAC_data/default/ui/parts/game/popup/explore_site.gls.js
A	GLSMAC_data/default/ui/parts/game/popup/intelligence.gls.js
M	GLSMAC_data/default/ui/parts/game/popup/laboratories.gls.js
A	GLSMAC_data/default/ui/parts/game/popup/map_landmark.gls.js
A	GLSMAC_data/default/ui/parts/game/popup/planet_editor.gls.js
A	GLSMAC_data/default/ui/parts/game/popup/planet_notice.gls.js
M	GLSMAC_data/default/ui/parts/game/popup/popup.gls.js
A	GLSMAC_data/default/ui/parts/game/popup/probe_operations.gls.js
M	GLSMAC_data/default/ui/parts/game/popup/research.gls.js
A	GLSMAC_data/default/ui/parts/game/popup/research_breakthrough.gls.js
A	GLSMAC_data/default/ui/parts/game/popup/research_channel.gls.js
A	GLSMAC_data/default/ui/parts/game/popup/research_monument.gls.js
A	GLSMAC_data/default/ui/parts/game/popup/research_voice.gls.js
A	GLSMAC_data/default/ui/parts/game/popup/score.gls.js
A	GLSMAC_data/default/ui/parts/game/popup/social_engineering.gls.js
A	GLSMAC_data/default/ui/parts/game/popup/technology_editor.gls.js
M	GLSMAC_data/default/ui/parts/game/research.gls.js
A	GLSMAC_data/default/ui/parts/game/research_report.gls.js
A	GLSMAC_data/default/ui/parts/game/shortcuts.gls.js
M	GLSMAC_data/default/units/defs.gls.js
M	GLSMAC_data/tests/_natural_startup_mechanics.gls.js
A	GLSMAC_data/tests/_planet_replay.gls.js
M	GLSMAC_data/tests/_research_ui_fixture.gls.js
A	GLSMAC_data/tests/exploration_sites.gls.js
M	GLSMAC_data/tests/research_controls.gls.js
A	GLSMAC_data/tests/social_model_catalog.gls.js
M	GLSMAC_data/tests/terraforming_native.gls.js
A	scripts/contracts/ecology.schema.json
A	scripts/contracts/research-cost.schema.json
A	scripts/contracts/social-engineering.schema.json
A	scripts/game/ecology.ts
A	scripts/game/research-cost.ts
A	scripts/game/social-engineering.ts
M	src/GLSMAC.cpp
M	src/game/FrontendRequest.cpp
M	src/game/FrontendRequest.h
M	src/game/backend/CMakeLists.txt
M	src/game/backend/Game.cpp
M	src/game/backend/Game.h
M	src/game/backend/GameColony.cpp
M	src/game/backend/GameEnergy.cpp
M	src/game/backend/GameResearch.cpp
M	src/game/backend/GameUnitDisband.cpp
M	src/game/backend/Player.cpp
M	src/game/backend/Player.h
M	src/game/backend/base/Base.cpp
M	src/game/backend/base/BaseProduction.cpp
M	src/game/backend/base/FacilityDef.cpp
A	src/game/backend/ecology/Climate.cpp
A	src/game/backend/ecology/Climate.h
A	src/game/backend/ecology/Landmarks.h
A	src/game/backend/ecology/Monolith.cpp
M	src/game/backend/faction/Faction.cpp
M	src/game/backend/faction/Faction.h
M	src/game/backend/faction/FactionManager.cpp
M	src/game/backend/map/Map.cpp
M	src/game/backend/map/SMACMap.cpp
M	src/game/backend/map/tile/CMakeLists.txt
M	src/game/backend/map/tile/TerrainMutation.cpp
M	src/game/backend/map/tile/TileManager.cpp
M	src/game/backend/map/tile/TileManager.h
M	src/game/backend/map/tile/Tiles.cpp
M	src/game/backend/map/tile/Tiles.h
M	src/game/backend/map/tile/Types.h
M	src/game/backend/map/tile/VisualState.h
A	src/game/backend/social/CMakeLists.txt
A	src/game/backend/social/PlayerSocial.cpp
A	src/game/backend/social/Policy.cpp
A	src/game/backend/social/Policy.h
A	src/game/backend/social/ProbeReturn.cpp
A	src/game/backend/social/RelationshipBindings.cpp
A	src/game/backend/social/Relationships.cpp
A	src/game/backend/social/Relationships.h
M	src/game/backend/technology/Bindings.cpp
M	src/game/backend/technology/Research.cpp
M	src/game/backend/technology/Research.h
M	src/game/backend/technology/Table.cpp
M	src/game/backend/technology/Table.h
M	src/game/backend/unit/CMakeLists.txt
M	src/game/backend/unit/Types.h
M	src/game/backend/unit/Unit.cpp
M	src/game/backend/unit/Unit.h
M	src/game/backend/unit/UnitManager.cpp
M	src/game/backend/unit/UnitManager.h
M	src/game/frontend/Game.cpp
M	src/game/frontend/tile/Tile.cpp
M	src/game/frontend/tile/TileManager.cpp
M	src/game/frontend/tile/TileManager.h
M	src/game/frontend/unit/SlotBadges.cpp
M	src/game/frontend/unit/Unit.cpp
M	src/game/frontend/unit/Unit.h
M	src/gse/tests/mocks/ProductionFixture.cpp
M	tools/behavior-tests/catalog.json
A	tools/behavior-tests/intelligence_replay.py
M	tools/behavior-tests/lanes.json
A	tools/behavior-tests/planet_replay.py
A	tools/behavior-tests/replay_research_discovery.py
M	tools/behavior-tests/research_state.cpp
A	tools/behavior-tests/social_compact_replay.py
A	tools/behavior-tests/state_trace/_pact_maps_replay.gls.js
A	tools/behavior-tests/state_trace/_probe_research_replay.gls.js
A	tools/behavior-tests/state_trace/_research_channel_replay.gls.js
A	tools/behavior-tests/state_trace/_rival_colony_replay.gls.js
A	tools/behavior-tests/state_trace/_social_policy_replay.gls.js
A	tools/behavior-tests/state_trace/pact_maps_replay.py
A	tools/behavior-tests/state_trace/probe_research_replay.py
A	tools/behavior-tests/state_trace/research_channel_replay.py
A	tools/behavior-tests/state_trace/research_discovery_probe.gls.js
A	tools/behavior-tests/state_trace/research_monument_probe.gls.js
A	tools/behavior-tests/state_trace/rival_colony_replay.py
A	tools/behavior-tests/state_trace/social_policy_replay.py
M	tools/behavior-tests/test_lanes.py
A	tools/behavior-tests/ui/_intelligence_replay.gls.js
A	tools/behavior-tests/ui/_social_compact_replay.gls.js
A	tools/behavior-tests/ui/datalinks_navigation_probe.gls.js
A	tools/behavior-tests/ui/research_turn_probe.gls.js
A	tools/behavior-tests/ui/score_datalinks_probe.gls.js
A	tools/behavior-tests/ui/technology_editor_probe.gls.js
A	tools/behavior-tests/wave4-implementation.md
```
