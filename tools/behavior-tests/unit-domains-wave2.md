# Unit abilities and domain mechanics

This branch builds on `09f3a05addd4e057b6a0f3fdfd46eaaf8a193001`. Its reference is the checked-in, repeated GOG Alien Crossfire 2.0 observations and their clean contracts. The Python replay verifies suite and individual case fingerprints, runs the candidate WASM worker, and compares selected fields. Its totals count field comparisons, including arrays of checkpoint values.

## Implemented behavior and evidence

| Area | Candidate behavior | Comparison boundary |
| --- | --- | --- |
| Workshop | Stock Transport Foil unlock, coastal construction and port launch, Foil and Cruiser capacities, air design movement, dual abilities, native catalog persistence, chassis-dependent eligibility and production quotes | Recorded Workshop costs, ability masks, Police picker rows, installed Heavy Transport exclusion, Tactical Needlejet recipe and restored abilities |
| Conventional combat | AAA Tracking, Air Superiority, Comm Jammer, Dissociative Wave, Blink Displacer, High Morale, Marine Detachment, optional Nerve Gas and Soporific Gas. Shared strength calculations feed combat and user forecasts. Marine capture transfers a surviving hull | Recorded strength labels, odds and selected modifiers. Marine trace ends in destruction for both variants. A separate application test forces the successful capture path and undoes it |
| Psi | Empath Song increases psi offense. Hypnotic Trance and Neural Amplifier increase psi defense | Tests compare the ability factors against the recorded paired-control strengths. Absolute native psi strength and round-by-round original RNG remain open |
| Movement and visibility | Antigrav Struts add movement and cap terrain penalties. Cloaking Device ignores enemy zones of control. Deep Radar expands discovery on movement. Deep Pressure Hull conceals foreign submerged vessels from adjacent ordinary observers. Drop Pods validate a wrapped eight-square range, retain movement and debit two damage points per landing on a ten-point unit | Ordinary and enhanced movement, complete local before/after Radar discovery sets, reciprocal naval spotting masks, refused and repeated drops, subsequent ground move and application-level undo |
| Bases and workers | Clean Reactor excludes a supported unit from mineral upkeep. Non-Lethal Methods doubles suppression from an eligible garrison. The Support and Psych tabs expose the resulting counts. Super Former increases work rate. Fungicide Tanks accelerate fungus removal. Sea Formers construct Kelp Farms and Tidal Harnesses | Paired support and work counts, three garrison states, and four Pirate Kelp work turns. Harness completion is a separate application assertion |
| Aircraft | Needlejets track remaining movement and an away-turn flag, refuel at friendly bases, airbases and Carrier Deck ships, and expire after a second unrefueled turn. Fuel Nanocells extend range. Carriers accept aircraft sentry and carry parked aircraft across open water using zero ground-cargo slots. Choppers can spend movement on successive attacks. Offline aircraft emit evaluation and flight events | Home/away and carrier/control fuel readouts, tactical movement and recipe, Hive Chopper diversion and ten-step Hive Needlejet flight. Repeated Chopper attacks, moving Carrier Decks and owned airbase refueling have application regressions |
| Transports and colonies | Ground cargo boards on Sentry, follows the Foil or Cruiser, unloads, and can move independently while retaining its raw carrier word. Heavy Transport adds half the normal berths. Amphibious Pods permit an attack ashore. Repair Bay supports transported recovery. Emerged ships release passengers. Replacement ships reuse vacant vehicle slots independently of permanent unit identity. Sea Escape Pods and Workshop Sea Colony Pods can found water bases | Recorded disembarkation, attack authorization, shallow-water healing, both sea-fall branches, subsequent Scout movement, replacement production and reboarding, coastal launch, sea founding, offshore/port deployment and landing |
| Pirate opening | Naval starts use their declared Escape Pod and Unity Gunship. Source-granted vehicles enter the opening inventory. The Pirate capital can switch from Scout to Foil, construct the ship, and queue a Sea Colony Pod. Naval AI issues movement, unload, founding and worker orders | The production replay starts at the controlled Scout queue, compares the Foil's home, position, movement spent, next project and two remaining minerals. Patrol scoring, original Gunship route, transient order codes and late campaign census remain open |
| Probe subversion | Polymorphic Encryption doubles the field Scout quote. Funded Expend debits the treasury, preserves the target's design, changes its owner and home, and joins the Probe Team to its stack. Undo restores the original state | Two original field offers at 7 and 14 credits and their funded captures. The alternate untraceable mission and general probe pricing for other unit classes remain open |

## Verification

Run the following from the worktree root. The build used Emscripten 4.0.22 (`0f3d2e62bccf8e14497ff19e05a1202c51eb0c65`), CMake 4.2.3, Node 24.10.0 and Python 3.14.3.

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
node --test tools/scripts/unit-abilities.test.mjs
python3 tools/behavior-tests/fast.py --runtime build/wasm/bin/GLSMAC.js --suite unit-domains-native --suite conventional-combat --suite workshop-catalog-native --suite unit-orders-events --jobs 2 --report /tmp/w02-abilities-final-fast.json
python3 tools/behavior-tests/unit_domains_candidate.py --runtime build/wasm/bin/GLSMAC.js
git diff --cached --check
```

| Check | Result |
| --- | --- |
| Configure, contract generation, WASM build and staged JavaScript package | Passed, 33 script modules |
| TypeScript typecheck, ESLint and Prettier | All three passed |
| `npm run scripts:test` | 64 passed, 0 failed |
| Focused Node test file within that run | 11 passed, 0 failed, also run independently |
| Native unit domains | 12 scenarios, 66 assertions |
| Conventional combat | 9 scenarios, 68 assertions |
| Unit orders | 29 scenarios, 350 assertions |
| Workshop catalog | 11 scenarios, 58 assertions |
| Four final native suites together | 4 passed, 0 failed, 61 scenarios and 542 assertions |
| Fingerprint-bound Python/WASM replay | 323 matched fields across 71 recorded cases |

The 45 scoped contract files contain 79 recorded cases. The Python/WASM comparison covers 71 distinct cases and the focused Node comparisons cover the other eight UI cases. The evidence varies by case as detailed above.

The verified WASM SHA-256 is `1edd2ddcff3d94243a240b61ac1d2f52d86bf3abd7505b6cf5a71a254b63d8a2`. The loader SHA-256 is `604c0a9a92248c45a4d43107f121bce1155c5eac9ed1cccfda6266cdf2659dc3`.

During development, the same configure, build, staging and npm commands were repeated. Focused native runs used the new suite by itself, the conventional-combat and new suites together, and the new suite alongside unit-orders-events, workshop-catalog-native and terraforming-cooperation. The latter three existing suites passed 29/350, 11/58 and 35/248 scenarios/assertions respectively. Single-packet Python runs used `--case` for Workshop comparisons, Pirate landing/founding/Kelp work, Pirate production, replacement boarding, Deep Pressure Hull and the coastal cargo round trip. Formatting repair used `./node_modules/.bin/prettier --write tools/scripts/unit-abilities.test.mjs`, followed by `npm run scripts:format`. Development failures included an invalid TypeScript non-null assertion, formatting, unstaged script package revisions, synthetic fixture setup, a stale wrapper, a wrong offshore approach square, stock Foil registration, a naval spotting fixture dereference and a catalog fixture using the wrong faction slot. The final runs include the corrected fixtures. The coordinator owns the full hot sweep.

## Fidelity limits

The comparisons cover labeled state and command outcomes. Rendered pixels, audio, animation timing, every faction at every checkpoint, the original combat random sequence, exact promotions and full modal and focus transitions remain unverified. The ordinary Foil and the Repair Bay Foil heal the sampled idle passenger equally, from six damage to five. In the native city replay, three homed units appear on Support in both branches and the single Clean unit changes consumption from one mineral to zero. Heavy Transport is disabled by the installed original rules and the extra berth was observed with the private prerequisite change. The Marine success probability and behavior outside those sampled conditions are candidate policy. Gunship reconnaissance and aircraft targeting beyond the recorded flights are bounded AI behavior. The generic unit art, unsampled detection situations, fully general city unrest and nerve-gas diplomatic consequences remain outside the verified results.

## Changed files

The following paths are relative to the worktree root.

```text
GLSMAC_data/default/factions.gls.js
GLSMAC_data/default/game/base_police.gls.js
GLSMAC_data/default/game/bases.gls.js
GLSMAC_data/default/game/computer_production.gls.js
GLSMAC_data/default/game/domain_units.gls.js
GLSMAC_data/default/game/domain_upkeep.gls.js
GLSMAC_data/default/game/event/attack_unit.gls.js
GLSMAC_data/default/game/event/computer_sea_founding.gls.js
GLSMAC_data/default/game/event/contact_research.gls.js
GLSMAC_data/default/game/event/move_unit.gls.js
GLSMAC_data/default/game/event/probe_subvert.gls.js
GLSMAC_data/default/game/event/unit_airdrop.gls.js
GLSMAC_data/default/game/event/unit_sentry.gls.js
GLSMAC_data/default/game/event/unit_unload.gls.js
GLSMAC_data/default/game/events.gls.js
GLSMAC_data/default/game/facilities.gls.js
GLSMAC_data/default/game/game.gls.js
GLSMAC_data/default/game/movement_cost.gls.js
GLSMAC_data/default/game/terraforming.gls.js
GLSMAC_data/default/game/unit_abilities.gls.js
GLSMAC_data/default/game/unit_combat_abilities.gls.js
GLSMAC_data/default/game/unit_orders.gls.js
GLSMAC_data/default/game/unit_rules.gls.js
GLSMAC_data/default/game/workshop.gls.js
GLSMAC_data/default/game/world/default.gls.js
GLSMAC_data/default/game/zone_of_control.gls.js
GLSMAC_data/default/ui/parts/game/bottom_bar/object_preview.gls.js
GLSMAC_data/default/ui/parts/game/field_encounter.gls.js
GLSMAC_data/default/ui/parts/game/menu/menu.gls.js
GLSMAC_data/default/ui/parts/game/menu/presentation.gls.js
GLSMAC_data/default/ui/parts/game/menu/unit_orders.gls.js
GLSMAC_data/default/ui/parts/game/popup/base_screen/middle_area.gls.js
GLSMAC_data/default/ui/parts/game/popup/base_screen/middle_area/psych.gls.js
GLSMAC_data/default/ui/parts/game/popup/base_screen/middle_area/support.gls.js
GLSMAC_data/default/ui/parts/game/popup/terraforming_replacement.gls.js
GLSMAC_data/default/units/defs.gls.js
GLSMAC_data/default/units/turns.gls.js
GLSMAC_data/tests/_unit_domain_replay.gls.js
GLSMAC_data/tests/unit_domains_native.gls.js
scripts/game/cargo-domains.ts
scripts/game/unit-abilities.ts
scripts/game/workshop-components.ts
scripts/game/workshop.ts
scripts/tests/unit-abilities.ts
src/game/backend/Game.cpp
src/game/backend/GameColony.cpp
src/game/backend/Player.cpp
src/game/backend/Types.h
src/game/backend/base/Base.cpp
src/game/backend/base/BaseProduction.cpp
src/game/backend/diplomacy/Knowledge.cpp
src/game/backend/diplomacy/World.cpp
src/game/backend/diplomacy/World.h
src/game/backend/ecology/Climate.cpp
src/game/backend/map/tile/Tile.h
src/game/backend/unit/Abilities.h
src/game/backend/unit/AirNaval.cpp
src/game/backend/unit/CMakeLists.txt
src/game/backend/unit/Capture.cpp
src/game/backend/unit/Cargo.cpp
src/game/backend/unit/Def.cpp
src/game/backend/unit/Def.h
src/game/backend/unit/DomainAI.cpp
src/game/backend/unit/Unit.cpp
src/game/backend/unit/Unit.h
src/game/backend/unit/UnitManager.cpp
src/game/backend/unit/UnitManager.h
src/game/backend/workshop/Catalog.cpp
src/game/frontend/Game.cpp
src/game/frontend/tile/Tile.cpp
src/game/frontend/unit/Unit.cpp
src/game/frontend/unit/Unit.h
src/game/frontend/unit/UnitDef.cpp
src/game/frontend/unit/UnitDef.h
tools/behavior-tests/catalog.json
tools/behavior-tests/lanes.json
tools/behavior-tests/unit-domains-wave2.md
tools/behavior-tests/unit_domains_candidate.py
tools/scripts/unit-abilities.test.mjs
```
