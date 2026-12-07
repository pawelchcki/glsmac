# Original-game trace coverage

The reference collection at `7e73d3bb` contains **267,831 active repeat-2 observation rows** across two pinned GOG executables. Alien Crossfire supplied **158,260** and Classic Alpha Centauri supplied **109,571**. Each row is a recorded answer for one case. Agreement with GLSMAC requires a separate candidate replay. [Original capture protocol](README.md#capture-or-compare-with-the-original) · [Coverage report](trace_coverage_report.py)

The locally installed Alpha Centauri manual (`Manual.pdf`, printed pages 6–145
and 152–207) and Alien Crossfire readme (`readme_ac.txt`) supply the feature
inventory. The evidence links below supply observed behavior. The manual and
readme identify features to exercise, including expansion changes to native
life, diplomacy, sea borders, and multiplayer. Keep base-game and expansion
controls explicit wherever both are in scope.

## Evidence and counting

| Status | Evidence required |
| --- | --- |
| Repeated original scenario | At least two independent runs of the pinned original from fresh declared input. Every required checkpoint and observed field agrees. |
| Repeated original helper | The same repeat requirement, with observations limited to the called original function and its declared fixture. |
| Diagnostic or rejected | A partial channel, unverified field, failed action, incomplete run, or differing repeats. Keep the reason and evidence with the attempt. |
| Candidate only | Native or browser runs of the reimplementation, including those driven by synthetic state or input. |
| Unobserved | A scenario or field with no verified original-game result in this ledger. |

Count unique scenario inputs, their checkpoints, and the fields or event channels
observed at each checkpoint. Record each evidence package once even when several
rows refer to it. An all-player snapshot can have partial field coverage. An
input receipt can confirm delivery while the game response remains unknown.
The [UI](ui/catalog.json), [pending UI](ui/pending-catalog.json),
[economy](economy/catalog.json), and [helper](catalog.json) catalogs
track their supported execution sets. This ledger tracks the research boundary.

## Inventory by executable and contract domain

The audit binds 582 repeat-2 recording files to their inputs. Of these, 566 contain active observations. The other 16 hold 6,502 historical, draft or rejected rows, all from Alien Crossfire. The inventory also identifies eight unbound archived runs, two unbound diagnostics, 17 unobserved inputs in three current suites and three inputs in one unbound rejected suite. These receive zero active coverage credit. [Audit and exclusion rules](trace_audit.py)

| Executable | SHA-256 | Repeat-2 files | Active rows | Excluded rows |
| --- | --- | ---: | ---: | ---: |
| `terranx.exe` | `01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf` | 456 | 158,260 | 6,502 |
| `terran.exe` | `0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01` | 126 | 109,571 | 0 |

The table groups cases by the namespace of the versioned algorithm. A Classic catalog often uses the same wire contract as SMAX. For example, the deep diplomacy collection contributes to `diplomacy`, `probe` and `technology`. Each executable's *cases* column counts distinct recorded case fingerprints, including the case ID. The *rows* columns count each active recording of a case. The combined column deduplicates fingerprints across both executables. Equivalent gameplay inputs with different case IDs can have different fingerprints. [Case binding](compare.py) · [Domain definitions](trace_coverage_report.py)

| Contract domain | SMAX cases | SMAX rows | Classic cases | Classic rows | Distinct cases across editions |
| --- | ---: | ---: | ---: | ---: | ---: |
| `ai` | 14,822 | 14,822 | 12,309 | 12,309 | 14,942 |
| `ai_strategy` | 2,172 | 2,172 | 1,888 | 1,888 | 2,172 |
| `base` | 3,138 | 3,138 | 2,558 | 2,558 | 3,144 |
| `base_lifecycle` | 11,376 | 11,376 | 8,566 | 8,566 | 12,384 |
| `chained_scenarios` | 2,208 | 2,208 | 2,208 | 2,208 | 2,208 |
| `classic` | 0 | 0 | 863 | 863 | 863 |
| `combat` | 18,978 | 18,978 | 13,826 | 13,826 | 19,722 |
| `combat_tactical` | 1,665 | 1,665 | 1,465 | 1,465 | 1,785 |
| `diplomacy` | 11,240 | 11,240 | 10,435 | 10,435 | 12,018 |
| `economy` | 19,593 | 19,593 | 12,479 | 12,479 | 19,833 |
| `faction` | 1,357 | 1,357 | 1,213 | 1,213 | 1,357 |
| `fixture` | 1 | 1 | 0 | 0 | 1 |
| `game` | 252 | 253 | 0 | 0 | 252 |
| `map` | 6,543 | 6,543 | 6,275 | 6,275 | 6,663 |
| `planet_events` | 18,531 | 18,531 | 16,268 | 16,268 | 18,532 |
| `presentation` | 0 | 0 | 0 | 0 | 0 |
| `probe` | 5,043 | 5,043 | 3,821 | 3,821 | 5,163 |
| `reference` | 53 | 53 | 0 | 0 | 53 |
| `score` | 912 | 912 | 0 | 0 | 912 |
| `smax` | 7,118 | 7,118 | 0 | 0 | 7,118 |
| `smax_expansion` | 2,400 | 2,400 | 0 | 0 | 2,400 |
| `technology` | 4,798 | 4,798 | 4,267 | 4,267 | 4,918 |
| `ui` | 840 | 922 | 91 | 91 | 931 |
| `unit` | 13,780 | 13,780 | 7,973 | 7,973 | 14,416 |
| `units_facilities` | 1,239 | 1,239 | 887 | 887 | 1,239 |
| `unqualified` | 0 | 0 | 12 | 12 | 12 |
| `world` | 10,118 | 10,118 | 2,167 | 2,167 | 10,686 |
| **Total** | **158,177** | **158,260** | **109,571** | **109,571** | **163,724** |

The 584 input suites use 434 contract IDs. Of these, 357 have active original-only evidence, 67 have active evidence and a candidate adapter for at least one fixture, eight have only excluded evidence, and two have only unobserved inputs. The `unqualified` row contains older Classic scenario IDs. The `presentation` standalone namespace has no active recorded case. Presentation fields in world checkpoints have a separate count below. [Contract registry](contract_registry.py)

## Catalogs and candidate agreement

The 28 catalogs bind 201 registered reference suites. Another 381 recording files bind to their suites by fingerprint outside those catalogs. In the table, *original only* means the coverage registry has no candidate adapter for any active contract in that catalog. Individual suite reports describe registration and replay at capture time. The consolidated inventory and `doctor` report registration for the current checkout. The helper catalog also declares 184 candidate regression scripts, counted separately from original observations. [Catalog inventory](trace_catalog.py) · [Release lanes](lanes.json)

| Catalog | Reference suites | SMAX rows | Classic rows | Excluded rows | Candidate coverage |
| --- | ---: | ---: | ---: | ---: | --- |
| [ai_mapgen](ai_mapgen/reference-catalog.json) | 5 | 10,976 | 0 | 0 | Original only |
| [ai_strategy](ai_strategy/reference-catalog.json) | 5 | 13,366 | 0 | 0 | Original only |
| [base_lifecycle](base_lifecycle/reference-catalog.json) | 5 | 9,776 | 0 | 0 | Original only |
| [catalog.json](catalog.json) | 22 | 15,904 | 0 | 0 | Native and WASM matched |
| [chained_scenarios](chained_scenarios/reference-catalog.json) | 4 | 2,208 | 0 | 0 | Original only |
| [classic_smac](classic_smac/reference-catalog.json) | 4 | 0 | 16,590 | 0 | Mixed. Core matched on native and WASM |
| [classic_smac_ai](classic_smac_ai/reference-catalog.json) | 5 | 0 | 12,682 | 0 | Original only |
| [classic_smac_chained](classic_smac_chained/reference-catalog.json) | 4 | 0 | 2,208 | 0 | Original only |
| [classic_smac_combat](classic_smac_combat/reference-catalog.json) | 5 | 0 | 10,503 | 0 | Original only |
| [classic_smac_deep](classic_smac_deep/reference-catalog.json) | 5 | 0 | 21,724 | 0 | Original only |
| [classic_smac_events](classic_smac_events/reference-catalog.json) | 5 | 0 | 26,792 | 0 | Original only |
| [classic_smac_units_base](classic_smac_units_base/reference-catalog.json) | 4 | 0 | 17,289 | 0 | Original only |
| [combat](combat/reference-catalog.json) | 5 | 4,518 | 0 | 0 | Original only |
| [combat_tactical](combat_tactical/reference-catalog.json) | 5 | 12,919 | 0 | 0 | Original only |
| [diplomacy_deep](diplomacy_deep/reference-catalog.json) | 5 | 10,524 | 0 | 0 | Original only |
| [diplomacy_probe](diplomacy_probe/reference-catalog.json) | 5 | 6,368 | 0 | 0 | Original only |
| [economy-original-catalog.json](economy-original-catalog.json) | 5 | 7,896 | 0 | 0 | Original only |
| [economy/catalog.json](economy/catalog.json) | 2 | 1,080 | 0 | 0 | Headless WASM matched |
| [factor-v1-historical-catalog.json](factor-v1-historical-catalog.json) | 4 | 0 | 0 | 6,467 | Archived factors |
| [heldout_stress](heldout_stress/reference-catalog.json) | 5 | 8,733 | 0 | 0 | Original only |
| [heldout_stress_v2](heldout_stress_v2/reference-catalog.json) | 5 | 7,096 | 1,680 | 0 | Mixed. 120 matched on each target |
| [planet_events](planet_events/reference-catalog.json) | 5 | 16,267 | 0 | 0 | Original only |
| [smax_expansion](smax_expansion/reference-catalog.json) | 5 | 8,726 | 0 | 0 | Original only |
| [ui/catalog.json](ui/catalog.json) | 60 | 755 | 0 | 0 | Headless UI replay gate |
| [ui/pending-catalog.json](ui/pending-catalog.json) | 4 | 21 | 0 | 0 | Pending candidate comparisons |
| [unit-menu-context-pilots-catalog.json](unit-menu-context-pilots-catalog.json) | 3 | 0 | 0 | 3 | Superseded UI pilots |
| [units_facilities](units_facilities/reference-catalog.json) | 5 | 9,499 | 0 | 0 | Original only |
| [world-rules-reference-catalog.json](world-rules-reference-catalog.json) | 5 | 11,152 | 0 | 0 | Original only |
| Outside catalogs | — | 476 | 103 | 32 | Mixed, including world scenarios |

At source revision `30988f05`, `audit.py --lane stable --target native` and `audit.py --lane stable --target wasm` each matched all **15,904** SMAX helper cases with zero mismatches, unsupported results or errors (Python 3.14.3, Emscripten 4.0.22 for WASM). Each fixture counts once per target. [Helper audit](audit.py) · [Bounded helper contracts](contracts.md)

The Classic core replay matched all 7,618 fixtures on native and WASM using helper sources at `07a62075`. A separate headless WASM replay matched all 1,080 SMAX base-square and land-worker fixtures. The 60 active UI suites exercise 755 cases through their own replay lane. Four pending suites contribute 21 repeat-verified original cases and remain outside the passing UI lane. The all-player scenario runner also retains strict candidate mismatches. [Classic replay record](classic_smac/README.md) · [Economy replay](economy/README.md) · [UI lanes](ui/README.md) · [All-player replay](state_trace/README.md)

### Held-out tests and ordered scenarios

The two stress catalogs contain 17,509 held-out fixtures. Their generators exclude previously used algorithm and complete typed-input pairs across editions. A third fresh execution of the pinned original reproduced every published answer in each wave. Blind evaluation sends the candidate the request and keeps the reference answers in the comparator. Earlier helper suites also include separate prototype, mineral-factor, switch-loss and blind research-cost controls. [Wave 1](heldout_stress/README.md) · [Wave 2](heldout_stress_v2/README.md) · [Final blind research-cost validation](research-cost-final-blind-validation-contract.md)

| Held-out wave | SMAX suites and rows | Classic suites and rows | Published candidate result on each of native and WASM |
| --- | --- | --- | --- |
| 1 | Combat 1,600, economy 1,600, world rules 2,205, diplomacy and units 1,600, AI and expansion 1,728 | 0 | All 8,733 unsupported |
| 2 | Tactical combat 1,600, base lifecycle 1,600, strategic AI 1,632, planetary events 2,264 | Classic 1,680 | 120 Classic human research-cost cases matched, 8,656 unsupported |

Both editions run the same four chained suites, keeping one initialized game state across ordered calls within each case. Economy records 432 cases × 12 checkpoints, combat 432 × 9, diplomacy and Council 576 × 32, and base lifecycle 768 × 15. Each edition contributes 2,208 original-only rows and **39,024 ordered checkpoints**. Reverse case order reproduced each edition's outputs. The cross-edition matrix pairs those checkpoints by case and position. [SMAX chained scenarios](chained_scenarios/README.md) · [Classic chained scenarios](classic_smac_chained/README.md)

## Classic and Alien Crossfire comparisons

Across all active recordings, **104,530 distinct versioned contract and typed-input pairs** occur in both editions. Counting one comparison per Classic observation gives **104,552 paired rows**. Complete output trees agree for **99,472** and differ in **5,080** documented cases. The invariant check finds **zero unexpected differences and zero ambiguous pairs**. A further 5,019 Classic and 53,680 SMAX observations have no peer with the same contract and typed input. [Cross-edition invariant check](trace_invariants.py)

| Published matrix | Paired Classic rows | Full outputs equal | Full outputs different | Observed boundary |
| --- | ---: | ---: | ---: | --- |
| [Core, combat, economy and tiles](classic_smac/edition-diff.md) | 15,279 | 15,177 | 102 | Hurry quotes for raw production ID −68, a project in Classic and a facility in SMAX. |
| [Deep helpers](classic_smac_deep/edition-diff-deep.md) | 20,486 | 19,564 | 922 | SMAX records an extra artillery scratch field in 654 cases. Shared values differ in 70 probe returns, 50 fungus movement quotes, 72 faction scores and 76 research selections. |
| [Units and bases](classic_smac_units_base/edition-diff-ub.md) | 16,219 | 16,188 | 31 | Speed at design slot 19 differs in 12 cases and vehicle capacity at slot 15 in 19. |
| [Tactical combat](classic_smac_combat/edition-diff-ct.md) | 10,359 | 8,805 | 1,554 | SMAX records the extra strength field in 1,060 cases. The gas atrocity call differs in 480 resolution and 14 AI decision fixtures. The latter also record subsequent diplomacy in different species fixtures. |
| [Strategic AI](classic_smac_ai/edition-diff-ai.md) | 12,682 | 12,486 | 196 | Differences cover 99 production retool classes, 36 facility maintenance quotes and 61 settlement scores with SMAX water mode requested. |
| [Planetary events and deep diplomacy](classic_smac_events/edition-diff-pe.md) | 26,791 | 25,092 | 1,699 | Fifteen comparable spawn fixtures differ in RNG use. Another 1,684 differences occur in projections involving edition-specific controls, IDs or observation boundaries. |
| [Chained scenarios](classic_smac_chained/edition-diff-chained.md#diplomacy) | 2,208 | 1,632 | 576 | Of 39,024 paired checkpoints, 37,224 agree and 1,800 differ. All differences occur at diplomacy positions 4 (sanction notice), 9 (vote weight), and 10, 16 and 19 (election eligibility). |

The seven matrices select named archives totaling 104,024 paired rows. The global scan also pairs 528 Classic `world.former_work_estimate.v1` cases with equal SMAX outputs, accounting for all 104,552 paired rows. The events matrix distinguishes 5,024 same-input projections, of which 3,340 have equal outputs. The deep and tactical matrices also examine analogous atrocity events under different contracts. Those cross-contract comparisons, the 1,256 units/base capture fixtures examined with changed inputs and the extra Classic Ascent control have separate denominators in their source matrices. [Events projections](classic_smac_events/edition-diff-pe.md) · [Deep atrocity projection](classic_smac_deep/edition-diff-deep.md) · [Planetary atrocity projection](classic_smac_combat/edition-diff-ct.md)

## All-player checkpoints and nine optional profiles

There are 118 active `game.state_trace.v1` case rows containing **720 validated world checkpoints**. A checkpoint carries the declared world snapshot, including players, units and bases. The nine optional domains can hold a versioned v1 payload, an older payload or no observation at that checkpoint. The synthetic four-turn fixture exercises all nine typed shapes. All tagged-v1 counts in the original recordings are currently zero. [World contract](state_trace/schema-contract.md) · [Profile fields and synthetic fixture](state_trace/profiles/README.md)

| Domain | Tagged v1 | Legacy payload | Absent |
| --- | ---: | ---: | ---: |
| `diplomacy` | 0 | 334 | 386 |
| `council` | 0 | 0 | 720 |
| `social_engineering` | 0 | 18 | 702 |
| `research` | 0 | 708 | 12 |
| `workshop` | 0 | 0 | 720 |
| `combat_event` | 0 | 0 | 720 |
| `probe_event` | 0 | 0 | 720 |
| `ecology` | 0 | 159 | 561 |
| `presentation` | 0 | 73 | 647 |

The coverage bridge maps all 433 standalone contract IDs to a related typed domain, core state field or extension. It counts 267,713 active standalone rows, including 262,060 with an active helper-catalog binding. One standalone case can inform several domains. Only an observed world payload adds a checkpoint to the corresponding domain. [Reviewed coverage bridge](state_trace/profiles/coverage_bridge.py)

## Developer workflow

For instructions on recording a suite and wiring candidate parity, see the [tracing framework guide](TRACING_FRAMEWORK.md). Run these commands from the repository root with system Python. `doctor` checks record bindings, catalog registration, reviewed routes and schema shapes. `invariants` additionally checks cross-edition outputs and lists the source for each declared layout variant. Its optional `--strict-uniform` mode reports every literal shape variation, including documented ones. [Trace CLI](trace_cli.py) · [Invariant definitions](trace_invariants.py)

```sh
b=tools/behavior-tests
python3 "$b/trace_cli.py" doctor
python3 "$b/trace_cli.py" audit --format markdown
python3 "$b/trace_cli.py" invariants --format markdown
python3 "$b/trace_cli.py" coverage --format markdown
python3 "$b/trace_cli.py" registry --edition paired --only-with-heldout
python3 "$b/state_trace/profiles/coverage_bridge.py" --format json
```

For candidate agreement, select a replay target and suite. Inspect the matched, mismatched, unsupported and error counts. A saved parity report can be rechecked with `--parity-report`. For a world trace, supply the case input and the two checkpoint output objects to `state-diff` for the first divergent checkpoint and field. [Replay modes](replay_diff.py) · [State comparison examples](state_trace/profiles/README.md)

```sh
python3 "$b/trace_cli.py" replay-diff --suite same-row-distance --target native --format markdown
python3 "$b/trace_cli.py" replay-diff --suite same-row-distance --target wasm --format markdown
python3 "$b/trace_cli.py" state-diff --case-input "$case_input" --reference "$original_output" --candidate "$candidate_output"
```

For full asset-free test discovery on a fresh checkout, build the local script package used by the snapshot tests. The emulator tests use the pinned Python dependencies, and the runtime tests use a FastDebug WASM build when available. The native helper replay requires a C++23 compiler. Its WASM counterpart requires Emscripten and Node. [Build prerequisites](../../README.md) · [Reference test dependencies](requirements-reference.txt)

```sh
npm ci --ignore-scripts
npm run scripts:build
python3 -m unittest discover -s tools/behavior-tests -p 'test_*.py'
```

## AI and opponent turns

The two seeded natural-startup profiles freeze the same Gaian/Citizen
flat-arid 40×80 setup through the first real end turn. They each record three
checkpoints, with seven factions, seven units and seven bases at every point.
All six opponent units move while the held human unit stays. In the expanded
profile, all six opponent bases switch Scout Patrol to Colony Pod and their
mineral stores move from five to six. The University gains technology row 3.
Both profiles use repeat 2 and overlap on the shared core state. [Natural-startup
profiles](state_trace/reference-profile-contract.md) · [Repeat
manifest](state_trace/reference-manifest.json) · [Expanded original
observations](state_trace/observations/smacx-gog-2.0-natural-startup-economy-research.json)

The explicit seven-player fixture has three repeat-2 scenarios and seven total
checkpoints. The single end-turn scenario starts each base on Colony Pod with
three minerals and each faction owning technology row 6. After the turn the six
opponent bases have Formers, the human keeps Colony Pod, and every base has four
minerals. The six opponent units stay on their initial tiles and the University
gains row 3. The move and Hold cases are human-action controls with opponent
state preserved. [Declared fixture](state_trace/explicit-world-contract-v2.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-explicit-seven-world-v2-native-defaults.json)
· [Repeat manifest](state_trace/explicit-world-reference-manifest.json)

These snapshots establish selected outcomes at turn boundaries. The later
execution and selection traces add observed calls during one round. These
opening traces leave AI scoring, causal evaluations and random draws unobserved. The
[candidate opening controller](state_trace/computer-production-contract.md) is
GLSMAC application coverage. The older [unseeded original
runs](state_trace/rejected/natural-unseeded-v1/README.md) are rejected because
starting and post-turn positions differed.

| Scenario family | Declared controls and observations to add |
| --- | --- |
| Turn scheduler | Run multiple rounds with paused turns. Vary map, seed, difficulty, stock base/expansion roster and the human slot. Mark per-owner turn start, upkeep, movement, end, and any interruptions. Preserve all-player stable snapshots before and after each phase plus the event order between them. |
| Research, spending and policy | Pair directed and blind settings, alternate faction agendas and distinct science inputs. Observe actual target IDs, progress, completions, acquisition source, allocation, energy spending and social-policy changes. Separate faction initialization grants from completed research and trades. |
| City decisions | Vary population, tile candidates, specialists, urgency, facilities, support, and access to land or sea designs. Observe worked tiles, citizen roles, queue/project transitions, mineral accounting, purchases, construction, unit birth and founding. |
| Unit design | Observe when the AI creates a design, fields and abilities it chooses, and when its cities select, prototype or stop using that design. Track the faction's actual design catalog, tech ownership, production queues, upgrades, and resulting units. |
| Movement and exploration | Provide alternative routes under fog, obstacles, faction borders, transports, pods and native-life encounters. Observe selected unit, path steps, order transitions, spent movement, visibility changes and stop reason. Extend identity through births, deaths and array compaction. |
| Combat and defense | Vary odds, range, transport, defended tiles and stacked units. Observe attack selection, target, movement/damage/casualties, retreat or disengagement, and subsequent AI orders. Record random inputs and event order where the observer verifies them. |
| Diplomacy and long-horizon decisions | Control first contact, prior relations, competing demands, council eligibility and victory threats. Track offers, replies and treaty effects for human–opponent and opponent–opponent pairs. Include turn checkpoints before and after events, faction elimination and final score. |

## Design Workshop

Four repeat-2 original helper suites contain 5,528 recorded cases covering
5,514 unique fixture inputs across the basic cost matrix, chassis sweep,
held-out sweep and sea weapon-mode-11 cases. They call the original base-cost routine with declared
chassis, weapon, armor and reactor fields and no abilities. Three separate
repeat-2 starting-component cases probe initial stock unit recipes. Workshop
actions, actual prototype surcharges and production changes are outside the
helper scope. [Helper contract](contracts.md) · [Base-cost
matrix](observations/smacx-gog-2.0-prototype-base-cost.json) · [Chassis
sweep](observations/smacx-gog-2.0-prototype-cost-chassis-sweep.json) ·
[Held-out sweep](observations/smacx-gog-2.0-prototype-cost-held-out.json) ·
[Sea mode](observations/smacx-gog-2.0-prototype-cost-sea-mode11.json) ·
[Starting components](observations/smacx-gog-2.0-starting-unit-components.json)

The in-game menu traces cover the HQ control structure through the declared
menu interactions. Main's existing-design Workshop proofs exercise the
candidate's production draft, existing-design browsing and previews. The direct original Workshop captures appear below.
[Original menu scope](ui/ingame-menus-contract.md) · [Candidate Workshop
contract](ui/unit-workshop.md) · [Candidate browser
proof](ui/unit-workshop-browser-proof-v1.md)

| Scenario family | Declared controls and observations to add |
| --- | --- |
| Open, browse and exit | Extend the recorded U and pointer flow to HQ and the production pane. Record return targets, focus, existing and preset rows, navigation, confirmations and canceled actions through pointer and keyboard. |
| Components and choices | Use early- and later-tech fixtures. Enumerate available, disabled and selected chassis, weapons, armor, reactors and both abilities across land, sea and air. Record rejected or reset combinations and effects on stats, name, price and preview. |
| Authoring and persistence | Compare working names, manual rename, duplicates and cancel/apply/done. Check design identity, saved values and production-list changes after reopen and original Save/Load. Capture ownership and every base queue before and after. |
| First prototype and production | Extend the first Laser Squad build to already-prototyped and faction-specific components, multiple bases, and facility prerequisites. Record displayed normal/prototype prices, actual production deductions, completion, and resulting design access, morale and unit stats. |
| Obsolete, upgrade and retire | Exercise manual and technology-driven obsolescence, individual and bulk upgrade, inadequate energy and retirement with live or queued units. Track energy, eligible targets, units and queue changes, and unaffected opponents. |
| Presentation | Record open/replace/close and nested picker lifecycles, visible text and disabled controls, input focus, and preview asset selection, frames and sound. Use independent observation channels for time-sensitive output. |

## Original captures added since `d1e3eb51`

The AI opening trace records one repeat-2 original scenario and five
checkpoints across Mission Years 2101–2103. It retains all seven factions
and their units and bases, including movement, orders, damage, worked tiles, actual
production and research. All six AI units move in both rounds. In the second
round, Morgan wraps from x=39 to x=0 and selects Synthmetal Sentinels while the
Spartans select Scout Rover. Four opponent factions start accumulating research
by 2103. The scenario records stable turn outcomes and leaves within-turn
decisions and longer campaigns open.
[AI opening contract](state_trace/ai-opening-contract.md) ·
[Cases](state_trace/cases/ai-opening-turns.json) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-opening-turns.json)

The longer stock AI opening trace records all factions through MY2109,
with nine matching checkpoints in two original runs. Every AI starting
unit changes tile at each observed year boundary, including a Spartan
Scout Rover wrapping across the seam. The University acquires its
previous research target in MY2107 and Morgan acquires its target in
MY2108. A Gaian Formers appears in MY2108, and Morgan produces Synthmetal
Sentinels at (37, 53) in MY2109. Native home assignments, project changes,
and mineral resets identify both production transitions.
[Longer AI opening contract](state_trace/ai-later-opening-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-later-opening-turns.json)

The stock arid expansion census exports 17 original checkpoints through
MY2132. Two runs agree on four later rival unit births and native rosters
shrinking from 12 to 8 to 7. It retains each vehicle slot and raw home
base reference through compaction. All seven starting bases remain size
one. The University and Believers each reach 36 minerals on their Colony
Pod projects, and the sampled worlds contain one human Pod and zero rival
Pods at the final checkpoint. The cause of each loss and any rival founding
remain separate observations.
[Stock expansion census contract](state_trace/ai-rival-expansion-stock.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-rival-expansion-stock.json)

The separate farm and resource fixture records eight original checkpoints
and the production and early movement of three rival Colony Pods. The
production checkpoints show the Hive Pod in MY2109 and the University and
Peacekeeper Pods in MY2110. Native home references, mineral transitions,
population dropping from two to one, and original tile routes agree in
two runs through MY2114. The loaded terrain census confirms the declared
resource and improvement inputs. This fixture observes routes through MY2114.
[Rival Colony Pod contract](state_trace/ai-rival-pods.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-rival-pods.json)


The controlled coastal Hive opening traces one original rival founding
through four matching all-player checkpoints and ten original hardware
execution events. The declared Hive starting Pod moves from (4,68) to
(6,68) to (8,68). During the MY2104 Hive turn, original code initializes
Proletarian Knot at (8,68) and consumes the Pod before the University turn.
All seven factions and the resulting vehicle slot compaction are checked.
Founding by a previously produced Pod and site scoring remain open.
[Hive founding contract](state_trace/ai-rival-founding.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-rival-founding.json)

The first-round execution-order trace records one repeat-2 scenario and two
all-player checkpoints. It adds 32 original events for faction upkeep, enemy
turns, global upkeep and one Spartan Scout Rover's position writes. The
rover's completed positions run (32,20) → (34,20) → (35,19). Playable slots 2
through 7 each enter upkeep and their enemy turn before global turn upkeep.
The later all-rival trace covers first-round substeps. Scoring, timing and later rounds remain open.
[AI execution-order contract](state_trace/ai-first-round-order-contract.md) ·
[Cases](state_trace/cases/ai-first-round-order.json) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-first-round-order.json)


The original AI base decision trace records 42 guarded native call
boundaries and two all-player snapshots, both independently matched to
the first-round order case. Each rival gains one mineral while upkeep
keeps Scout Patrol active. Its later selector returns Colony Pod, and
the commit receives that project and updates the live queue. The
University repeats the same selection and commit with Colony Pod
already queued. Candidate scores, random draws and the reason for
that repeat remain open.
[AI base decisions contract](state_trace/ai-base-decisions-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-base-decisions.json)


The original rival attack trace records six checkpoints and 14 hardware
entries in two runs. The declared adjacent Scouts are at Vendetta with a
staged Gaian injury. During the Hive turn, original combat evaluates and
executes the attack, then removes the Hive Scout before the University
turn. The Gaian defender survives and promotes to Green. The trace records
all seven factions and the promotion, milestone and gallery controls.
[Hive attack contract](state_trace/ai-rival-attack.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-rival-attack.json)


The University technology trace records five matching all-player snapshots
and twelve guarded original events. Setup grants Information Networks.
The year-one free selection chooses and acquires Applied Physics with
zero labs. The next original research call selects Planetary Networks
with two labs and keeps ownership fixed. Independent readback confirms
the two earlier University bit writes across all 89 technology rows.
[University technology contract](state_trace/ai-technology-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-technology.json)


The continuation through MY2107 records seven matching all-player
checkpoints and eleven University research events. University Base adds
three labs to nine against the original threshold of ten. The original
awards Planetary Networks, clears the 12 accumulated labs including
surplus, and selects Biogenetics before returning from the same call.
The ownership write changes only the University bit for that technology.
[University research completion contract](state_trace/ai-research-completion-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-research-completion.json)


The AI Hurry and collection trace records a stock opening round across
three checkpoints and 25 hardware events. Morgan spends seven credits
on Synthmetal Sentinels and raises mineral stock from six to eight.
Sparta spends one credit on Scout Rover while integer stock stays at six.
All seven original treasury balances reconcile with the observed
collection and debit writes.
[AI Hurry spending contract](state_trace/ai-hurry-energy-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-hurry-energy.json)


The all-rival movement trace records 85 original events and two matching
all-player endpoints. Five Scouts each complete one step. The Spartan
Rover completes two steps at (34,20) and (35,19). Each action preserves
the independently read order and spent movement as well as eight native
coordinate writes, including the temporary lift values. The original
Spartan subtrace matches the earlier focused recording.
[All-rival movement contract](state_trace/ai-rival-movement-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-rival-movement.json)


The rival Former trace follows one declared Hive starting unit through
seven original checkpoints and 26 native events. The AI arrives at (1,1),
assigns Forest, and advances work through 2, 4 and 6. Completion clears
its order and adds exactly the native Forest bit. Only the unit and
Centauri Ecology are granted by the fixture. Actual assignment and work
come from ordinary original AI turns.
[AI Former Forest contract](state_trace/ai-rival-former-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-rival-former.json)


The University growth trace records nine checkpoints and 26 native
original events on the declared farm and resource map. Population rises
from one to two, and the worked mask adds tile (14,8) while retaining the
center and earlier worked tile. The original routine reads three nutrients
and zero minerals or energy from the new tile. The city intake increases
from five to eight, and its surplus rises from three to four.
[AI city growth contract](state_trace/ai-city-growth-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-city-growth.json)

The opening production trace adds one repeat-2 original scenario and three
checkpoints. It changes only the Spartan starting mineral store from 5 to 25
before recording. In the next round one new Spartan Scout Patrol appears at
(34,20) with the city at (32,20) as its verified native home base. The city
ends with 15 minerals compared with 6 in the unmodified control, and both
select Colony Pod next. Other starting stock levels and later production
remain open. [AI production contract](state_trace/ai-opening-production-contract.md) ·
[Cases](state_trace/cases/ai-opening-production.json) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-opening-production.json)

The Design Workshop trace records one repeat-2 original scenario and nine
checkpoints. The player opens with U, selects stock Formers, opens the weapon
picker, changes the draft to Hand Weapons, and applies it. Apply selects the
existing Scout Patrol, leaving the active prototype inventory unchanged.
Cancel, reopen and Escape exercise the return and draft reset. At each
checkpoint the observer checks the captured world projection for all seven
factions and reads the 512 prototype slots. Other component controls and
preview timing remain open.
[Workshop contract](ui/design-workshop-trace.md) · [Cases](ui/cases/design-workshop.json) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop.json)

The Workshop creation trace adds one repeat-2 original scenario and eight
checkpoints. A declared Applied Physics starting-tech swap makes Laser
available. Apply creates Laser Squad in slot 64 with its prototyped flag
clear. It remains active after Done, reopening and Escape. The next draft
uses slot 65. Production and persistence to disk remain open.
[Workshop creation contract](ui/design-workshop-creation.md) ·
[Cases](ui/cases/design-workshop-creation.json) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-creation.json)

The Workshop retirement trace records one repeat-2 original scenario and
eleven checkpoints. It creates an unbuilt Laser Squad in slot 64, then
exercises the retirement prompt twice. The default Never Mind preserves the
design. Confirming Retire removes it, and reopening makes slot 64 available
for a draft again. Retirement of built or queued units remains open.
[Workshop retirement contract](ui/design-workshop-retirement.md) ·
[Cases](ui/cases/design-workshop-retirement.json) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-retirement.json)

The Workshop first-production trace records one repeat-2 original scenario
and 15 checkpoints. Apply creates Laser Squad in slot 64. The base picker
can highlight it without changing the active Colony Pod project, and OK
commits the switch. Minerals rise from 13 to 15 through MY2103. The first
Laser Squad appears at its home base in MY2104, the mineral store reaches
zero, and the prototype flag becomes true. The milestone opens, then Close
returns to the selected unit and build notification. Repeat builds, queues,
hurrying and milestone playback remain open.
[Workshop first-production contract](ui/design-workshop-first-production.md) ·
[Cases](ui/cases/design-workshop-first-production.json) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-first-production.json)

The first-city Save and Load trace records one repeat-2 original scenario and
ten checkpoints. Cancel creates no file. Confirming Save creates the declared
file without changing the observed world. Holding the Scout changes its
native order, and same-process Load restores the saved order and observed
world across all seven factions. Fresh-process loading of that case, other
save contexts and later-year state remain open.
[Save and Load contract](state_trace/save-load-contract.md) ·
[Cases](state_trace/cases/save-load.json) ·
[Original observations](state_trace/observations/smacx-gog-2.0-save-load.json)

The multiplayer setup trace records one repeat-2 original scenario and ten
checkpoints. The TCP/IP option remains selected after End. The next dialog
defaults to Host, accepts selection of Join, and Cancel returns to the main
menu. Reopening returns to default TCP/IP. Selecting Hotseat opens the New,
Scenario and Load choices, and Escape returns to the main menu. Starting a
session, connecting and exchanging game state remain open.
[Multiplayer setup contract](ui/multiplayer-setup-trace.md) ·
[Cases](ui/cases/multiplayer-setup.json) ·
[Original observations](ui/observations/smacx-gog-2.0-multiplayer-setup.json)

The Social Engineering Politics trace records two repeat-2 original cases and
15 checkpoints. Both start with 111 observed credits. With Ecology, only
Frontier is visible and clicking the Police State cell leaves the draft
unchanged. Doctrine: Loyalty exposes Police State. Reset and Cancel discard
the proposed choice. Confirm stores it and its ratings as pending while the
current model stays Frontier and energy remains 111 in Mission Year 2101.
Reopening shows the pending draft. [Social Engineering contract](ui/social-engineering-politics.md) ·
[Cases](ui/cases/social-engineering-politics.json) ·
[Original observations](ui/observations/smacx-gog-2.0-social-engineering-politics.json)

The Politics activation trace records two repeat-2 original cases and 14
checkpoints. Both cases choose Police State under Doctrine: Loyalty. Confirm
queues it at MY2101 and activates it with its ratings in MY2102. Cancel leaves
Frontier active. Both cases gain one credit to reach 112, with zero paid
upheaval cost. The observed world and all six opponent Social Engineering
records agree between the cases. Other policies, nonzero costs and timing
within the turn remain open.
[Politics activation contract](state_trace/social-politics-activation.md) ·
[Cases](state_trace/cases/social-politics-activation.json) ·
[Original observations](state_trace/observations/smacx-gog-2.0-social-politics-activation.json)

Four repeat-2 diplomacy helper scenarios record 24 action checkpoints.
Each action queries or changes a declared directed relationship mask. The
observer reads all 56 initialized slots at each checkpoint, covering 42
non-self playable pairs plus self and native-slot guards. The records retain
the query's matched mask or the changes to relationship flags and the
accompanying native counter. The live Hive case below exercises the same
relationship flags through the actual dialog. [Relationship helper contract](diplomacy/README.md) ·
[Cases](diplomacy/relationship-flags-cases.json) ·
[Original observations](diplomacy/smacx-gog-2.0-relationship-flags.json)

The Hive Commlink negotiation trace records one repeat-2 original scenario
and nine checkpoints. A declared known contact opens Yang's actual dialog.
The player declines a technology exchange, then an appeal for Centauri
Ecology, then the Treaty of Friendship. The truce bit appears in both
directions at the treaty offer and remains after the refusal and return to
the map. Technology ownership, energy and every other recorded relationship
field stay unchanged. First contact discovery, positive trade and treaty
acceptance remain open.
[Hive Commlink contract](state_trace/hive-commlink-negotiation.md) ·
[Cases](state_trace/cases/hive-commlink-negotiation.json) ·
[Original observations](state_trace/observations/smacx-gog-2.0-hive-commlink-negotiation.json)

Six repeat-2 conventional combat helper cases record 24 action checkpoints.
The original basic offense/defense calls return raw strength values and update
the native morale output slots. Fixtures cover paired units on open land with
different components and morale settings, a paired damage control, and
Soporific Gas with and without Dissociative Wave. The live Scout case below
records final odds and resolution for one fixed encounter.
[Combat helper contract](combat/README.md) ·
[Cases](combat/basic-strengths-cases.json) ·
[Original observations](combat/smacx-gog-2.0-basic-strengths.json)

The live Scout Patrol encounter adds 12 checkpoints and 42 measured
viewport rectangles. The Gaian Scout spots a staged Hive Scout at (20, 68),
opens a 12-to-7 quote, and cancels before closing the incoming call.
Proceeding the second time produces a promotion and the original First
Planetary Battle notice. The Hive Scout's row disappears by the milestone.
The observer retains native positions and state for all seven factions,
their bases and surviving units. Other combatants, seeds, and animations
remain open.
[Scout encounter contract](ui/live-scout-combat.md) ·
[Original observations](ui/observations/smacx-gog-2.0-live-scout-combat.json)

The Transcend opening adds one repeat-2 scenario with three checkpoints across
all seven factions. The original starts an additional Colony Pod per faction.
All twelve opponent units move on the first round. Production differs from
the Citizen run, alongside changes to starting locations and mineral stocks.
[Difficulty contract](state_trace/ai-difficulty-opening-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-difficulty-opening.json)

The Workshop upgrade adds one repeat-2 scenario and 23 checkpoints. A built
Laser Infantry is offered a 40-credit upgrade to the eligible Laser Squad.
Cancel preserves the unit and energy. Confirm spends 40 credits, upgrades the
same unit in place, changes the base project, and removes the old active design.
[Upgrade contract](ui/design-workshop-upgrade.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-upgrade.json)

The first two-human Hotseat round adds one repeat-2 scenario with eleven
checkpoints. The original rejects a duplicate faction, accepts Gaia and the
Hive, and hands off Gaia → Hive in MY2101 and Hive → Gaia in MY2102.
All seven factions, bases and units are observed at each in-world checkpoint.
[Hotseat contract](state_trace/hotseat-first-round-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-hotseat-first-round.json)

## Spatial evidence

Locations retain their coordinate space. World tile coordinates use the
original staggered grid. Screen rectangles use the original viewport's
top-left pixel origin and exclusive right and bottom edges. Each recording
states how it measured a location and which element families it covers.

The multiplayer setup location trace repeats the original setup case at
ten checkpoints and records 79 element locations. It measures the two modal
frames, their control fills, and observed glyphs for titles, prompts, and
sliding options. Every visible selectable row has its own location plus its
highlight state. Native hitboxes and backdrop geometry remain open.
[Multiplayer location contract](ui/multiplayer-locations.md) ·
[Original spatial observations](ui/observations/smacx-gog-2.0-multiplayer-locations.json)

The native world location census records one repeat-2 original scenario at
three checkpoints. It maps every one of the 1,600 original 44-byte tile
records to staggered x/y and a relative byte offset. The seven factions, seven
bases and seven units are linked to their observed tiles and owners.
Independent native base and vehicle flags agree at every entity location.
All six opponents move on the next normal turn, and 23 tile rows change.
Viewport geometry and object kinds beyond this native census remain open.
[Native world locations contract](state_trace/world-locations.md) ·
[Cases](state_trace/cases/world-locations.json) ·
[Original observations](state_trace/observations/smacx-gog-2.0-world-locations.json)

The Design Workshop geometry trace checks the native window and thirteen
controls at three open checkpoints. Seven action-button rectangles match
independently measured painted rectangles. Six card borders extend three
pixels beyond their native content rectangles. Closed checkpoints contain
no active Workshop controls. The recorder preserves native local, translated
client, and independently painted rectangles.
[Workshop geometry contract](ui/design-workshop-geometry.md) ·
[Original spatial observations](ui/observations/smacx-gog-2.0-design-workshop-geometry.json)

The Workshop upgrade quote location trace measures sixteen painted elements
at three checkpoints, including the shell, inset outline, panels, text,
options, selected fill, and confirmation button. Down moves the highlight
from Cancel to Confirm while the other measured bounds stay fixed.
[Upgrade quote location contract](ui/workshop-upgrade-quote-locations.md) ·
[Original spatial observations](ui/observations/smacx-gog-2.0-workshop-upgrade-quote-locations.json)

The painted world anchor trace links the first Gaian base name and selected
Scout highlight to their native entity IDs and tiles at two checkpoints in
two independent original runs. When the Scout moves east from (19, 67) to
(21, 67), its painted left edge moves 96 pixels, matching the observed
horizontal tile pitch. The painted base label and native camera remain
fixed. The capture includes all seven players, seven bases and seven units.
Other map actors and full sprite bounds remain open.
[Painted world anchor contract](state_trace/rendered-world-anchors.md) ·
[Original spatial observations](state_trace/observations/smacx-gog-2.0-rendered-world-anchors.json)

The map zoom location trace adds four checkpoints in two independent runs.
Z and two presses of X yield native zoom factors 0, 2, 0 and −2 while all
observed world state for the seven players stays fixed. The recorder measures
the base-name glyphs and Scout highlight in the same viewport at each zoom.
The first X restores both painted rectangles and the original camera fields.
[Map zoom location contract](state_trace/map-zoom-locations.md) ·
[Original spatial observations](state_trace/observations/smacx-gog-2.0-map-zoom-locations.json)

The fixed-zoom camera pan adds three checkpoints in two independent runs.
Right-edge scrolling moves the camera target from (19, 67) to (23, 67)
while every sampled world field for the seven factions stays fixed. Both
painted anchors move 192 viewport pixels to the left. C restores the
native camera and both measured rectangles.
[Camera pan contract](state_trace/map-pan-locations.md) ·
[Original spatial observations](state_trace/observations/smacx-gog-2.0-map-pan-locations.json)

The empty-tile picking trace maps two actual viewport click positions to
native targets. Click (624, 312) centers on (21, 67) and moves the base
label 96 pixels left. Click (576, 289) centers on (20, 66) and moves the
label 48 pixels left and 24 pixels down. Backspace leaves the camera in
place and C restores its first-city location. All sampled entities stay
fixed through seven checkpoints in each of two independent runs.
[Map picking contract](state_trace/map-pick-locations.md) ·
[Original spatial observations](state_trace/observations/smacx-gog-2.0-map-pick-locations.json)

The first-city HUD location trace measures 74 painted bounds across two
checkpoints in two independent runs. It includes unit and tile cards,
central panes, menu and communications buttons, turn control, minimap,
world display buttons, and campaign fields. Hold clears the active native
unit selection while the painted Scout card stays in place and gains
visible Hold text and two H flag glyphs.
[Map HUD location contract](ui/map-hud-locations.md) ·
[Original spatial observations](ui/observations/smacx-gog-2.0-map-hud-locations.json)

The Audio/Visual Preferences trace adds six checkpoints in two independent
runs. It measures 14 visible buttons, 8 checkbox rows, and 4 volume sliders
with separate native and painted bounds. Whole Unit Blinks changes when
clicked, then restores when the panel is reopened after Cancel. The Main
volume control loses painted rows during that sequence while its logical
bounds and slider value stay fixed.
[Audio/Visual Preferences contract](ui/audio-visual-locations.md) ·
[Original spatial observations](ui/observations/smacx-gog-2.0-audio-visual-locations.json)

The native Preferences tree trace reads every registered child of the
original Preferences root at five checkpoints in two independent runs.
The 35 entries include seven checkbox lists and eight nested scroll arrows.
The observer records registry indices, verified parent links, local and
viewport bounds, and inherited visibility. Escape hides the subtree while
retaining its registrations. Each open checkpoint independently matches
14 measured button rectangles to the translated native bounds. Paint
order and occlusion remain open.
[Preferences native widget tree contract](ui/preferences-widget-tree.md) ·
[Original observations](ui/observations/smacx-gog-2.0-preferences-widget-tree.json)

The Base Operations location trace covers four checkpoints and 21 painted
rectangles per open report. These include the panes, tabs, footer buttons,
production row, city and project labels, and two icons. A row click changes
the original selection code from −1 to 1024 and brightens the row outline
at fixed bounds. Escape closes the report. The observed world state for all
seven factions agrees before and after the report in both original runs.
[Base Operations location contract](state_trace/base-operations-locations.md) ·
[Original spatial observations](state_trace/observations/smacx-gog-2.0-base-operations-locations.json)

The Save and Load location trace measures 90 painted element rectangles
across five checkpoints in two independent original runs. It includes the
file selector shell, visible file rows and selection, filename field,
buttons, and the load summary portrait and text. The filename caret is
excluded from the stationary glyph and highlight bounds.
[Save and Load location contract](ui/save-load-locations.md) ·
[Original spatial observations](ui/observations/smacx-gog-2.0-save-load-locations.json)

The classic `terran.exe` menu trace adds a separate executable baseline
with five repeat-2 checkpoints. All seven main menu buttons and five map
choices have painted plate and glyph rectangles. Down moves selection to
Quick Start at stable geometry. Enter opens the map-type menu after Up
returns selection to Start Game. Escape restores the original menu.
[Classic menu location contract](ui/classic-menu-locations.md) ·
[Original spatial observations](ui/observations/smac-gog-classic-menu-locations.json)


A separate classic random-map setup trace follows Start Game to planet size
and difficulty. Eight checkpoints measure 48 button plates and 48 glyphs.
All six sizes and six difficulties have fixed locations as Large and
Specialist receive focus, then Standard and Citizen regain it. The trace
ends before difficulty acceptance.
[Classic random-map setup contract](ui/classic-random-map-setup-locations.md) ·
[Original observations](ui/observations/smac-gog-classic-random-map-setup-locations.json)


The classic Game Rules trace records the setup route and the custom panel
in two original runs. It measures all 18 checkbox rows, the list frame,
heading and three footer controls. A pointer click clears No Unity Survey
at its measured position. Cancel followed by reopen restores it. A second
click clears it, and Standard Rules restores the stock choices in place.
[Classic custom rules contract](ui/classic-custom-rules-locations.md) ·
[Original observations](ui/observations/smac-gog-classic-custom-rules-locations.json)


The classic faction and name trace records ten checkpoints across two
original runs, including five checkpoints independently matched to the
setup route. It measures all seven rows, the separate portrait and
glyph areas, the name field and footer. Moving focus to the Hive
changes profile height by three pixels at the same origin. Opening the
Gaian identity editor highlights Deirdre, and Escape restores the roster.
[Classic faction and identity contract](ui/classic-faction-identity-locations.md) ·
[Original observations](ui/observations/smac-gog-classic-faction-identity-locations.json)


The classic landing trace adds four action checkpoints after seven
independently matched setup checkpoints, all across two original runs.
It measures Planetfall, the automatically opened first-base name prompt,
the guided tour offer, and the initial Scout HUD. Accepting Gaia's Landing
and clicking the measured Close button returns to the map in MY2101.
The unseeded world and landing animation remain outside its geometry.
[Classic landing contract](ui/classic-landing-locations.md) ·
[Original observations](ui/observations/smac-gog-classic-landing-locations.json)


The seeded original Alien Crossfire landing trace verifies five frame
locations with lossless viewport sampling and matching installed pixels
in two fresh runs. It records each absolute frame origin, asset rectangle,
and the envelope of verified opaque pixels. The original first-base name
prompt occurs after all samples. The final native city remains at (19,67)
with all seven factions accounted for. Full timing and compositing remain
open.
[Seeded pod location contract](ui/seeded-pod-landing-locations.md) ·
[Original observations](ui/observations/smacx-gog-2.0-seeded-pod-landing-locations.json)

The nested Weapon picker location trace measures 92 painted element
rectangles and 75 glyph bounds across five checkpoints. It covers ten
visible roster cells, fourteen preset buttons, and twenty picker cells,
including the clipped last row. Roster and preset bounds remain stable when
the picker opens and closes.
[Nested Workshop location contract](ui/design-workshop-nested-locations.md) ·
[Original spatial observations](ui/observations/smacx-gog-2.0-design-workshop-nested-locations.json)

The Workshop disk persistence trace adds 23 matching checkpoints in two
original runs. The player creates a Laser Squad, saves, retires the
prototype, and holds the Scout. Accepting the filename for reload restores
the saved native world and the committed design while the Load summary
is still open. The design returns to the same native slot with the same
components, material quotes, and painted roster location. Other design
classes, naming edits and fresh-process loading remain open.
[Workshop persistence contract](ui/design-workshop-persistence.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-persistence.json)

The native Workshop tree trace records the window and all nine registered
children at five checkpoints in each of two independent runs. It measures
local and viewport bounds and retains two hidden button slots by ordinal.
The translated native rectangles of seven visible action buttons agree
with independent painted bounds each time the Workshop opens. Closing
hides the subtree while retaining its registrations and locations.
[Workshop native widget tree contract](ui/design-workshop-widget-tree.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-widget-tree.json)

The Chassis and Armor picker trace adds 13 checkpoints and 132 measured
rectangles in two independent runs. It covers the shared painted frame,
all nine exposed Chassis cells, fourteen Armor cells, labeled initial
options, and stable Armor silhouettes. Hover moves the brighter outline
while the draft stays on the first option. Escape and reopen restore
selection paint and geometry with all committed designs unchanged.
[Chassis and Armor picker contract](ui/design-workshop-component-locations.md) ·
[Original spatial observations](ui/observations/smacx-gog-2.0-design-workshop-component-locations.json)

The Workshop Reactor and Special Ability trace adds 18 checkpoints and
86 measured elements in two original runs. The Reactor picker exposes
four cells. Selecting its second unlabelled cell closes the picker with
Fission Plant still installed. The first ability chooser contains one
selected row. Opening the second slot instead shows the Neural Grafting
warning. Both confirm and dismiss paths are recorded without changing the
committed design or the observed world.
[Reactor and Special Ability contract](ui/design-workshop-special-locations.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-special-locations.json)

A separate Workshop fixture adds the original Neural and Integ starting
tech tokens in a private Gaian source copy. The 18 repeat-verified
checkpoints measure 195 locations while selecting High Morale and
Non-Lethal Methods. The second list omits the first selection. Cancel and
Escape retain the draft. Apply commits both flags to Trained Infantry.
The actual reopened cards and 16-mineral quote agree with the earlier view.
[Neural Grafting Workshop contract](ui/design-workshop-neural-abilities.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-neural-abilities.json)

A separate Workshop Fusion fixture adds the original Fusion starting-tech
token. Two matching runs record 16 checkpoints and 155 measured elements.
The same Scout Infantry draft shows an 8-mineral quote with Fission and a
24-mineral quote with Fusion. Hover and Escape preserve Fission. A real
Fusion selection changes the native reactor to ID 2. Apply commits it to
slot 64, and the reopened design reproduces its card and quote.
[Fusion Reactor contract](ui/design-workshop-fusion-reactor.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-fusion-reactor.json)

The Fusion production trace follows the committed Scout Infantry design
through 16 repeat-verified checkpoints and 98 painted measurements. The
original base switches the project from Formers to slot 64 with its
natural nine minerals. The separately declared stock fixture changes 9
to 23 after Hold. One real Turn Complete produces runtime unit 7 at its
native home tile (19, 67), leaves slot 64 selected and resets the stock.
The map shows both the build notice and Fusion multiplier.
[Fusion production contract](ui/design-workshop-fusion-production.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-fusion-production.json)

The Laboratory Summary location trace records five checkpoints and 129
painted rectangles in two original runs. It measures the research card,
linked technology buttons, schedule, progress meters and lower panels.
Switching Technology to Bases replaces the visible list row at stable
control locations. Switching back restores the original view. The
rendered lab accumulation agrees with the native faction counter.
[Laboratory Summary location contract](ui/laboratory-locations.md) ·
[Original observations](ui/observations/smacx-gog-2.0-laboratory-locations.json)

The first-city map GUI registry trace records the entire observed native
subtree across seven checkpoints in two independent runs. Its ten direct
children include Preferences, Workshop and Base Operations. There are 81
registered nodes before the report, 92 when it opens and 90 after Escape.
The record preserves each node's parent, location and current registry
order. Workshop changes native slot as it opens and closes. Separate paint
measurement validates known Preferences and Workshop buttons. Clipping,
paint order and unregistered elements remain open.
[Map widget tree contract](ui/map-widget-tree.md) ·
[Original observations](ui/observations/smacx-gog-2.0-map-widget-tree.json)

The independent lower HUD root has 97 registered entries across three
checkpoints in two original runs. It retains 92 direct children throughout.
World Map and Detail Map stay registered with the same native viewport
bounds. Selecting either view changes which one is visible and its
registry position. Measurements from the rendered screen agree with six
native button rectangles and give separate bounds for the World Map frame.
The observed world, active Scout and modal state stay fixed.
[Lower HUD widget tree contract](ui/lower-hud-widget-tree.md) ·
[Original observations](ui/observations/smacx-gog-2.0-lower-hud-widget-tree.json)

The first-city gameplay menu trace covers all nine visible category
menus at 13 checkpoints in two original runs. It measures 211 visible
child slots, including 170 labeled rows and 41 separators, with 134
separate right-side glyph rectangles. It records Menu reveal, category
switching, child dismissal and Menu-button dismissal while the observed
all-player state stays fixed. Command activation and other contexts
remain separate scenarios.
[Gameplay menu location contract](ui/ingame-menu-locations.md) ·
[Original observations](ui/observations/smacx-gog-2.0-ingame-menu-locations.json)

The first-city and citizen chooser trace adds six checkpoints in two
original runs. It measures 51 painted city elements, including governor
controls, resource panes, eight queue rows and the citizen portrait, and
15 painted chooser elements. Up moves focus from Doctor to Worker at the
same row locations. Cancel restores the observed city and preserves the
native specialist, project and world state.
[First-city location contract](ui/first-city-locations.md) ·
[Original observations](ui/observations/smacx-gog-2.0-first-city-locations.json)

The Social Engineering widget trace records five repeat-verified
checkpoints across the map and lower HUD registries. The open modal has
18 direct children, and six allocation arrows plus three locks belong
to the lower HUD. All 27 native control rectangles agree with independent
paint measurements. Police State preview changes the draft and registry
selection. Cancel unregisters the allocation arrows, hides the retained
locks and restores Frontier on reopening. The observed faction and world
state stay fixed.
[Social Engineering widget contract](ui/social-engineering-widget-tree.md) ·
[Original observations](ui/observations/smacx-gog-2.0-social-engineering-widget-tree.json)

The original Datalinks trace records seven checkpoints across two runs.
It measures all 16 category controls, list highlights and scrollbar
positions, two technology diagrams, and the text-line locations in Zone
of Control. History Back restores Adaptive Doctrine, then restores the
initial Zone of Control body in the Basic Concepts category with the
selected list row and scroll thumb moved. The observed world stays fixed.
[Datalinks location contract](ui/datalinks-locations.md) ·
[Original observations](ui/observations/smacx-gog-2.0-datalinks-locations.json)

The Hive diplomacy location trace repeats all nine negotiation checkpoints
and checks the live faction, relationship and world state against the earlier
independent record. It measures the Commlink, portrait popup, all 15 visible
choice rows and HUD controls. Down changes the native list selection and the
painted treaty highlight while global focus stays on Profile. The refusal
leaves the original bilateral Truce.
[Hive diplomacy location contract](ui/hive-diplomacy-locations.md) ·
[Original observations](ui/observations/smacx-gog-2.0-hive-diplomacy-locations.json)

The lower-map picking trace records eight checkpoints in two original
runs. A World Map click at (895, 650) centers the native camera on
(19, 35). The same point in Detail Map leaves the camera fixed. A second
World Map point produces target (25, 65) and shifts the painted base
label and white frame. C restores the camera after each World Map click.
The city and the other observed world entities retain their native tiles.
[Lower map picking contract](state_trace/minimap-pick-locations.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-minimap-pick-locations.json)

The original Choose Production trace records 11 checkpoints in two
runs. Each open view measures 51 locations, including five option cards,
15 blank slots and four footer buttons. The painted focus agrees with
the native selected item after keyboard and pointer inputs. Tab and
Page Down preserve the single visible page. Cancel restores the city
layout, Formers project and empty queue. All observed world and prototype
fields stay fixed.
[Choose Production location contract](ui/choose-production-locations.md) ·
[Original observations](ui/observations/smacx-gog-2.0-choose-production-locations.json)

The paired Hive acceptance trace records ten checkpoints in two original
runs. Its six shared checkpoints also match the independent refusal trace.
Accepting the Treaty opens the acknowledgment, Commerce notice and further
business choices. Both directed Treaty bits persist on return to the map.
The Gaian last-spoke field for the Hive changes from −1 to 1. All other
observed relationship and world fields stay fixed. Painted choice,
portrait, notice and focus locations are recorded.
[Hive treaty acceptance contract](ui/hive-treaty-acceptance.md) ·
[Original observations](ui/observations/smacx-gog-2.0-hive-treaty-acceptance.json)

The Energy Banks trace follows one actual turn in seven checkpoints
across two original runs. It measures 46 painted elements in each open
report, including the budget panes, five Summary rows, lower reports,
and the navigation controls. Gaian reserves increase from 11 to 12 at
the same glyph location, agreeing with the independently read native
counter. The trace retains all seven native balances and world states.
[Energy Banks location contract](ui/energy-banks-locations.md) ·
[Original observations](ui/observations/smacx-gog-2.0-energy-banks-locations.json)


The first-city Hurry trace records ten checkpoints and 78 painted locations
in two original runs. The full price is 32 credits against the Gaian stock
of 11. Opening the quote and canceling leaves the observed state fixed.
Entering and confirming a partial payment of 10 leaves one credit, adds two
minerals to Formers, and changes its displayed estimate from seven turns to
five. All rival balances stay fixed.
[First-city Hurry contract](ui/first-city-hurry.md) ·
[Original observations](ui/observations/smacx-gog-2.0-first-city-hurry.json)


Two Council traces use declared Gaian contact fixtures and record four
checkpoints each. Hive-only contact opens the all-active-players notice.
Full contact opens the Governor agenda and seven-seat ballot. Both cases
record painted and native prompt locations. Opening the ballot establishes
30 directed contacts among the six rival factions and preserves the other
observed relationship and world fields. The trace ends before a vote.
[Planetary Council location contract](ui/planetary-council-locations.md) ·
[Original observations](ui/observations/smacx-gog-2.0-planetary-council-locations.json)




The first-contact trace records seven original checkpoints and 19 guarded
native events in two runs. One ordinary Gaian Scout move reveals the
staged hidden Hive Scout and opens the Channel 10 choice. Both native
contact words remain clear until the player closes the channel. The
original establishes bilateral contact and Truce, and Commlink then
lists Yang. Both status writes, all seven factions and the visible
prompt and list positions are recorded.
[First-contact contract](state_trace/first-contact.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-first-contact.json)


The companion active first-contact trace follows the actual incoming
call through a technology exchange in eight repeat-verified checkpoints.
The Gaians gain Doctrine: Loyalty and the Hive gains Centauri Ecology.
The original records both ownership and relationship changes, then
opens a map-exchange proposal with the session still active. Painted
portrait, choice and acknowledgment locations agree in both runs.
[Active first-contact contract](state_trace/first-contact-active-channel.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-first-contact-active-channel.json)


The paired original map-exchange replies read all 1,600 native map
visibility masks. Accepting grants each participant 21 newly visible
tiles and shares starting-base visibility and reported population.
Declining preserves every mask and base report. Both routes lead to
the actual Treaty of Friendship offer with independently measured
controls and focus. The other five factions preserve their map state.
[Map exchange contract](state_trace/first-contact-map-exchange.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-first-contact-map-exchange.json)


The original Probe Team infiltration trace records eight checkpoints
and four hardware events. A declared starting Probe and position input
allow an ordinary step to open six original mission choices. Choosing
Infiltrate Datalinks sets the directed Gaian flag and opens the Hive
intelligence report. Closing it produces the mission-success and team-loss
notice. The infiltration persists after the team is removed, with all
seven treasury balances preserved.
[Probe infiltration contract](state_trace/probe-infiltration.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-probe-infiltration.json)


The companion Probe Drain Energy Reserves trace matches the original
infiltration setup and records five branch checkpoints. Choosing the
fourth mission moves five credits from Hive to Gaians. The trace measures
the result and loss notices and verifies actual debit, credit and removal
order. Both directed status words stay clear and all five uninvolved
faction balances remain fixed.
[Probe energy drain contract](state_trace/probe-drain-energy.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-probe-drain-energy.json)

The Governor election trace re-observes the full-contact Council opening
and adds four vote and result checkpoints in two original runs. It
measures Abstain and all seven leaders, both selection states, the
result seat layout and acknowledgment. The Gaians cast one vote for
Deirdre. All six rival factions vote for themselves, and Lal wins with
two votes. The map returns with Commlink open and the native tally
retained. The other observed world and relationship fields stay fixed.
[Governor vote contract](ui/planetary-governor-vote.md) ·
[Original observations](ui/observations/smacx-gog-2.0-planetary-governor-vote.json)


A separate full-price Hurry trace uses a declared 100-credit starting
bonus. It records nine original checkpoints, including the three
rendered choices and the native credit and mineral changes. Paying 32
credits funds Formers with 16 minerals and changes its estimate from
seven turns to zero. A second click on the same Hurry rectangle has no
observed effect. The project remains active when the map returns.
[Full-price Hurry contract](ui/first-city-hurry-full.md) ·
[Original observations](ui/observations/smacx-gog-2.0-first-city-hurry-full.json)

The first-city Production Queue trace records twelve checkpoints in two
original runs. It measures all eight visible queue rows and six native and
painted footer controls. Insert adds Scout Patrol, then Colony Pod. Delete
removes Scout Patrol and shifts Colony Pod to the first row. The accepted
waiting queue persists on the map while Formers and its stock stay fixed.
The blue queue focus and white option-card focus remain separately observable.
[Production Queue location contract](ui/production-queue-locations.md) ·
[Original observations](ui/observations/smacx-gog-2.0-production-queue-locations.json)


The coastal Workshop trace records 20 checkpoints and 260 measured
locations in two original runs. A declared native coast and two additional
starting technologies expose Foil. Hover and Escape preserve the infantry
choice, and clicking an unlabelled cell beside Foil keeps that design on
Foil. Applying Troop Transport and Synthmetal creates a new design slot.
Reselecting it retains chassis, armor, reactor, a 32-mineral quote, and two
cargo spaces. The following separate trace covers production and launch.
[Coastal Foil Workshop contract](ui/design-workshop-coastal-foil.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-coastal-foil.json)



The companion naval production trace records 17 checkpoints and 145
measured locations across two original runs. Choosing Transport in the
coastal city's picker binds project 68. A declared near-full mineral
fixture allows an actual MY2102 build at its home base. One movement
input launches the selected ship onto Ocean Shelf at (21,67), spends
one move, and removes it from the city's garrison while keeping its
home assignment. Paint records the ship, flag, city and cargo readout.
[Naval production and launch contract](ui/design-workshop-naval-launch.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-naval-launch.json)


A separate transport cargo trace follows real boarding and disembarkation
through ten checkpoints in two original runs. The Scout boards at Gaia's
Landing and travels east with the transport while spending no movement.
Unload activates the Scout, and a west step lands it and reselects the
ship. The cargo display moves 0/2 → 1/2 → 0/2. Native order, tile and
occupancy records and both Action rows agree.
[Transport cargo contract](ui/design-workshop-transport-cargo.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-transport-cargo.json)

The Needlejet Workshop trace adds 20 checkpoints and 234 measured
locations across two original runs. The declared DocAir and Integ
bonuses expose the aircraft and the three observed ability rows.
Hovering over Needlejet then escaping keeps Infantry. Selecting
Needlejet, applying High Morale, and committing adds a new Trained
Gun Needlejet row. Reselecting the design restores its displayed quote
and preview. The following separate trace covers initial flight and the fuel readout.
[Needlejet Workshop contract](ui/design-workshop-needlejet.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-needlejet.json)


The companion Needlejet flight trace records 20 checkpoints and 150
measured locations in two original runs. A declared near-complete
mineral stock lets the original produce the Workshop design and show
the first-air-unit milestone. Flying east and returning home leaves
the selected aircraft at its birth tile while the visible fuel drops
20 → 19 → 18 and the movement readout drops 10 → 9 → 8. The other
observed world fields stay fixed during the flight. End-of-turn refueling appears below.
[Needlejet flight contract](ui/design-workshop-needlejet-flight.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-needlejet-flight.json)


The first-city tooltip trace records five original checkpoints across
Hurry and Change in two runs. Pointer hover opens each measured white
shell, and moving away restores the original paint. Hurry's tooltip
covers the bottom 12 pixels of the visible Change button. The native
world, project, credits and modal state stay fixed through both hovers.
[First-city tooltip contract](ui/first-city-tooltips.md) ·
[Original observations](ui/observations/smacx-gog-2.0-first-city-tooltips.json)


The paired Needlejet confirmation trace measures nine checkpoints across
home and away original runs. At home, the original advances to MY2103
and restores full fuel. One tile away, the observed world retains MY2102
and the selected aircraft shows yellow 10/20 fuel. Both outcomes restore
movement. The native aircraft stays at the respective tile with the
same home. The trace records the original prompt and focus, then stops
at the measured result of the first away confirmation.
[Needlejet end-turn contract](ui/design-workshop-needlejet-refuel.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-needlejet-refuel.json)


The Main audio trace records seven original checkpoints and PCM from an
isolated virtual monitor in two runs. Main Off changes all four toggles
to Off, disconnects original playback and produces silent frames before
OK. The applied Off state survives reopening the panel. Main On reconnects
playback and restores signal before OK. Native and painted toggle bounds
and the unchanged observed world are captured alongside the sample result.
[Main audio output contract](ui/original-main-audio.md) ·
[Original observations](ui/observations/smacx-gog-2.0-original-main-audio.json)


The first-city native tree follows five checkpoints in two runs. It records
14 registered entries before the production picker, 20 while open, and
19 after Cancel. The picker stays registered but hidden afterward, and
its child buttons become effectively hidden. Twelve city controls and
four picker controls have independent native and painted rectangles.
[First-city widget tree contract](ui/base-window-widget-tree.md) ·
[Original observations](ui/observations/smacx-gog-2.0-base-window-widget-tree.json)


The original Workshop Obsolete trace records 24 checkpoints and 223
measurements for a built Laser Squad that remains the current city
project. Marking the design keeps the native row, unit and project,
while removing its production offer and clearing picker focus.
Cancel preserves the marked state. Reopening Workshop in this fixture
restores the design, and a separate explicit toggle also restores it.
[Workshop Obsolete contract](ui/design-workshop-obsolete.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-obsolete.json)


The original first-city Governor trace records ten checkpoints and the
seven control rectangles. Explore selects Colony Pod, Discover and
Build select Formers, and Conquer selects Scout Patrol in this route.
The native city setting and painted highlight agree. Turning Governor
off clears the highlight and retains the selected project. All observed
minerals, waiting queue and other world fields stay fixed.
[Governor modes contract](ui/first-city-governor-modes.md) ·
[Original observations](ui/observations/smacx-gog-2.0-first-city-governor-modes.json)

The original Probe Team Procure Research Data trace records six checkpoints
and three acknowledgment controls. Extraction increments the Hive's theft
counter for Gaia. Acknowledging the report gives Gaia Doctrine: Loyalty
and preserves Hive ownership. Acknowledging acquisition removes the Probe
Team and sets the target base's `0x40` flag. All seven treasuries and the
directed relationship status fields stay fixed. The case covers one
successful extraction and resulting team loss.
[Research data contract](state_trace/probe-research-data.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-probe-research-data.json)

The original Workshop retirement trace records nine checkpoints including the
Chief Engineer warning, its two choices and the resulting first-city display.
Dismissing the warning preserves the built Laser Squad and its active project.
Confirming disbands the squad, reclaims design slot 64 and switches its active
project to Stockpile Energy. The waiting queue was empty throughout this case.
[Built retirement contract](ui/design-workshop-built-retirement.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-built-retirement.json)

An original University AI facility trace records six all-player checkpoints
and 26 native events. University Base chooses Recycling Tanks with one
mineral stored and accumulates to 13. It switches to Formers and retains
those 13 minerals. The Recycling Tanks facility bit remains clear, and
the University treasury is stable at each of the four observed queue
changes. Four checkpoints match the independent rival Pod route.
[AI facility production contract](state_trace/ai-facility-production-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-facility-production.json)

The original Datalinks diagram trace records ten checkpoints and measures
all 16 category controls, list rows, card links, connectors, scrollbar
arrows and highlights in the exercised article view. Adaptive Doctrine's
links open Advanced Military Algorithms and Polymorphic Software. Back
restores Adaptive Doctrine from both links. The Polymorphic Software link
scrolls to its entry and retains a highlighted branch. Manual scrolling
leaves the current article and history fixed.
[Datalinks cross-reference contract](ui/datalinks-crossrefs.md) ·
[Original observations](ui/observations/smacx-gog-2.0-datalinks-crossrefs.json)

The original Workshop retirement with a populated queue records 21 checkpoints.
Confirming removes the built and waiting Laser Squads, moves the active project
to Stockpile Energy and preserves the two waiting projects in order. A direct
click reopens the city in the same year and verifies both original rows. The
trace covers all 20 queue cells, all six footer controls and the focused row.
[Queued retirement contract](ui/design-workshop-queued-retirement.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-queued-retirement.json)

Two original resignation routes record 12 checkpoints. Declining from the
original default returns to the primary menu on the map. Confirming opens a
Gaian score of 2 at MY2101 and closing that report opens the Planetary Archives
with a 0% rating. The trace locates the menu, confirmation, score and Archives
controls and measures the native modal flag. The guarded world is stable.
[Resignation and score contract](ui/resign-locations.md) ·
[Original observations](ui/observations/smacx-gog-2.0-resign-locations.json)

A separate University AI facility trace follows an ordinary original turn
from a declared near-complete Recycling Tanks project. It records five
all-player checkpoints and nine native events. University Base at `(12,8)`
adds three minerals to the staged 35, spends 36, installs Recycling Tanks and
selects Colony Pod with two minerals remaining. Nutrient, mineral and energy
intake each increase by one. The natural opening and staged mineral write
are measured separately.
[AI facility completion contract](state_trace/ai-facility-completion-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-facility-completion.json)

The original Probe Team targeted sabotage trace locates ten checkpoints
including the target picker, fortified HQ warning and loss report. Selecting
Scout Patrol production at Hive headquarters exposes a 0% chance and a -50%
modifier. Proceeding produces a compromised team report. Acknowledging it
removes the Probe Team. The Hive's two mineral fields remain at five, and its
project and facilities stay fixed. Successful sabotage and the other replies
remain open.
[Targeted sabotage contract](state_trace/probe-sabotage.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-probe-sabotage.json)

The original Social Engineering allocation trace records 13 checkpoints
and measures all six arrows, three locks, bars, captions and 18 policy and
footer controls. The Labs lock holds Labs at 50% while Psych draws from
Economy. Reset and Cancel restore native rates and preserve the lock. One
Psych click immediately after Reset reaches 20% in both repeats. OK keeps the
40/10/50 split on reopening. All six opponents' rates stay fixed.
[Energy allocation contract](ui/social-energy-allocation.md) ·
[Original observations](ui/observations/smacx-gog-2.0-social-energy-allocation.json)

The original dual-ability Needlejet trace records 31 checkpoints and measures
both Special Ability selectors, design card geometry and the original file
selectors. Air Superiority and High Morale create Trained Gun Tactical with
a 32-mineral quote. Removing High Morale creates a separate 24-mineral Gun
Tactical. Loading the earlier save removes the second design and restores the
original pair of abilities and reselected controls.
[Dual-ability Needlejet contract](ui/design-workshop-needlejet-dual-ability.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-needlejet-dual-ability.json)

The original Highest Score and Replay case repeats the affirmative resignation
prefix independently and adds 17 checkpoints. It measures six score category
and seven faction tooltips, all five ranked cells and the score panes. The
six other faction filters clear their boards. Gaians restores the populated
board. Replay 2100 has two matching painted samples. Close returns to the
main menu and clears the observed world counts.
[Highest Score and Replay contract](ui/highest-score.md) ·
[Original observations](ui/observations/smacx-gog-2.0-highest-score.json)

The original Map and Base Grid trace locates their two menu rows and records
seven checkpoints. It records every changed pixel as horizontal spans in the
observed map area, outside the declared Scout blink region. The regular grid
changes 1,820 pixels, including 477 red when Base Grid is also on. Base Grid
alone changes 473 red pixels. Turning both off restores the baseline. The
native camera and all-player world stay fixed.
[Grid locations contract](ui/map-grid-locations.md) ·
[Original observations](ui/observations/smacx-gog-2.0-map-grid-locations.json)

The original Pirates coastal trace has six all-player checkpoints and 50
native events. A Sea Escape Pod founds a second sea base at `(37,75)`. The
starting Unity Gunship makes four recorded shelf-water moves. The original
Pirates AI naturally selects Transport Foil. A separate declared mineral
increase enables an early build at `(2,76)`. The new Foil spends movement and
changes orders while remaining at its home base. The affected water route is
outside Gaian visibility. A longer natural run diverged and is recorded as
limited evidence in the contract.
[Pirates naval contract](state_trace/ai-pirate-naval-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-pirate-naval.json)

The original Base Locator trace measures all six controls and 13 checkpoints.
Sort: Size adds the one city's population to the selected row. Zoom returns
from `(29,57)` to Gaia's Landing at `(19,67)` and opens its city window. OK
recenters and stays on the map. Cancel leaves the camera panned away. The
trace measures original minimap bounds, city labels and the native city
registry and controls reached by Zoom.
[Base Locator contract](ui/base-locator-locations.md) ·
[Original observations](ui/observations/smacx-gog-2.0-base-locator-locations.json)

Two original individual Upgrade Unit routes record 14 checkpoints and
191 measured viewport elements. The 40-credit upgrade offers a single
acknowledgment at 14 credits. At 114 credits, declining preserves the unit.
Confirming through Ctrl+U costs 40, upgrades the same unit in place, spends
its remaining movement and paints Already Moved. The original queued project
and both unit designs remain available.
[Individual upgrade contract](ui/design-workshop-individual-upgrade.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-individual-upgrade.json)

The original Landmarks trace has 22 checkpoints. An active-unit map click
pans the camera while keeping the command cursor on the Scout tile. View
Map lets the same click move the cursor to `(21,67)`. Naming that landmark,
declining erasure, and confirming erasure all have original painted and
native evidence. Loading restores the native marker at the Load Summary
and its original label position after OK. All 1,600 tile records and the
all-player world stay fixed.
[Landmark locations contract](ui/landmark-locations.md) ·
[Original observations](ui/observations/smacx-gog-2.0-landmark-locations.json)

The original Peacekeeper AI Road and Solar Collector trace records seven
all-player checkpoints and 34 native events. A declared starting Former
moves to `(15,59)` and selects and completes a Road. It then selects Solar
Collector and progresses through work values 2, 4 and 6 before completion.
The original clears both completed orders and preserves the Farm and Road.
The tile stays outside Gaian visibility throughout this route.
[AI infrastructure contract](state_trace/ai-rival-infrastructure-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-rival-infrastructure.json)

The separate classic original Workshop trace records ten checkpoints
and 914 viewport measurements. It covers first-use Tour and Continue,
the 10 roster cells, 14 presets, three original choices across 20 Weapon
picker cells, draft changes, Cancel, reopen and Done. Selecting Colony
Module shows a Colony Pod at 30 minerals. Cancel and reopening restore
Scout Infantry at 10. The trace observes paint in the classic binary.
[Classic Workshop contract](ui/classic-workshop-locations.md) ·
[Original observations](ui/observations/smac-gog-classic-workshop-locations.json)

The separate classic first-city trace independently matches the original
landing prefix and adds six checkpoints. It measures the city Tour message
and pointer, the city controls, all eight queue rows and all 20 production
picker cells. The five classic options include Formers and Stockpile Energy.
Clicking Stockpile Energy changes focus and Cancel preserves the displayed
Formers project. City OK restores the original map HUD.
[Classic city production contract](ui/classic-city-production-locations.md) ·
[Original observations](ui/observations/smac-gog-classic-city-production-locations.json)

The original Hive AI Mine trace records 11 all-player checkpoints and 50
native events. A declared starting Former moves to `(2,2)`, where the
original adds a Road before selecting Mine. Native work rises from 2 to 14
before Mine completion at MY2111. The original clears the order and work
and preserves the Farm and Road. The Mine's rendered bounds are unobserved.
[AI Mine contract](state_trace/ai-rival-mine-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-rival-mine.json)

The separate classic Social Engineering trace records 28 checkpoints.
It locates the first-use guide, policy and modifier grid, ratings, faction
icons and every allocation control in the observed views. Reset and Cancel
restore the starting rates and retain the Labs lock. OK keeps edited values.
An actual original save and load restores the 50/10/40 split after the
player separately commits 50/0/50. The classic evidence is painted and
verified through the game's save interface.
[Classic allocation contract](ui/classic-social-locations.md) ·
[Original observations](ui/observations/smac-gog-classic-social-locations.json)

The separate classic first-turn trace adds six checkpoints after the
independently repeated landing. Turn Complete shows the Operations Director
warning, with Cancel selected. Accepting that default keeps MY2101. Choosing
Yes and pressing OK advances the original displayed year to MY2102. Both
choices, the warning frame and the painted campaign and Scout readouts
have measured coordinates.
[Classic first-turn contract](ui/classic-first-turn-warning.md) ·
[Original observations](ui/observations/smac-gog-classic-first-turn-warning.json)

The classic Workshop stock Apply trace records 14 checkpoints and
measures the production picker, Workshop and resulting city views. Apply
matches the 30-mineral Colony Pod draft to the original `* Colony` design.
Done returns to the picker with Formers focused. Choosing Colony Pod and
pressing OK changes the city project. Reopening and canceling preserve it.
[Classic stock Apply contract](ui/classic-workshop-stock-apply.md) ·
[Original observations](ui/observations/smac-gog-classic-workshop-stock-apply.json)

The original Pirates Sea Former trace records five all-player checkpoints
and 33 native events. On the declared coastal map, the source-granted Sea
Former sails from `(2,76)` to `(2,78)`. The original selects Kelp Farm and
works through values 2, 4 and 6 before completion. The Kelp Farm bit is the
only change to the observed tile items. The tile stays outside Gaian visibility.
[Pirates Kelp Farm contract](state_trace/ai-pirate-kelp-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-pirate-kelp.json)

The classic Warning and Map Preferences trace records 13 checkpoints and
locates all 17 warning choices across two pages plus eight Map Preferences
choices. Cancel preserves the Gaia's Landing label. OK hides it, and a
second OK restores the label to its original position in each run. The
absolute label height varies across generated maps, so the published label
rectangle uses its initial glyph origin. The other viewport bounds are exact.
[Classic Map Preferences contract](ui/classic-map-preferences.md) ·
[Original observations](ui/observations/smac-gog-classic-map-preferences.json)

The classic Energy Banks and Laboratory reports trace adds nine checkpoints
at MY2101. It measures both reports, their footer navigation, the Technology
and Bases tabs, and the Centauri Ecology and Centauri Empathy links in both
directions. Each run verifies its own visible reserves, yields and research
forecast through navigation. The native classic state remains unobserved.
[Classic HQ reports contract](ui/classic-hq-reports.md) ·
[Original observations](ui/observations/smac-gog-classic-hq-reports.json)

The original Pirates founding trace adds 38 native events and independently
repeats the first two all-player naval checkpoints. A Sea Escape Pod travels
through `(1,75)`, wraps to `(39,75)`, and reaches `(37,75)`. The original appends
Port Svensgaard before consuming its Pod. It immediately compacts the existing
Unity Gunship into the vacated slot. The exposed movement is measured in
native world coordinates. The route is outside Gaian visibility.
[Pirates sea founding contract](state_trace/ai-pirate-sea-founding-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-pirate-sea-founding.json)

The original classic Laser Squad design trace records 18 checkpoints and
measures the cards, picker, draft and original city availability. On a
declared Applied Physics input, Apply creates a 20-mineral Laser Squad.
The original retains `1. Laser` on reopen and offers Laser Squad in city
production while Colony Pod stays active. Estimated build times vary
with generated terrain. Their vertical glyph locations are recorded.
[Classic Laser Squad contract](ui/classic-workshop-laser.md) ·
[Original observations](ui/observations/smac-gog-classic-workshop-laser.json)

The classic Preferences and Gamma trace has ten checkpoints. It locates
all visible Basic, Advanced, Automation and Audio/Visual options, with
four audio toggles and each slider's arrows, thumb and track. The original
Gamma right arrow moves the preview from 1.000000 to 1.010000 and changes
five sampled grayscale values. Cancel restores the original preview and
returning to the map restores the captured HUD.
[Classic Gamma contract](ui/classic-preferences-gamma.md) ·
[Original observations](ui/observations/smac-gog-classic-preferences-gamma.json)

The classic Tutorial Messages trace has two repeated routes and 20
checkpoints. Cancel after unchecking Tutorial Messages preserves the first
City Tour and Workshop Tour overlays. OK keeps the option unchecked.
First access then opens the same measured City and Workshop windows reached
by dismissing the original guides. The trace records the checkbox and
both guide locations, as well as the restored MY2101 map HUD.
[Classic Tutorial Messages contract](ui/classic-tutorial-preference.md) ·
[Original observations](ui/observations/smac-gog-classic-tutorial-preference.json)

The stock original Morgan Free Market trace records 13 native events and
four all-player checkpoints. Original Morgan Industries at `(37,53)`
acquires Industrial Economics. Morgan queues Free Market, pays 24 credits
and keeps Simple current through that turn. The next owner upkeep activates
Free Market and clears the payment ledger. Original selection scoring is
outside the observed fields.
[Morgan Free Market contract](state_trace/ai-morgan-free-market-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-morgan-free-market.json)

The classic Base Operations report adds 13 checkpoints and measures its
five tabs, seven Governor controls and eight Best Bases rows. Select All
highlights the city row. Clicking that row separately draws the Base Locator
outline. A double-click opens Gaia's Landing through its original Tour.
Leaving the city restores its selected report state at MY2101.
[Classic Base Operations contract](ui/classic-base-operations.md) ·
[Original observations](ui/observations/smac-gog-classic-base-operations.json)

The classic Base Locator preference trace has 16 checkpoints. It pans
from the measured initial capital label, opens Gaia's Landing through
Locate Base and restores the original label position on city exit. The
same visible outcome occurs after confirming and reopening the original
`Zoom-to-base doesn't recenter map` checkbox. Both measured routes use
the same within-run minimap target. Other Zoom entry points remain open.
[Classic Locator preference contract](ui/classic-base-locator-preference.md) ·
[Original observations](ui/observations/smac-gog-classic-base-locator-preference.json)

The classic original Laser Squad production trace records 17 checkpoints
through actual first prototype completion at MY2103. From starts with two
displayed net minerals, two ordinary turns build the new 2-1-1 unit. The
trace measures the production picker, milestone, gallery, build notice, first
unit guide and selectable unit. Workshop then reports Prototype Complete,
one active and one in production.
[Classic Laser production contract](ui/classic-workshop-laser-production.md) ·
[Original observations](ui/observations/smac-gog-classic-workshop-laser-production.json)

Two original AI maintenance cases record ten all-player checkpoints and
54 native events. A declared Recreation Commons at the Hive retains its
fee quote during the first round and debits one credit at the following
upkeep. The stock control keeps that credit. The faction-granted Hive
Perimeter Defense and University Network Node charge zero in this route.
[AI maintenance contract](state_trace/ai-facility-maintenance-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-facility-maintenance.json)

The classic Military Command Nexus trace records 12 checkpoints and
measures all five filters. Land shows Scout Patrol, Naval and Air show
empty rows, Non-Combat shows Formers, and All restores both. Select All
highlights the two rows. Cancel Orders on the ready Scout leaves its
state fixed. Closing restores the observed Scout HUD at MY2101.
[Classic Military Nexus contract](ui/classic-military-nexus.md) ·
[Original observations](ui/observations/smac-gog-classic-military-nexus.json)

The classic built Laser Squad retirement trace records 11 checkpoints.
The original Chief Engineer warning says one unit will be disbanded.
Dismissing it preserves the active unit and project. Confirming clears the
unit and design, frees Slot #1, switches to Stockpile Energy and removes
Laser Squad from production choices. The measured treasury and eight
empty queue rows stay fixed at MY2103.
[Classic Laser retirement contract](ui/classic-workshop-laser-retire.md) ·
[Original observations](ui/observations/smac-gog-classic-workshop-laser-retire.json)

Two original Hive psi encounters record six all-player checkpoints and
30 native events. The declared starting worlds differ in the Scout's
damage. The original evaluates the same `(2,6)` tile with matching
strength values. At damage 6, the Hive Mind Worms return to base. At
damage 9, they attack, remove the Scout and survive. The trace keeps all
56 directed relationship slots.
[Hive psi encounter contract](state_trace/ai-hive-psi-attack-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-hive-psi-attack.json)

The damage-9 original battle presentation adds six event-aligned location
checkpoints for all seven factions. The camera reaches `(2,6)` by the Scout
removal event. At that frame both faction portraits, unit cards and the
painted DESTROYED notice are visible. Both painted card outlines agree with
translated native rectangles. The battle HUD stays through the University
turn entry and clears by MY2102. Individual strikes, scoring and combat audio
remain open.
[Hive psi presentation contract](state_trace/ai-hive-psi-presentation-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-hive-psi-presentation.json)

The classic Secret Project and Satellite Survey trace records 20 checkpoints.
Selecting The Weather Paradigm in the original city adds an Under Construction
row. Selecting it exposes the description and original locator marker.
Satellite Summary shows its unmet prerequisite. Orbital Attack opens a globe
and two empty target panes. Returning preserves the project and clears the
selected row. Completion and orbital attacks remain open.
[Classic project and orbital reports contract](ui/classic-project-orbital-reports.md) ·
[Original observations](ui/observations/smac-gog-classic-project-orbital-reports.json)

The classic Workshop Obsolete trace follows a completed Laser Squad through
19 checkpoints. Marking the design hides it from production choices and
preserves the built unit and active project. Reopening Workshop restores the
normal roster entry. Applying a marked design retains the obsolete status,
and toggling it again restores the focused picker entry. The trace measures
roster cards, buttons, visible preview text, the selected unit HUD and all
20 cells in each measured picker.
[Classic Workshop Obsolete contract](ui/classic-workshop-laser-obsolete.md) ·
[Original observations](ui/observations/smac-gog-classic-workshop-laser-obsolete.json)

The classic capital right-click trace records 16 checkpoints, including the
option change, all 21 simple rows and all 24 detailed rows, Zoom to Base,
and the restored simple menu. The menu rows use relative bounds because the
initial capital label height varies. The individual runs retain the original
absolute pointer and menu positions.
[Classic capital context-menu contract](ui/classic-context-menu-locations.md) ·
[Original observations](ui/observations/smac-gog-classic-context-menu-locations.json)

Two classic gameplay menu cases record 15 checkpoints. The detailed sweep
measures nine catalogs of commands, labels, separators and shortcuts. A
second case reaches the original Simple Menus announcement and measures its
controls. The simplified catalogs and command effects have separate gaps.
[Classic gameplay menu contract](ui/classic-menu-modes.md) ·
[Original observations](ui/observations/smac-gog-classic-menu-modes.json)

The classic Scenario Editor trace records 28 checkpoints. It follows both
warning replies, enabled and disabled menu rows, 25 tool cells, six brush
swatches, ten brush choices and the two topology notices. Radius 3 persists
through a canceled switch to Cross. The original reports separate Flat and
Round notices while the painted editor status continues to read Round.
Native topology, paint/undo and map file round trips remain open.
[Classic Scenario Editor contract](ui/classic-scenario-editor.md) ·
[Original observations](ui/observations/smac-gog-classic-scenario-editor.json)

The classic Hotseat trace records 25 new checkpoints after reproducing the
classic main menu. It measures the full transport chooser, two local players,
the duplicate-faction warning, two real Hold orders, and the covered handoff
screens for Gaians MY2101, Hive MY2101 and Gaians MY2102. The black map,
password entry field and two handoff controls are measured. Online play remains open.
[Classic Hotseat first-round contract](ui/classic-hotseat-first-round.md) ·
[Original observations](ui/observations/smac-gog-classic-hotseat-first-round.json)

The protected classic Hotseat save/resume route adds 27 checkpoints after the
matched opening. Save and Exit writes a private original save and terminates
the original process. A fresh load restores Deirdre's covered MY2102 screen.
Wrong input leaves the cover up and reselects the masked field. Correct input
reveals Gaia. Both Scouts retain their Hold orders after the reload. The
cover, selectors and HUD geometry are measured.
[Classic Hotseat save/resume contract](ui/classic-hotseat-save-resume.md) ·
[Original observations](ui/observations/smac-gog-classic-hotseat-save-resume.json)

Two classic individual upgrade cases record 27 checkpoints. The 30-credit
Scout-to-Laser quote offers only acknowledgment when underfunded. With the
declared starting reserve grant, declining preserves the Scout and treasury.
Confirming spends exactly 30, creates a second Laser Squad, and opens the
original upgrade guide. The same city project and empty waiting queue persist.
The Workshop displays two active units and one in production.
[Classic individual upgrade contract](ui/classic-workshop-individual-upgrade.md) ·
[Original observations](ui/observations/smac-gog-classic-workshop-individual-upgrade.json)

The original Hive capture trace records seven all-player checkpoints and 16
native events through MY2103. University Base changes owner at `(12,8)` and
its population drops from two to one. The Headquarters disappears and the
Network Node remains. Hive credits rise by 20 during the transfer. The
Security Chief notice and all four respawned University units are observed
before the capture returns. Defended capture and the credit breakdown remain open.
[Hive capture and University restart contract](state_trace/ai-base-capture-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-base-capture.json)

The paired Do or Die capture adds seven all-player checkpoints and 14 native
events. The original Custom Rules control changes one rule. The Hive still
captures the same base and receives the same credits during transfer. The
University gets no replacement units or turns and remains inactive at MY2103.
The Security Chief's changed two-line message is measured against its fixed
caption, illustration and OK button.
[Original Do or Die capture contract](state_trace/ai-base-capture-elimination-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-base-capture-elimination.json)

The classic Scenario Editor value trace records 35 checkpoints and every
faction selection and treasury summary rectangle. The Gaians keep their
startup reserve after Cancel, gain the declared value 42 after OK, and
retain it while the Hive is independently set to 31. The other five
readbacks stay fixed. Mission year stays 2101 after Cancel and reads 2117
in the HUD and reopened editor after OK.
[Classic Scenario Editor numeric contract](ui/classic-scenario-values.md) ·
[Original observations](ui/observations/smac-gog-classic-scenario-values.json)

The classic bulk Workshop upgrade records 30 checkpoints. A normal build
and original Hurry create a second Scout Patrol. The Workshop quote scales
from 30 for one Scout to 60 for two. Declining preserves the two units, and
confirming charges exactly 60. The stack shows three Laser Squads. The city
shows a new Laser Squad project with an empty waiting queue, and the reopened
Workshop independently displays three active and zero in production.
[Classic bulk upgrade contract](ui/classic-workshop-bulk-upgrade.md) ·
[Original observations](ui/observations/smac-gog-classic-workshop-bulk-upgrade.json)

The classic map file trace records 23 checkpoints. It measures the Windows
Save Map dialog and classic in-game Load Map selector. Cancel leaves both
private file state and the selected Scout unchanged. Saving produces a
private original map. Loading clears the unit and occupant paints at
MY2101. The original resave differs as a complete file and preserves the
first four bytes of each of the 3,200 recorded tile records.
[Classic map file contract](ui/classic-map-file.md) ·
[Original observations](ui/observations/smac-gog-classic-map-file.json)

The paired original ecology trace records 13 all-player checkpoints and
20 native events. Both cases share the same revealed tile. A declared
high-damage input to the original MY2102 ecology step grows fungus on one
of 1,600 cells at `(20,62)`. The zero-damage control grows none. The original
Book of Planet cover and story, Operations Director warning, map banner and
Xenofungus tile label have measured locations. Natural damage calculation
and audio remain open.
[Original ecology bloom contract](state_trace/ecology-bloom-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ecology-bloom.json)

Two original outbreak cases record 18 all-player checkpoints and 24 native
events. Both produce fungus at the same tile under the shared high-damage
input. The declared clean-minerals setting 5 yields no wildlife, while 6
creates a neutral Fungal Tower and then Mind Worms at `(20,62)`. The trace
measures the shared warning, both interlude paths and final Xenofungus label.
Neutral sprites and general thresholds remain open.
[Original ecology outbreak contract](state_trace/ecology-outbreak-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ecology-outbreak.json)

The original neutral-turn follow-up records three new settled checkpoints
and 36 native events after the matched outbreak. The Mind Worms move through
`(20,62)`, `(21,61)` and `(22,60)`, spending three movement thirds per turn.
The Fungal Tower stays on the bloom tile. The trace separates native planning
from position writes and measures the year, selection and Xenofungus HUD.
Other destinations, combat and audio remain open.
[Original neutral-turn contract](state_trace/ecology-neutral-turn-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ecology-neutral-turn.json)

The classic Scenario Editor movie selector records 19 checkpoints and all
33 original titles across four scrolled views. It measures row and focus
locations, scroll controls, OK and Cancel. Cancel returns to the editor map
and reopening restores the initial highlight. Two installed movie selections
reached a Wine error window. Video playback, frames, skip and audio remain open.
[Classic movie selector contract](ui/classic-movie-selector.md) ·
[Original observations](ui/observations/smac-gog-classic-movie-selector.json)

The original Workshop research trace records 47 checkpoints with both
unit-design automation settings enabled. Applied Physics makes Laser
available and changes the uncommitted draft. The roster gains no design
until Doctrine: Mobility completes. Recon Rover and Scout Rover then appear
in the original roster and production picker, and Unity Mining Laser is
marked obsolete. Declining the proposal keeps both rovers available while
the city's Formers project and empty waiting queue persist.
[Original research and Auto Design contract](ui/design-workshop-research-auto-design.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-research-auto-design.json)

The paired Auto Design off route adds 42 checkpoints. The committed setting
survives reopening and Auto-prune stays enabled. Both research completions
and component availability agree with the enabled route. After Doctrine:
Mobility, the original goes directly to the research chooser. Neither rover
appears, and Unity Mining Laser retains its original status. Cancel discards
the uncommitted Laser Squad draft and preserves Formers and the waiting queue.
[Original Auto Design off contract](ui/design-workshop-research-auto-design-off.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-research-auto-design-off.json)

The classic faction diplomacy editor records 36 checkpoints. It measures
all seven actor choices, each observed partner row, 13 relationship boxes
and the Commlink. Setting Commlink and Treaty for the Gaians toward the
Hive also marks the reverse view and shows Treaty beside Yang. Clear from
the Hive view removes both marks and the status. The University remains
separate throughout the measured edit.
[Classic faction diplomacy contract](ui/classic-scenario-diplomacy.md) ·
[Original observations](ui/observations/smac-gog-classic-scenario-diplomacy.json)

The original Workshop Exit trace records 21 checkpoints from matching
Laser Squad drafts. Cancel leaves the roster and city options unchanged.
Done commits the unprototyped design in slot 64 and adds a three-turn
production offer. Opening and canceling that offer preserves Colony Pod,
13 stored minerals and the empty queue. The committed card is visible again
when Workshop reopens.
[Original Workshop Done and Cancel contract](ui/design-workshop-done-cancel.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-done-cancel.json)

The classic editor rockiness route records 37 checkpoints and two actual
original exports of a loaded flat map. Place at Cursor changes the picked
tile to Rolling & Arid and its exported rockiness field is the sole changed
one of 3,200. The measured Undo and Redo actions leave that tile's readback
at Rolling. Remove at Cursor restores Flat & Arid and the sampled fields
of all tiles. Both reads use the same tile and displayed elevation per run.
[Classic rockiness contract](ui/classic-map-rockiness.md) ·
[Original observations](ui/observations/smac-gog-classic-map-rockiness.json)

The classic Faction Personality and Strategy route records 33 checkpoints.
Both original choosers expose seven factions. The trace measures all 11
Personality and 13 Strategy controls. For the Hive, Explore and Lots of
Terraformers follow distinct Cancel, OK, reopen and restore actions.
The repeated readback verifies same-session persistence. Save durability
and effects on AI decisions remain open.
[Classic faction personality and strategy contract](ui/classic-faction-personality-strategy.md) ·
[Original observations](ui/observations/smac-gog-classic-faction-personality-strategy.json)

The original affirmative Auto Design proposal adds ten checkpoints after
the matched research and prompt. Yes opens Workshop on committed Recon
Rover. The first Cancel presents committed Scout Rover and the second
opens the pending research goals. Both centered previews quote 16. The
city retains both two-turn offers and its Formers project after the route.
[Original affirmative proposal contract](ui/design-workshop-auto-design-proposal-yes.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-auto-design-proposal-yes.json)

The classic Scenario Victory route records 38 checkpoints and measures all
13 original conditions and seven parameter fields. Separate Cancel, OK and
restore paths verify the selected flags. The victory objective count follows
9,999, canceled 123, committed 234 and restored 9,999. Reopening each dialog
verifies the visible state and the original campaign stays at MY2101.
Actual victory evaluation remains open.
[Classic scenario victory contract](ui/classic-scenario-victory.md) ·
[Original observations](ui/observations/smac-gog-classic-scenario-victory.json)

The live original auto-designed Recon Rover build adds 17 checkpoints.
Gaia's Landing chooses the already prototyped slot 64, then spends two
ordinary turns with mineral stock 14, 15 and 0. The original unit is born
at its home base `(19,67)` with two moves. Both Rover production options
and the empty waiting queue persist. The same turn's Doctrine: Flexibility
and three automatic naval proposals also have measured original locations.
[Original auto-designed Recon Rover build contract](ui/design-workshop-auto-recon-production.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-auto-recon-production.json)

Two original Eco Damage computation cases record eight all-player
checkpoints and 28 native events. With the same declared worked terrain
and mineral context, Centauri Preserve lowers the final intermediate
pressure from 39 to 20. Both branches return and display zero Eco Damage.
The original city readout and 21 worked-radius locations are measured.
Other facility effects and later accumulation remain open.
[Original Eco Damage computation contract](state_trace/ecology-compute-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ecology-compute.json)

The positive Eco Damage follow-up records eight all-player checkpoints and
14 native events. The original Scenario Editor grants Advanced Subatomic
Theory and the original ranking value reaches four. In the same worked-city
context the next normal turn computes and displays damage one, and the ecology
accumulator grows from zero to one. The trace measures the original technology
grant, breakthrough and red Eco Damage readout. The observed run has no bloom.
[Original positive Eco Damage contract](state_trace/ecology-positive-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ecology-positive.json)

The classic Edit Technology route records 45 checkpoints. The original
Player chooser and scroll controls expose 23 technology rows and visible
status. Granting Applied Physics shows the original breakthrough, adds
Laser to the Workshop picker and changes the draft to Laser Squad.
Revocation restores the original status, Scout Infantry draft and stock
weapon choices. Both changes survive reopening in the same session.
[Classic technology editor contract](ui/classic-scenario-technology.md) ·
[Original observations](ui/observations/smac-gog-classic-scenario-technology.json)

The paired original Auto-prune off route adds 45 checkpoints while leaving
Auto Design enabled. The setting survives reopening. Both Rover designs
and the original proposal still appear after Doctrine: Mobility. Unity
Mining Laser retains its previous status for the Gaians, which is the sole
prototype-table difference. Both Rover offers, Formers and the empty queue
agree with the enabled baseline.
[Original Auto-prune off contract](ui/design-workshop-research-auto-prune-off.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-research-auto-prune-off.json)

The classic scenario file route records 47 checkpoints. The original Save
selector writes a private version-86 scenario after a separate Cancel leaves
it absent. Canceling Load preserves the reset live values. Confirming the
original Load restores the technology-objective flag and count 234, while
MY2101 and the Scout remain visible. Map and Information keep their toolbar
locations and the Terrain side control disappears after Load.
[Classic scenario file contract](ui/classic-scenario-file.md) ·
[Original observations](ui/observations/smac-gog-classic-scenario-file.json)

The classic Create Unit route records 24 checkpoints, 16 design rows,
eight faction choices including Aliens and seven morale choices. The
original Cancel preserves the stack. Confirming adds and selects Formers
at Gaia's Landing with one move and No Orders. Clicking the two unit
cards changes selection while the measured tile stays fixed.
[Classic Create Unit contract](ui/classic-scenario-create-unit.md) ·
[Original observations](ui/observations/smac-gog-classic-scenario-create-unit.json)

The original Workshop hover route records 48 checkpoints across 40 sampled
pointer targets. It measures seven action tips, the shared preset advice,
replacement during direct pointer movement and clearing on leave and close.
A scoped original audio read records a signal on Cancel hover entry and
silence before entry and after leaving with Music and Voice disabled.
[Original Workshop tooltips contract](ui/design-workshop-tooltips.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-tooltips.json)

The classic Special Scenario Rules case records 29 checkpoints and all 15
rule rows. The original Cancel discards the draft and OK persists the paired
restrictions on reopening. In normal map mode, the HQ menu omits Social
Engineering and the city production chooser offers four projects without
Colony Pod. All 20 cells, Formers focus, original Cancel and the return to
map are measured.
[Classic special scenario rules contract](ui/classic-scenario-rules.md) ·
[Original observations](ui/observations/smac-gog-classic-scenario-rules.json)

Two original sea-level cases record nine all-player checkpoints and seven
native events. A declared schedule progresses to the original trigger. Sea
level changes from zero to one and exactly three of 1,600 native tile records
switch to Ocean Shelf. The selected lowland's readback changes from Elev: 10m
and Endangered to Depth: 37m. The original Chief Planetologist alert and OK
are measured. The working-city readback changes assignment without growth.
[Original sea-level turn contract](state_trace/sea-level-turn-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-sea-level-turn.json)

The classic Edit Unit case records 38 checkpoints. It measures seven flags,
six main controls, three data fields, eight owner and two home choices, and
seven morale choices. Cancel discards the Objective, Moves Expended and
Hardened drafts. Confirming Hardened changes the original Scout readout and
extends both green flag bounds. Restoring Very Green restores those bounds
while the same stack and tile stay selected.
[Classic Edit Unit contract](ui/classic-scenario-edit-unit.md) ·
[Original observations](ui/observations/smac-gog-classic-scenario-edit-unit.json)

The original Workshop chassis eligibility trace records 28 checkpoints.
Infantry offers Non-Lethal Methods for Cost 1 and the Needlejet picker has
three other rows. Switching the same Infantry draft to Needlejet clears the
native ability flag. Returning to Infantry exposes the offer again. The
original Apply commits Police Infantry after the legal selection, and the
card persists on reopening.
[Original chassis eligibility contract](ui/design-workshop-police-chassis-eligibility.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-police-chassis-eligibility.json)

Two original falling-sea cases record nine all-player checkpoints and seven
native events. At the declared original trigger, sea level drops from zero
to minus one and three declared shelf tiles emerge. The selected tile changes
from Ocean Shelf at 38m depth and Endangered to Flat & Arid at 10m elevation.
The Chief Planetologist alert, OK and resulting tile readout are measured.
The city records its original labor and nutrient changes after emergence.
[Original falling-sea contract](state_trace/sea-level-fall-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-sea-level-fall.json)

The classic Vehicle Data case adds nine checkpoints after the seven already
captured on the Moves Expended edit path. Confirming a value of two changes
the original Scout's HUD to zero and one-third moves. The original Data panel
reads the saved value back as two. Restoring zero returns the HUD to one move
on the same tile, with the other two Data fields and the stack preserved.
[Original Moves Expended contract](ui/classic-scenario-edit-moves.md) ·
[Original observations](ui/observations/smac-gog-classic-scenario-edit-moves.json)

The Workshop ability-slot case records 28 checkpoints. Each picker omits
the ability assigned in the other slot. Clearing or replacing one slot
preserves the other. The original Apply restores the High Morale then
Non-Lethal Methods display order for the reversed draft, while preserving
both native flags and the 16-mineral quote. Reopening confirms the order.
[Original ability-slot contract](ui/design-workshop-second-ability-eligibility.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-second-ability-eligibility.json)

The two flooded-city cases record ten all-player checkpoints and thirteen
native events. The sea rises around Gaia's Landing in both cases. A city
with no Pressure Dome drops from six citizens to three before the original
installs an emergency Dome. The city with a preinstalled Dome retains six.
Both cities and their resident Scout survive. The warning, submerged tile,
facility list and three or six citizen portraits have measured locations.
[Original flooded-city contract](state_trace/flooded-city-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-flooded-city.json)

The classic Scout Home case records 28 checkpoints through assignment,
support roster and restoration. Confirming Gaia's Landing in the original
Home dialog adds one Scout icon to Forces Supported. Opening that icon
shows the same Scout, its home, one move and No Orders. Restoring None
empties the roster and restores Independent on the map, with the same
stationed stack, selected tile and visible mineral strip.
[Original Scout home contract](ui/classic-scenario-edit-home.md) ·
[Original observations](ui/observations/smac-gog-classic-scenario-edit-home.json)

The original Workshop queued upgrade case records 30 checkpoints. The
confirmed 40-energy bulk upgrade converts the same fielded unit, its active
project and two matching waiting projects. An intervening Scout Patrol stays
in place. The Workshop immediately reports zero in production while the
city displays the three upgraded references. The city retains the queue
through its next turn and the original research-priority dialog.
[Original queued upgrade contract](ui/design-workshop-queued-upgrade.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-queued-upgrade.json)

The classic Damage Incurred case records 29 checkpoints on the same Scout.
The original stores five and paints yellow 50% with shortened unit and
stack bars. It also stores ten and eleven, painting red 100% with no
colored bar for either value. Confirming zero removes the damage line and
restores both green bars. The Scout remains selected with one move across
the same-turn edits.
[Original damage edit contract](ui/classic-scenario-edit-damage.md) ·
[Original observations](ui/observations/smac-gog-classic-scenario-edit-damage.json)

The paired occupied-shore cases record eleven all-player checkpoints and
ten native events. Below the original sea-rise threshold, the Scout, Farm
and Road remain. When the sea rises, the game clears the two improvements,
removes the Scout and clears its vehicle item bit before classifying the
tile as Ocean Shelf. The other six units and all seven bases and players
remain. The case measures the warning and both original tile readouts.
[Original flooded-shore contract](state_trace/flooded-shore-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-flooded-shore.json)

The classic stock Explore & Expand case records seventeen checkpoints.
It measures the four title Scenario choices, load cancellation, ten stock
folders, both filename paint phases, the original briefing and the playable
map. The keyboard and HQ show the same four victory, four sudden-death and
one achieved objectives. Keyboard dismissal returns straight to the map.
The HQ route restores the root gameplay menu before Menu returns to the map.
[Original stock Scenario contract](ui/classic-stock-scenario.md) ·
[Original observations](ui/observations/smac-gog-classic-stock-scenario.json)

The original Workshop queued upgrade shortfall case records 23 checkpoints.
At 14 energy the original 40-energy upgrade opens an Operations Director
notice with one OK control. Down preserves the notice. Enter and pointer OK
both return to the selected design. The fielded unit, active project,
waiting queue, offers and treasury stay the same when the city reopens.
[Original queued upgrade shortfall contract](ui/design-workshop-queued-upgrade-shortfall.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-queued-upgrade-shortfall.json)

The classic owner transfer case records 32 checkpoints with a second Gaian
unit. Assigning the Scout to Hive repaints its map and city flags blue and
switches active selection to Formers. View mode makes the foreign Scout
available in the original unit picker. Restoring Gaian ownership returns its
green flag and Independent HUD. The support roster and visible minerals are
preserved throughout this Mission Year 2101 route.
[Original unit ownership contract](ui/classic-scenario-edit-owner.md) ·
[Original observations](ui/observations/smac-gog-classic-scenario-edit-owner.json)

The paired loaded-Transport sea-fall cases record eleven all-player
checkpoints and nine native events. The original removes the Transport
before the occupied shelf becomes land. The surviving Scout clears its
boarding order while its raw transport link still reads seven. The control
keeps both actors and the original Sentry/Board readout. A warning and the
two contrasting original tile and unit readouts have measured locations.
[Original cargo sea-fall contract](state_trace/cargo-sea-fall-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-cargo-sea-fall.json)

The stock Explore & Expand turn case adds fifteen checkpoints after its
independently verified launch. The unspent-moves warning defaults to
Cancel. Confirmed turns advance to Mission Years 2113 and 2114. Sparta
Command's Colony Pod completes on the second turn. Its original Resource
and Support panels show one citizen and two stationed units. The trace
measures the warning panels, camera shifts and city mineral grid.
[Original stock turn contract](ui/classic-stock-scenario-turn.md) ·
[Original observations](ui/observations/smac-gog-classic-stock-scenario-turn.json)

The original two-city Workshop upgrade case records 36 checkpoints. An
ordinary turn completes the second Laser Infantry in the editor-assisted
fixture. One 80-energy confirmation then upgrades both units and both
active projects, replacing three matching waiting orders in place. Both
reopened city queues preserve unrelated slots. The original Workshop
shows two active units and one in production immediately afterward.
[Original two-city upgrade contract](ui/design-workshop-two-base-upgrade.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-two-base-upgrade.json)

The classic Scout Objective case records thirty checkpoints. Setting the
victory target to two exposes the original objectives panel. Confirming
the Scout's Objective flag raises the achieved count from zero to one.
Clearing it restores zero. Restoring the target to 9999 also restores
the opening response to the review key. The route stays in MY2101.
[Original unit objective contract](ui/classic-scenario-unit-objective.md) ·
[Original observations](ui/observations/smac-gog-classic-scenario-unit-objective.json)

The paired post-fall cargo cases add four checkpoints beyond the matched
parent traces. The same west command leaves the control's loaded Scout
unchanged and moves the formerly boarded Scout onto Gaia's Landing in the
emerged case. It spends three movement thirds and retains raw link seven.
The camera stays in place and the mapped shore HUD loses the Scout labels.
[Original post-fall movement contract](state_trace/cargo-post-sea-fall-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-cargo-post-sea-fall.json)

The stock Colony Pod guide case adds eight checkpoints beyond the original
production route. Wait selects the Pod and opens the guide. Close reveals
the same original unit readout, and reselection opens the guide again.
Don't Show Again keeps it hidden on the next reselection. The viewport
trace measures both buttons, the three text lines and both ends of the
line that points to the Pod.
[Original Colony Pod guide contract](ui/classic-stock-pod-guide.md) ·
[Original observations](ui/observations/smac-gog-classic-stock-pod-guide.json)

The paired transport slot-reuse cases record ten new all-player checkpoints
and six native events after the verified fall and Scout movement. The
funded original production completes a replacement in the old slot seven.
The Scout still holds raw link seven and the replacement shows zero cargo.
The original Sentry/Board click changes the Scout order and the display
to one cargo. The ordinary-stock control produces no replacement.
[Original transport slot-reuse contract](state_trace/cargo-slot-reuse-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-cargo-slot-reuse.json)

The original two-city Workshop retire case records twelve checkpoints.
Confirming removes both fielded units and three matching waiting orders.
Both active projects become Stockpile Energy while credits, minerals and
unrelated orders stay the same. Gaia's Landing still paints its old
project on the map immediately afterward. Inspecting the two cities
refreshes the map so both captions show Stockpile Energy.
[Original two-city retirement contract](ui/design-workshop-two-base-retirement.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-two-base-retirement.json)

The two classic Lurker cases record 59 checkpoints. The original editor
accepts the displayed draft 2102, rereads 54 after OK and rereads 53 after
one ordinary turn, with its flag checked. The second case starts at one.
The next turn reaches zero and clears the flag. The original Scout stays
selected at the same tile with one move and No Orders in both branches.
[Original Lurker countdown contract](ui/classic-scenario-lurking.md) ·
[Original observations](ui/observations/smac-gog-classic-scenario-lurking.json)

The stock western Pod route adds five checkpoints. The original move from
`(22,26)` to `(20,26)` reveals a nutrient resource. The Rover becomes
active. Clicking the Pod recenters the map and opens the original resource
guide. After closing it, the selected Pod shows Already Moved and the
original Build Base action refuses the same-turn request. The case measures
the two map positions, art, guide and refusal in the same Mission Year.
[Original western Pod contract](ui/classic-stock-pod-west.md) ·
[Original observations](ui/observations/smac-gog-classic-stock-pod-west.json)

The paired original Hive capital cases add six all-player checkpoints and
twelve native events. Both begin with the same original units and bilateral
Commlink. With Vendetta added, the Hive retains Scout Patrol production and
holds its Scout at the capital. The Commlink branch selects and commits
Colony Pod and moves the Scout from `(1,3)` to `(3,3)`. The viewport and
native visibility checks retain the distinction between the visible Gaian
map and the original offscreen Hive decisions.
[Original Hive capital guard contract](state_trace/ai-hive-capital-guard-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-hive-capital-guard.json)

The Workshop recreation case records fifteen checkpoints beyond the
two-city retirement. The original Apply restores Laser Infantry to its
former slot 66 with the same native recipe, stored cost and prototyped
flag. The displayed price remains sixteen minerals and both cities offer
the design again. Active projects, waiting orders, the treasury and
surviving units stay the same.
[Original design recreation contract](ui/design-workshop-retired-design-recreation.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-retired-design-recreation.json)

The classic base population case records twenty checkpoints. Increase Base
Population changes Gaia's Landing from one citizen to two. The city, map
and tile-stack badges agree with the two visible portraits and nutrient
consumption rises from two to four. Decrease reverses the change. The
Formers project and waiting queue persist. The trace retains the original
viewport rectangles and the map badge location relative to its city caption.
[Original base population contract](ui/classic-scenario-base-population.md) ·
[Original observations](ui/observations/smac-gog-classic-scenario-base-population.json)

The second Hive guard pair adds four all-player checkpoints and twenty
native events. Vendetta retains the Scout's order through the next turn
and its movement reset, with the Scout still at `(1,3)` and Scout Patrol
production showing seven minerals. With Commlink alone, the original
nests selection and commit inside the production call, switches back to
Scout Patrol, and moves the Scout from `(3,3)` to `(4,2)`.
[Original second Hive guard contract](state_trace/ai-hive-guard-second-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-hive-guard-second.json)

The recreated-design production case adds sixteen checkpoints. The
original Hurry accepts 82 credits and raises the city store from one
mineral to sixteen. The next normal turn creates the original slot-66
Laser Infantry and starts Scout Patrol. The resulting production notice
and empty native waiting list are both recorded.
[Original recreated-design production contract](ui/design-workshop-recreated-design-production.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-recreated-design-production.json)

The classic mineral editor case adds thirty checkpoints. Cancel preserves
twelve accumulated minerals. Confirming nineteen changes the city grid
and the independent Base Operations report, which shows nineteen of twenty
and one turn remaining. Restoring twelve returns the original city and
report values in MY2101.
[Original base mineral contract](ui/classic-scenario-base-minerals.md) ·
[Original observations](ui/observations/smac-gog-classic-scenario-base-minerals.json)

The University research pair adds eight all-player checkpoints and 24
native events. Both routes start with Information Networks. The original
free-choice call grants Applied Physics or Biogenetics. The later ordinary
selector starts with two labs and chooses Planetary Networks or Applied
Physics while holdings stay the same. The outer contexts match the two
Hive traces. The cause of the University divergence remains unresolved.
[Original University research contract](state_trace/ai-university-research-variant-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-university-research-variant.json)

The classic Recycling Tanks case adds 25 checkpoints. Original Toggle
installs the facility from the editor's Not Available row and changes the
visible Facilities list immediately. Reopening the city refreshes its
Resource pane, with one additional nutrient, mineral and energy in both
observed runs. Removing the Tanks immediately clears the facility row.
Reopening again restores the original intake values.
[Original facility editor contract](ui/classic-scenario-base-facilities.md) ·
[Original observations](ui/observations/smac-gog-classic-scenario-base-facilities.json)

The original University completes Applied Physics in four additional normal
rounds. Eight all-player checkpoints and eleven native events record University
Base adding three labs to nine, crossing a threshold of ten, acquiring Applied
Physics, resetting the lab counter and choosing Social Psych within the same
original research call. The local Turn Complete control and year glyphs are
measured. The University is outside the player's view in these checkpoints.
[Original Applied Physics completion contract](state_trace/ai-university-physics-completion-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-university-physics-completion.json)

The Workshop Non-Lethal Methods case adds nineteen checkpoints at one paused
year. Gaia's Landing has two unmodified drones with a constant Police rating
of −1. A single Scout lowers the final count to one. Moving it out restores both
drones, and moving an original Workshop-designed Police Infantry into the city
removes both. Native actor positions and home IDs accompany the measured
Workshop controls, citizen portraits, Psych rows and worked-tile markers.
[Original city policing contract](ui/design-workshop-police-city-effect.md) ·
[Original observations](ui/observations/smacx-gog-2.0-design-workshop-police-city-effect.json)

The classic Dogpile scenario adds 21 original checkpoints after four matching
Hotseat opening states. The stock scenario restricts the faction chooser,
records both phases of the name caret, and lists Yang above Santiago after
Santiago is accepted first. The covered Hive handoff paints Mission Year 0.
Opening the turn reveals MY2251, the original Vendetta alert and Probe Team
guide. Both overlays, their controls and nine map captions have measured
viewport bounds. The trace ends during the first Hive turn.
[Original Hotseat Dogpile contract](ui/classic-hotseat-dogpile.md) ·
[Original observations](ui/observations/smac-gog-classic-hotseat-dogpile.json)

The classic sale case adds 35 checkpoints, including the verified Recycling
Tanks setup and the transition back to ordinary city controls. The default
Never Mind preserves reserves and output. The original confirmation adds 20
energy, immediately removes the facility and returns all three intake rows
to their pre-installation values. The new balance persists on the map and
after reopening the city. An observed same-turn Headquarters attempt shows
the one-facility-per-turn notice. Each treasury delta uses its own opening.
[Original facility sale contract](ui/classic-sell-facility.md) ·
[Original observations](ui/observations/smac-gog-classic-sell-facility.json)

The original University completes Social Psych and starts Planetary Networks
before the human phase in MY2112. The extension holds 17 all-player
checkpoints and 11 original research events. It also measures the Gaians'
separate Biogenetics report, research priorities, Monuments screens and
return to the campaign. The camera moves four map rows and the original city
caption moves upward 96 viewport pixels on return. Original entity visibility
and native tile positions remain available for all seven factions.
[Original Social Psych completion contract](state_trace/ai-university-social-completion-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-university-social-completion.json)

A fourteen-checkpoint Dogpile extension measures objective review,
the remaining-unit warning, Cancel, both covered handoffs and the Believer
call at MY2252. Objective review shows eleven controlled bases for the Hive
and zero for the Spartans. Cancel preserves the original first Hive map,
while confirming passes control. Three early captures show call channel
variation and an extra text line for channel 10. The recorder measures
the variable layout privately and verifies the stable invitation geometry.
[Original Dogpile round contract](ui/classic-hotseat-dogpile-round.md) ·
[Original observations](ui/observations/smac-gog-classic-hotseat-dogpile-round.json)

The classic city Governor case adds sixteen original checkpoints. Explore
selects Colony Pod, Discover keeps it, Build selects Formers and Conquer
selects Scout Patrol in the first city. Turning off the Governor preserves
the project. Base Operations independently shows Governor Off and zero
turns remaining. The trace measures all seven strip controls, project
captions, the original map badge and the independent report.
[Original city Governor contract](ui/classic-city-governor.md) ·
[Original observations](ui/observations/smac-gog-classic-city-governor.json)

The Hypnotic Trance pair adds 27 original checkpoints and 36 native
events. The Workshop authors Trance Scout Infantry in both routes. The
declared combat fixture selects the ordinary Scout or the actual Trance
design as defender. The Hive commits at attack 672 in both. Defense is
448 for the Scout and 672 for Trance. The Scout dies, while Trance survives
and shows an original Green promotion. The trace measures the Workshop,
promotion and milestone controls, and the settled map for both routes.
[Original Trance psi defense contract](state_trace/design-workshop-trance-psi.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-design-workshop-trance-psi.json)

The Hive reinforcement case adds two all-player checkpoints and nine
original native events. In the declared Vendetta opening, the Hive capital
builds Scout Patrol, appends the new unit at (1, 3) with the capital as its
home, and selects Colony Pod. The newly built Scout acts before the resident
Scout in the same original turn. Both finish at the capital with order 2
and three movement thirds spent. The original human turn controls and map
caption are measured, and entity locations retain native visibility.
[Original Hive reinforcement contract](state_trace/ai-hive-reinforcement-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-hive-reinforcement.json)

The classic Dogpile native case adds two all-actor and map checkpoints.
Both human seats match every original position for 21 bases, 64 units and
2,048 tiles on a 64 by 64 map. The independent native map flags agree on
each occupied tile. After the original Believer turn, the native comparison
retains unchanged bases and human positions, with a difference in Believer
movement and roster across early runs. The complete varying world is
retained in each run's private evidence. The location index exposes the
actor fields and tile-row coordinate columns.
[Original Dogpile native location contract](ui/classic-hotseat-dogpile-world.md) ·
[Original observations](ui/observations/smac-gog-classic-hotseat-dogpile-world.json)

The Empath Song pair adds 28 original checkpoints and twelve native
events. In the declared player-initiated fight the original Workshop
design raises the displayed odds from 6 to 2 to 9 to 2. Actual psi
offense rises from 633 to 950 against the same 448 defense. Both units
win and reach Green. Their final damage is four for the Scout and six
for the Empath design. The original picker, odds, Proceed choice and
post-battle controls have measured locations.
[Original Empath Song contract](state_trace/design-workshop-empath-psi.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-design-workshop-empath-psi.json)

The paired classic Governor turn adds 72 checkpoints. Both Conquer
branches stage 11 minerals through the original editor, switch editing
off and build one Scout Patrol on the ordinary turn into MY2102. Leaving
Conquer active starts a Colony Pod. Turning automation off keeps Scout
Patrol next. The two original notices and the updated city inventory,
Support and Base Operations each have measured locations.
[Original Governor turn contract](ui/classic-city-governor-turn.md) ·
[Original observations](ui/observations/smac-gog-classic-city-governor-turn.json)

The original Hive Pact counteroffer pair adds 20 all-player
checkpoints with the same actual Treaty prefix. Yang rejects goodwill
and offers further business. The threat changes the displayed stance
to Ambivalent, raises Hive friction and patience, and ends the call.
Both routes return with exactly the same bilateral Treaty fields.
The original choices, focus, replies and Commlink have measured geometry.
[Original Pact counteroffer contract](state_trace/ai-hive-pact-counteroffer-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-hive-pact-counteroffer.json)

The classic Advanced Governor Settings case adds 27 original
checkpoints and measures all 19 settings rows. Cancel preserves Formers
and keeps the multiple-priorities option clear. Confirming the same draft
persists the option and changes the original project to Colony Pod. Explore
and Discover can stay active together across city reopen. Removing the last
priority turns Governor off and keeps the Pod and stored setting.
[Original Advanced Governor contract](ui/classic-advanced-governor.md) ·
[Original observations](ui/observations/smac-gog-classic-advanced-governor.json)

The Deep Radar pair adds sixteen original checkpoints. The original
Workshop authors the Scout Infantry with Deep Radar, and both actors
move from (19, 67) to (20, 68). The plain branch stays at 21 known tiles.
Radar reaches 28 and each additional native tile changes from black fog
to arid terrain at its measured viewport position. The camera and the
other six factions' discovered tiles stay fixed.
[Original Deep Radar contract](state_trace/design-workshop-deep-radar.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-design-workshop-deep-radar.json)

Three seeded original Dogpile branches add three all-player
checkpoints at the next Hive turn. The two Classic RNG inputs are set
only at the verified Spartan confirmation. Each repeats the same prior
world and visible route. The Believer counts finish at 19, 20, and 22.
All runs leave the same bases and human unit positions. Seed 3 has two
new Unity Rovers at (30, 30) and (31, 29). Every native actor tile agrees
with the separate map flags. Intermediate Believer decisions remain open.
[Original seeded Dogpile contract](ui/classic-hotseat-dogpile-seeded.md) ·
[Original observations](ui/observations/smac-gog-classic-hotseat-dogpile-seeded.json)

The original Hive energy gift adds twelve all-player checkpoints.
After the verified original Treaty, the declared Gaian treasury fixture
offers 100, 50, 25 or zero. Selecting 25 leaves both treasuries fixed
until confirmation. The original confirmation changes Gaia/Hive
from 100/10 to 75/35, and Hive-to-Gaia friction decreases from 7 to 6.
The Treaty and new balances persist after the call. Both native focus
and visible option locations are measured.
[Original energy gift contract](state_trace/ai-hive-energy-gift-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-hive-energy-gift.json)

The original classic Governor Colony Pod permission adds 25 checkpoints.
Cancel preserves the permission and original Formers stock. Confirming
the denied permission leaves Formers active until Explore is selected.
Explore chooses Scout Patrol with the permission off. Reallowing Colony
Pods and confirming immediately selects Colony Pod. The original City
screen preserves the Explore highlight and MY2101. The nineteen original
settings controls and independent city and report locations are measured.
[Original Pod eligibility contract](ui/classic-governor-pod-eligibility.md) ·
[Original observations](ui/observations/smac-gog-classic-governor-pod-eligibility.json)

The original Hive energy loan adds twelve all-player checkpoints. The
declared Hive treasury change enables an original 83-credit offer after
Treaty. Choosing Accept holds reserves until confirmation. Confirming
moves Gaia/Hive from 11/250 to 94/167 and raises Hive-to-Gaia patience
from zero to one. The original contract displays two credits per year
for 100 years. The two balances and Treaty persist on the map.
[Original energy loan contract](state_trace/ai-hive-energy-loan-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-hive-energy-loan.json)

The original Clean Reactor pair adds 32 measured checkpoints with
the same two stock homed Scouts and a third ordinary or Clean unit.
The original editor places each, then is disabled. Mineral intake stays
one, support changes from one to zero, and the surplus changes from zero
to one. All three Forces Supported sprites stay at the same locations,
while the original paid-support mark disappears. Native and painted
resource fields agree.
[Original Clean Reactor contract](state_trace/design-workshop-clean-support.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-design-workshop-clean-support.json)

The original Dogpile Believer call adds six checkpoints from the seeded
native prefix. The third option opens Miriam's intelligence profile.
It measures nine technology and five base rows, policy and relationship
fields, 300 energy, and 23 Council votes. Escape restores the first call
choice. Accepting opens the Obstinate greeting. OK opens a different
hostile reply. The original map and actor state match the seeded baseline
through the presentation changes.
[Original Believer profile contract](ui/classic-hotseat-dogpile-believer.md) ·
[Original observations](ui/observations/smac-gog-classic-hotseat-dogpile-believer.json)

The original Hive technology gift and Pact adds nineteen checkpoints.
Giving research changes the native Centauri Ecology ownership mask from
two to six. The original subsequent Pact sets both directed relationship
bits while Gaia and the Hive each still know 21 tiles. Acknowledging it
adds 21 known tiles for each ally. The other five factions stay at 21.
The original map-upload notice, Pact summary, Cancel Pact row, and map
return have measured locations and preserve the final state.
[Original technology gift and Pact contract](state_trace/ai-hive-gift-pact-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-hive-gift-pact.json)

The original right-click Drop Pods case adds 22 measured checkpoints.
A target nine squares away produces the original eight-square limit
warning. The Workshop design lands at the eight-square target (27, 59),
then drops again to (24, 62) in the same year. Damage rises from two to
four while normal movement stays available. A southeast step spends it.
The menu states, refusal, viewport controls, target map tiles, and all
seven factions' actor and treasury states are recorded.
[Original Drop Pods range contract](state_trace/design-workshop-drop-pods-range.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-design-workshop-drop-pods-range.json)

The original Cancel Pact pair adds fourteen checkpoints. Declining
keeps the native Pact. Confirming restores Treaty and opens the original
Operations Director notice. Further Business then omits Cancel Pact and
the Hive-to-Gaia patience field advances from one to two. Every measured
unit, base and visibility mask persists in this fixture. The original
notice and both decision buttons have measured viewport locations.
[Original Cancel Pact contract](state_trace/ai-hive-cancel-pact-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-hive-cancel-pact.json)

The original two-city Governor case adds 35 checkpoints. An original
editor-placed Colony Pod founds Test Grove through the ordinary Build
Base command after the editor is disabled. A single-city report edit
affects Test Grove. Select All highlights both rows and applies its
settings to both, even though the original dialog title names Gaia's
Landing. Original city arrows and individual report rows independently
verify the result. The game remains in MY2101.
[Original Governor scope contract](ui/classic-governor-base-scope.md) ·
[Original observations](ui/observations/smac-gog-classic-governor-base-scope.json)

The original Believer intelligence lists add 19 checkpoints and
measure all 35 displayed technologies as well as five base rows. Base
and technology clicks change separate highlights. The recorded Arrow
Down, End and Home actions leave the active selections unchanged.
Mouse-wheel scrolling moves the selected technology out of view and
clamps at Optical Computers. Returning to the top restores the prior
highlight. The same seeded original map and all actor records persist.
[Original intelligence scrolling contract](ui/classic-hotseat-dogpile-intelligence.md) ·
[Original observations](ui/observations/smac-gog-classic-hotseat-dogpile-intelligence.json)

The original Pact withdrawal trace adds nine checkpoints with a declared
placement of the existing Hive Scout on Gaian tile (18, 66). The confirmed
reply restores Treaty while the Scout remains exposed. Acknowledging the
reply opens the Operations Director notice and relocates that same unit to
the Hive capital (1, 3). The vacated tile clears its vehicle-present bit
and retains its occupant field. The trace records both positions, their
visibility and ownership, the notice geometry, and the unchanged digest
of the other 1,598 tile records.
[Original Pact withdrawal contract](state_trace/ai-hive-pact-withdrawal-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-hive-pact-withdrawal.json)

The original Classic queue-template trace adds 43 checkpoints across two
cities, including the founding prefix. Gaia's Landing stores its current
Formers and two waiting orders in the original named template dialog.
Loading Twin Queue replaces Test Grove's waiting list immediately. Its
open city continues painting Scout Patrol, while Base Operations and the
reopened city already identify Formers as the active project. Deleting a
copied order changes only the recipient. The trace locates the context
menus, eight slots, name input, confirmation and city arrows.
[Original production queue template contract](ui/classic-queue-template.md) ·
[Original observations](ui/observations/smac-gog-classic-queue-template.json)

The original Scout movement audio pair adds 22 checkpoints. The same
southeast move and native tile transition give a short virtual PCM signal
with SFX enabled and silence with SFX disabled. The silent stationary
map and Music-only output provide controls. The open panel can retain
Main On after the last individual setting is disabled. Reopening shows
Main Off. Selecting Music alone restores sustained output before OK.
The trace locates the tabs, buttons, checkbox rows, slider thumbs and
changed tiles.
[Original individual audio contract](ui/individual-audio.md) ·
[Original observations](ui/observations/smacx-gog-2.0-individual-audio.json)

The original Amphibious Pods pair adds 24 action checkpoints. Both
branches board a Transport Foil and move to (20, 66) before the original
Unload command selects the cargo. The normal Scout gets a brief map
footer and remains aboard unchanged. The Workshop design gets 14:7
odds against the Hive Scout at (19, 65), survives with two damage and
Disciplined morale, then settles aboard the original compacted ship.
The trace records the footer, attack choice, battle geometry, and native
positions and boarding links.
[Original Amphibious Pods contract](state_trace/design-workshop-amphibious-assault.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-design-workshop-amphibious-assault.json)

The original Hive joint attack negotiation adds 13 checkpoints. In a
declared Gaia–University Vendetta, the original Joint Attack menu offers
University as its target. Asking the price opens a Centauri Ecology
counteroffer. Confirming transfers that technology and starts the Hive's
Vendetta against University in both directed relationship words. The
original Further Business menu gains Coordinate Battle Plans. Actor and
tile states stay settled. The target list, OK and Cancel controls, terms,
and return-to-map Commlink have measured positions.
[Original joint attack contract](state_trace/ai-hive-joint-attack-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-hive-joint-attack.json)

The original Applied Physics Voice pair adds 37 checkpoints. In both
branches the original awards Applied Physics in MY2105 and offers the same
next research goals and Monuments controls. The Voice-on branch measures
audio at the breakthrough and across the next-goal observation, after
Music and SFX are disabled. The Voice-off branch stays silent in the same
windows. Both preserve the original seven-player world and previously
measured research screen locations.
[Original technology Voice contract](ui/technology-voice.md) ·
[Original observations](ui/observations/smacx-gog-2.0-technology-voice.json)

The original Classic queue persistence case adds 45 checkpoints. The
earlier original save restores the default template slot when loaded in
the same process. A later save created after naming Twin Queue and
clearing the city queue restores the named template in a fresh original
process. Applying it restores Scout Patrol and Colony Pod to the empty
queue. Both originals stay in MY2101. The trace measures the save, load,
Quit, template, and city controls, and verifies both original files remain
byte-identical after writing.
[Original queue persistence contract](ui/classic-queue-persistence.md) ·
[Original observations](ui/observations/smac-gog-classic-queue-persistence.json)

The original Battle Plans path after the joint agreement adds ten
checkpoints. The original asks to exchange maps. Saying Yes gives Gaia
and the Hive 21 new known tiles each and records shared capital
knowledge. Yang then defers the briefing without offering a target.
After the ordinary MY2102 turn, the two opposing Scouts are at their
capitals, the shared map persists, and the observed Hive-to-University
counter moves from 50 to 49. The trace locates the map exchange controls,
briefing, Turn Complete, and the independent movement warning.
[Original Battle Plans contract](state_trace/ai-hive-battle-plans-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-hive-battle-plans.json)

The original AAA Tracking pair adds 16 action checkpoints. The same Gun
Needlejet attacks the declared defender tile (20, 68). The stock Scout
has displayed defense 0.87 and yields 14:7 odds. The AAA design shows
Tracking +100%, defense 1.75, and 7:7 odds. Both defenders are removed.
The surviving Needlejet returns to Gaia's Landing with two damage
against stock and seven against AAA. The original editor, Workshop,
odds, faction cards, promotion and gallery locations are recorded.
[Original AAA Tracking contract](state_trace/design-workshop-aaa-tracking.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-design-workshop-aaa-tracking.json)

The original Classic production queue turn adds 40 checkpoints. Scout
Patrol completes on the original MY2102 turn. A stationary Scout joins
the city. Colony Pod becomes active at 2/30 minerals and Formers moves
from waiting row two to row one while Governor stays off. The original
news line reports two items left. The city grid and independent Base
Operations confirm the Pod mineral stock, and the trace locates the
production controls, completion notice and resulting unit.
[Original production queue turn contract](ui/classic-queue-turn.md) ·
[Original observations](ui/observations/smac-gog-classic-queue-turn.json)

The original Whole Unit Blinks trace adds nine checkpoints at the
selected Scout on (19, 67). With the stock setting, the alternate map
frame changes 379 pixels and keeps the white highlight. Enabling the
setting changes a 950-pixel region in the alternate frame and the
highlight disappears. Restoring the setting reproduces the stock
frames. The trace measures the original checkbox and both changes'
viewport bounds while preserving the camera and all actors.
[Original selected Scout animation contract](ui/whole-scout-blink.md) ·
[Original observations](ui/observations/smacx-gog-2.0-whole-scout-blink.json)

The original SFX gain comparison adds 36 checkpoints. With Music and
Voice off, four branches repeat the same Scout move. Lowering SFX from
95 to 23 leaves the measured effect at 20–29 percent of the stock peak.
The low value persists on reopening after OK and Cancel. At volume zero
the monitor is silent while the SFX switch remains on. The trace records
the corresponding thumb locations, unchanged other sliders, and native
movement.
[Original SFX gain contract](ui/sfx-gain.md) ·
[Original observations](ui/observations/smacx-gog-2.0-sfx-gain.json)

The original Call Off Vendetta pair adds 20 checkpoints. With the
declared plain relationship word, Yang pledges Truce and the original
acknowledgment clears both Vendetta bits. The settled native words carry
the separately observed Treaty bit. With the extra 0x40 fixture bit,
Yang cites a contract and both Vendetta words persist. The trace records
all seven factions, stationary actors, the target picker, and the full
reply controls above the hidden retained picker.
[Original Call Off Vendetta contract](state_trace/ai-hive-call-off-vendetta-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-hive-call-off-vendetta.json)

The original Scout battle audio pair adds 31 checkpoints. With only
SFX enabled, the first attack cancellation and incoming call window
produces a virtual PCM signal. Closing the call is silent. Approving
the second attack produces signal during combat and promotion. The
same windows stay silent with SFX off. The defender is still recorded
with damage 10 at promotion and disappears at the original battle
milestone. The trace locates both dialogs and the actors' native tiles.
[Original Scout battle audio contract](ui/scout-combat-audio.md) ·
[Original observations](ui/observations/smacx-gog-2.0-scout-combat-audio.json)

The original Comm Jammer comparison adds 36 action checkpoints across
four matchups. Against Scout Patrol, both defenders show 0.87 defense
and 14:7 odds. Against Scout Rover, the original Comm Jammer card shows
Jammer +50%, defense 1.31 and 5:3 odds, compared with 5:2 against stock.
The Rover separately retains its mobile-in-open modifier. The surviving
Rover takes six damage against Comm Jammer and two against stock. The
trace locates the editor, Workshop, defender, battle geometry and result.
[Original Comm Jammer contract](state_trace/design-workshop-comm-jammer.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-design-workshop-comm-jammer.json)

The original incoming Hive Treaty offer adds eleven checkpoints across
two replies. Accepting activates Treaty during the call and opens a
separate Commerce notice. The closed call shows Treaty in Commlink.
Refusing proceeds directly to Further Business and shows Truce in
Commlink after closure. Both preserve the shared maps, all seven factions,
and the prior hardware events. The trace locates the original choices,
Commerce notice and relationship rows.
[Original incoming Treaty contract](state_trace/first-contact-treaty-reply.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-first-contact-treaty-reply.json)

The original Classic queued facility trace adds 62 checkpoints including
its frozen production prefix. After two ordinary turns, Gaia's Landing
finishes Recycling Tanks and promotes Formers at 2/20 minerals. All
eight waiting rows are empty. Nutrient, mineral and energy intake each
rise by one in that city. The trace locates the original completion
dialog, Zoom and Proceed, first-facility Archives and city controls.
[Original queued facility contract](ui/classic-queued-facility.md) ·
[Original observations](ui/observations/smac-gog-classic-queued-facility.json)

The original Datalinks widget trace adds seven checkpoints across the
content and lower-HUD registries. All sixteen category controls share
exact native and painted viewport rectangles and the same selection.
Back, Exit and the three displayed technology links also agree with
their paint. The portable index retains the content registry projection,
painted library arrows, and nested glyph geometry with their respective
coordinate spaces. The native control reference and selected category
are observed independently throughout navigation.
[Original Datalinks widget contract](ui/datalinks-widget-tree.md) ·
[Original observations](ui/observations/smacx-gog-2.0-datalinks-widget-tree.json)

The original Classic queue prerequisite trace adds 52 checkpoints.
Revoking Biogenetics removes Recycling Tanks from the original picker
while its waiting row stays visible. The ordinary Scout completion
then reports one item left and activates Formers at 2/20 minerals. All
eight waiting rows are empty. The earlier eligible route independently
promotes Recycling Tanks in the same fixture. The trace measures the
technology editor, available cards, queue order, news and city controls.
[Original queue prerequisite contract](ui/classic-queue-tech-invalidation.md) ·
[Original observations](ui/observations/smac-gog-classic-queue-tech-invalidation.json)

The original Air Superiority pair adds twelve action checkpoints. A
regular Gun Needlejet receives the original airborne-target refusal.
The original Workshop's Gun Tactical reaches the same Hive aircraft at
(20, 68) and shows 28:7 odds, Air-to-Air +100%, and strength 3.50
against 0.87. The Hive aircraft is removed. Gun Tactical survives at
Gaia's Landing with two damage and spent 24. The Workshop, refusal,
battle, and promotion locations are recorded.
[Original Air Superiority contract](state_trace/design-workshop-air-superiority.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-design-workshop-air-superiority.json)

The original incoming technology demand adds 23 checkpoints. After the
declared reciprocal Vendetta, Yang offers peace for Centauri Ecology.
Transmitting the technology gives it to the Hive while Vendetta remains.
Blood Truce takes effect through a separate original reply. Declining
the demand leads to a free Blood Truce offer and leaves the technology
with Gaia. Both routes close with original Commlink Truce after the
subsequent Treaty is declined. The choices, native relationship words,
technology ownership and all seven actors are recorded.
[Original technology-for-truce contract](state_trace/first-contact-tech-for-truce.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-first-contact-tech-for-truce.json)

The original Datalinks sweep adds eighteen checkpoints and selects all
sixteen category controls. All observed lists reserve 26 visible row
slots. The 25-entry Terraforming list hides the scrollbar, and the
27-entry Special Abilities list shows it. The trace records the first
article, original selection, list, scrollbar and painted positions for
each category. The location index also carries the existing source
element's visibility and selection fields when observed.
[Original Datalinks category contract](ui/datalinks-category-sweep.md) ·
[Original observations](ui/observations/smacx-gog-2.0-datalinks-category-sweep.json)

The original incoming expense and barter replies add nineteen
checkpoints. Yang refuses the 25-credit expenses. Choosing to transmit
anyway gives the Hive Centauri Ecology and preserves both treasuries.
The reciprocal Doctrine: Loyalty request gets a separate refusal.
Insisting on a trade preserves both technologies, and both routes
finish with original Commlink Truce. The trace records native changes,
all player locations and the actual response controls.
[Original incoming technology expense contract](state_trace/first-contact-tech-expenses.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-first-contact-tech-expenses.json)

The original High Morale comparison adds 28 action checkpoints. Gaia's
Landing produces each unit in MY2102 through ordinary production.
Stock Scout Patrol starts Very Green (+). The Workshop's Trained
Scout Infantry starts Green. The first original attack shows 12:7
for stock and 14:7 for Trained. Both win. The stock unit becomes
Green and the Trained unit becomes Disciplined. The trace records
the birth, city stock, odds, morale lines, and map actor positions.
[Original High Morale contract](state_trace/design-workshop-high-morale.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-design-workshop-high-morale.json)

The original Classic Headquarters relocation adds 44 checkpoints. The
ordinary turn to MY2102 completes Headquarters in Test Grove. The
original completion notice, first-facility Archives, Facilities panes,
and Base Operations confirm both sides of the transfer. Gaia's Landing
loses Headquarters and advances Formers to 14/20. Test Grove gains
Headquarters and advances to Stockpile Energy at 0/0. The trace records
both city labels, map anchors and original action controls.
[Original Headquarters relocation contract](ui/classic-headquarters-relocation.md) ·
[Original observations](ui/observations/smac-gog-classic-headquarters-relocation.json)

The original Supreme Leader ballot adds seven checkpoints. With the
declared Mind/Machine Interface and established Council contacts, the
original agenda offers the motion alongside Governor. The ballot has
Yea, Nay and Abstain controls. Deirdre's Yea moves the tally to 1–7 and
the original reports failure with three quarters needed. Its native
result persists through Commlink. The agenda, all seven seats, original
registered voting controls and result OK are measured.
[Original Supreme Leader contract](ui/planetary-supreme-leader-vote.md) ·
[Original observations](ui/observations/smacx-gog-2.0-planetary-supreme-leader-vote.json)

The original Economic Victory command adds fourteen checkpoints. With
the declared Planetary Economics grant and 999 credits, the original
shortcut stays on the map. At 1,000 credits the Chief Economist quotes
1,000. Declining preserves the treasury. Approving spends it and schedules
MY2121. The original deadline and stake persist through ordinary MY2102.
The trace locates the economist dialog, separate decision controls and
map HUD, alongside the native fields for all seven factions.
[Original Economic Victory initiation contract](ui/energy-market.md) ·
[Original observations](ui/observations/smacx-gog-2.0-energy-market.json)

The original Super Former pair adds eighteen action checkpoints. Both
units use the genuine Farm command on arid tile (20, 68). The stock
menu quotes four turns and the Farm flag appears in MY2105. The Super
Former quotes two and completes in MY2103. Raw work advances by two
per observed tick on stock and by four on the Super Former. The trace
records the original Workshop, command, native target and Farm paint.
[Original Super Former contract](state_trace/design-workshop-super-former.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-design-workshop-super-former.json)

The original Classic Stockpile Energy pair adds 37 checkpoints from a
shared original save. With mineral intake two, switching to Stockpile
yields one additional credit across the ordinary turn. Base Operations
displays 0/0 for Stockpile while the original Edit Minerals field
still shows the previous twelve minerals. The Formers control reaches
14/20. The trace locates the picker, project, Economy output, report
and read-only mineral check.
[Original Stockpile Energy contract](ui/classic-stockpile-energy.md) ·
[Original observations](ui/observations/smac-gog-classic-stockpile-energy.json)

The original Supreme Leader success trace adds 17 checkpoints. Actual
Scenario Editor clicks raise Gaia's Landing to population 22 before
the editor is switched off. The original ballot passes 22–7 with
all seven seats located. The original Diplomatic Victory notice
leads to the MY2101 chronicle and memorial, with the native tally
preserved across these screens.
[Original Supreme Leader success contract](ui/planetary-supreme-leader-success.md) ·
[Original observations](ui/observations/smacx-gog-2.0-planetary-supreme-leader-success.json)

The original Fungicide Tanks pair adds 44 checkpoints. Both Formers
use the same original action on Xenofungus at (20, 68). The stock
Former quotes six turns and clears the tile in MY2107. The Workshop
Fungicidal Former quotes three and clears it in MY2104. Both still
quote four turns for Farm. The trace locates the Workshop, order
picker, work tracker, original world actors and terrain change.
[Original Fungicide Tanks contract](state_trace/design-workshop-fungicide-tanks.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-design-workshop-fungicide-tanks.json)

The original Supreme Leader threshold trace adds 17 checkpoints.
Twenty actual population increments give Deirdre 21 votes against
seven rival votes. Yea passes at exactly three quarters. The original
victory notice, chronicle and memorial retain the tally. The trace
records the editor controls, all seven ballot seats and the ending
controls.
[Original Supreme Leader threshold contract](ui/planetary-supreme-leader-threshold.md) ·
[Original observations](ui/observations/smacx-gog-2.0-planetary-supreme-leader-threshold.json)

The original Economic Victory countdown adds 36 checkpoints from
approval through twenty ordinary years. The original shows the
MY2105 and MY2111 research preferences, two breakthroughs, and
Economic Victory at the previously quoted MY2121. The ending
continues through the Gaian chronicle, memorial and first Epilogue
page. The trace records the original controls, display locations
and all seven native factions throughout the countdown.
[Original Economic Victory countdown contract](ui/energy-market-victory.md) ·
[Original observations](ui/observations/smacx-gog-2.0-energy-market-victory.json)

A separate 17-checkpoint original ballot gives Deirdre 20 of 27
weighted votes. The actual original vote passes and reaches the
Diplomatic Victory notice, chronicle and memorial. The capture
records all seven vote weights and painted choices alongside the
native outcome.
[Original 20–7 Supreme Leader contract](ui/planetary-supreme-leader-below-threshold.md) ·
[Original observations](ui/observations/smacx-gog-2.0-planetary-supreme-leader-below-threshold.json)

The original Classic rehoming trace adds 24 checkpoints after a
verified 12-checkpoint founding prefix. The independent Scout first
sets Gaia’s Landing as home. Set Home Base disappears in the field
and reappears when the Scout reaches Test Grove through normal
movement. The order transfers the support slot between the cities
without another move or a change in the observed mineral stocks.
[Original rehoming contract](ui/classic-home-transfer.md) ·
[Original observations](ui/observations/smac-gog-classic-home-transfer.json)

The original Supreme Leader boundary pair adds 32 checkpoints.
With the same six rival Nays totaling seven votes, the original
fails at 17 Gaian votes and passes at 18. The failed ballot returns
to Commlink and preserves the tally. The successful ballot reaches
Diplomatic Victory, chronicle and memorial. All seven ballot seats,
the two outcome labels and the acknowledgment controls are located.
[Original Supreme Leader boundary contract](ui/planetary-supreme-leader-boundary.md) ·
[Original observations](ui/observations/smacx-gog-2.0-planetary-supreme-leader-boundary.json)

The original Global Trade Pact ballot adds seven checkpoints. Morgan
abstains, Deirdre votes Yea, and the five rival Nays count as five
even though those seats have six native vote weight. The 1–5 measure
fails. Original OK returns to Commlink with the native result intact.
The trace locates all seats and measures the native world and map.
[Original Global Trade Pact contract](ui/planetary-global-trade-vote.md) ·
[Original observations](ui/observations/smacx-gog-2.0-planetary-global-trade-vote.json)

The original Carrier Deck pair adds 20 gameplay checkpoints. Both
routes bring a Gun Needlejet to (20, 66) over a Foil. With Carrier
Deck, the Sentry choice applies and the aircraft shows 20/20 fuel
in MY2102. With the stock Foil, No Orders remains and the aircraft
shows 10/20 after the original turn confirmation at MY2101. Both
native boarding words remain −1. The trace locates Workshop and
aircraft controls and retains the seven original faction states.
[Original Carrier Deck contract](state_trace/design-workshop-carrier-deck.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-design-workshop-carrier-deck.json)

The original Salvage Unity Fusion Core ballot adds seven
checkpoints. The original passes 6–0 with Morgan abstaining.
The seven treasuries first retain their opening balances on the
result screen. Acknowledging the real OK gives each faction 500
credits in the same Mission Year. The trace measures the ballot,
award acknowledgment and native world before and after.
[Original Salvage Unity Fusion Core contract](ui/planetary-salvage-vote.md) ·
[Original observations](ui/observations/smacx-gog-2.0-planetary-salvage-vote.json)

The original Classic Conquer trace adds 27 checkpoints. An ordinary
attack defeats the Scout defending Gaia’s High Garden. The city
changes its project from Formers to Scout Patrol while still Gaian.
The Rover’s next move captures the city for Sparta, holds population at
two and diverts 87 credits. The formerly damaged Rover becomes healthy
and remains independent. Virgin Soil stays Gaian and switches to Formers
on the return to the original map. The trace locates the combat, city
controls, original roster and native actors.
[Original defended capture contract](ui/classic-conquer-capture.md) ·
[Original observations](ui/observations/smac-gog-classic-conquer-capture.json)

The original Economic Victory ending pair adds 16 checkpoints.
Both cases observe the first credit heading, score 873, Archives
rating 32%, Highest Score and the moving Replay through MY2120.
The original Game Over controls either return to Start Game with no
active actors or let the original advance to MY2122. The trace
locates the original ending controls and records native state through
both choices.
[Original Economic Victory ending contract](ui/energy-market-ending.md) ·
[Original observations](ui/observations/smacx-gog-2.0-energy-market-ending.json)

The original title credits pair adds six checkpoints. Observed
credit text moves upward through two viewport bands. Escape and a
mouse click each return to the original menu with View Credits
selected. All seven menu labels have measured bounds and focus.
[Original title credits contract](ui/title-credits.md) ·
[Original observations](ui/observations/smacx-gog-2.0-title-credits.json)

The original Blink Displacer pair adds 24 checkpoints across authoring
and combat. The original preview keeps the attacker at 1.87 strength,
changes the defender from 1.75 to 0.87, and changes the odds from
15:14 to 15:7 while the base retains Perimeter Defense. Cancel restores
the preview’s movement charge. The capture measures the painted
modifiers and retains one unexplained post-contact tile flag difference.
[Original Blink Displacer contract](state_trace/design-workshop-blink-displacer.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-design-workshop-blink-displacer.json)

The original Council cooldown adds four checkpoints after the frozen
seven-point Global Trade vote. In MY2101 the original agenda reopens.
Selecting the same motion opens the notice announcing 20 years for
ordinary votes and 10 for Governor. Original OK restores Commlink and
Detail Map focus with the earlier tally and native actors unchanged.
[Original Council cooldown contract](ui/planetary-council-cooldown.md) ·
[Original observations](ui/observations/smacx-gog-2.0-planetary-council-cooldown.json)

The original Score Datalinks trace adds five checkpoints. Datalinks
opens Advanced Concepts → Scoring at score 873 and raises the
native dialog count from one to two. The view has 16 painted
category controls, 15 library entries and 11 visible article lines.
Back and Exit each restore the same score report and native world.
The trace preserves the distinct viewport and registry locations.
[Original Score Datalinks contract](ui/score-datalinks.md) ·
[Original observations](ui/observations/smacx-gog-2.0-score-datalinks.json)

The original Repeal U.N. Charter ballot adds eight checkpoints.
The original counts four Yea factions against three Nay factions
when their native vote weights total four each. After acknowledging
passage, reopening the same-year agenda offers Reinstate at the
same row. The trace preserves the visible and native outcome across
all seven factions and locates the agenda, seat and result controls.
[Original Charter vote contract](ui/planetary-charter-vote.md) ·
[Original observations](ui/observations/smacx-gog-2.0-planetary-charter-vote.json)

The original Classic Conquer Victory adds 33 checkpoints after
the accepted first-capture prefix. A separate attack and entry take
Virgin Soil and remove the remaining Gaian actors. The original
Review Objectives count rises from two to three. The next normal
turn opens the original Victory notice in MY2170. The case uses
the original Audio/Visual preference controls and locates both
captures, the city readbacks, objective controls and result.
[Original Classic Conquer Victory contract](ui/classic-conquer-eradication.md) ·
[Original observations](ui/observations/smac-gog-classic-conquer-eradication.json)

The original Cloaking Device pair adds 21 checkpoints across
Workshop and map actions. The stock Scout stays at (21, 67) and
spends no movement when it encounters Zone of Control. The same
input moves the Cloaked Scout to (23, 67), spends three movement
units and opens first contact. The Hive Scout stays at (22, 68).
The trace locates the original help panel, Close and contact
controls and the native actors and visibility masks.
[Original Cloaking Device contract](state_trace/design-workshop-cloaking-device.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-design-workshop-cloaking-device.json)

The original incoming Governor election adds eight checkpoints after
the accepted Trade vote. Chairman Yang convenes the Council during
the next turn, while the original still reads MY2101. The Hive has
already switched production to a Colony Pod. The original elects Lal,
and acknowledging the result finishes the turn to MY2102. The trace
locates the incoming notice, all seats, the ballot and the result.
[Original incoming Governor contract](ui/planetary-incoming-governor.md) ·
[Original observations](ui/observations/smacx-gog-2.0-planetary-incoming-governor.json)

The original Classic Conquer time-limit route adds 18 checkpoints
after eight frozen launch steps. The original scenario controls set
Final Year to MY2170. An ordinary turn with one achieved objective
shows Defeat and score 100. Replay ends at MY2169. The original
Continue choice restores the same six-city and nine-unit world at
MY2170, with both Gaian targets retained.
[Original time-limit defeat contract](ui/classic-conquer-time-limit.md) ·
[Original observations](ui/observations/smac-gog-classic-conquer-time-limit.json)

The original Polymorphic Encryption pair adds 28 checkpoints across
Workshop authoring and a field Probe Team operation. The original
quotes and charges seven credits for stock and 14 for Secure, with
the same displayed success and escape odds. The real Abort leaves
both actors in place. Paying transfers the same Scout to the Gaians,
assigns its home and brings the Probe Team onto its tile. The trace
locates the original offers, controls and native actors.
[Original Polymorphic Encryption contract](state_trace/design-workshop-polymorphic-encryption.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-design-workshop-polymorphic-encryption.json)

Two original Transcendence cases add 59 checkpoints. Both record the city
chooser before and after Voice of Planet, its actual build in MY2102,
Datalinks navigation, and the original chronicle. The 51,168-credit Ascent
quote yields a canceled shortfall with one mineral and 12,466 energy or
fills all 1,600 minerals and debits the original treasury from 52,466 to
1,298. The funded route records the Voice operational notice, the Ascent
completion and chronicle in MY2103, credit letter motion, and the original
1,536 score. The recorder includes all seven native faction records and
viewport geometry for the measured controls. Partial Ascent payment and
movie playback remain open.
[Original Transcendence contract](ui/transcendence-projects.md) ·
[Original observations](ui/observations/smacx-gog-2.0-transcendence-projects.json)

Two paired original Workshop and combat routes add 42 checkpoints for
Dissociative Wave. The stock Scout Rover and Wave Rover have the same
chassis, weapon, armor and reactor and face the same Hive ECM Scout on
native tile (20,68). The stock forecast displays Jammer +50%, defender
strength 1.31 and odds 10:7. The Wave forecast drops the Jammer modifier
and displays defender strength 0.87 and odds 15:7. The attacker's
Mobile in open +25% and strength 1.87 persist. Both original cancellations
restore the movement spent during attack preview. The traces index the
Workshop card, live map actors, attack focus and modifier rows.
[Original Dissociative Wave contract](state_trace/design-workshop-dissociative-wave.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-design-workshop-dissociative-wave.json)

Two original Alien Crossfire startup routes add four bounded checkpoints.
With the opening movie enabled, Wine file diagnostics record the original
lookup and discovery of `movies/openingx.wve`, then the same thread's Wine
read fault. The disabled branch reaches the seven located title options
with Start Game focused and no opening-file lookup. File opening, movie
frames, audio output and skip remain unverified.
[Original opening movie request contract](ui/opening-movie-request.md) ·
[Original observations](ui/observations/smacx-gog-2.0-opening-movie-request.json)

An original Classic single-player save and fresh load add 14 checkpoints
beyond the seven observed stock scenario launch checkpoints. The Bunker 118
Rover moves to (28,22), saves with one move left, then proceeds to (26,22)
in the live session. Original Quit and fresh Load restore all six cities,
nine units, and the saved Rover selection and movement at (28,22). The
first Load cancellation restores title focus. The reloaded camera shifts
the label 96 pixels right while the underlying city tile stays in place.
An ordinary second move reproduces the original Scout auto-selection.
[Classic fresh save and load contract](ui/classic-conquer-save-resume.md) ·
[Original observations](ui/observations/smac-gog-classic-conquer-save-resume.json)

The original non-Governor Council retry adds 19 annual checks and nine
boundary checkpoints. The same Trade Pact row at MY2120 opens the
original 20-year restriction notice and names MY2101 as the last call.
A normal turn to MY2121 opens the ballot. Lal stays Governor, Morgan votes
Yea, five other rivals vote Nay, and the human ballot stays uncast.
The location index accepts `2120-notice`, `2121-ballot`, and annual keys
such as `MY2120`. The separate original Governor case below covers the 10-year boundary.
[Original elapsed Council contract](ui/planetary-council-elapsed.md) ·
[Original observations](ui/observations/smacx-gog-2.0-planetary-council-elapsed.json)

The seeded original Classic coastal elevation case adds 22 checkpoints
beyond eight observed stock launch steps. Place Elevations at native
(24,14) raises a 750-metre shelf to 50 metres above sea level and dries
the occupied, fungus-covered east neighbor at (26,14). Remove restores
the east neighbor's moisture and returns the target to 950 metres depth.
The original coastline paints before the selected-tile HUD refreshes on
cursor movement. The trace guards all 1,152 tiles, six bases, nine units,
seven player slots, and the original editor and map controls. Earlier
unseeded trials produced different exact contours and remain private.
[Classic coastal elevation contract](ui/classic-coastal-elevation.md) ·
[Original observations](ui/observations/smac-gog-classic-coastal-elevation.json)

The original Soporific Gas pair adds two cases and 28 observed layouts across
the Workshop and a confirmed first battle. At matched native defender morale 2,
Gas lowers the displayed defense modifier from +0% to −12%, the defense from
1.00 to 0.87 and changes the attack odds from 3:2 to 12:7. Both fixed-seed
attacks promote the Gaian Scout and remove the Hive defender. The trace
records both forecasts, the promotion and milestone controls and the native
positions and state for all seven factions.
[Original Soporific Gas contract](state_trace/design-workshop-soporific-gas.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-design-workshop-soporific-gas.json)

The original Ascent partial-payment case adds eight checkpoints after the
24-checkpoint seeded Voice and Ascent quote prefix. The original field
shows a selection of 12,466 within a 0–12,466 range. The typed value 13,000
stays visible until confirmation. The game charges 12,466 and takes the
city from one to 390 minerals. A new quote asks 9,680 with zero reserves.
Selecting another partial payment that turn opens the original one-payment
warning. Acknowledging it leaves the same recorded city and diplomacy.
[Original Ascent partial payment contract](ui/transcendence-partial-payment.md) ·
[Original observations](ui/observations/smacx-gog-2.0-transcendence-partial-payment.json)

The original Classic New Sargasso placement and removal add 24 checkpoints
beyond the eight known stock launch steps. Two fresh original runs tracked
both 14-choice pickers and all 1,152 terrain tiles. Placement at native
(12,8) names 81 deep-ocean cells that become shelf, with 66 gaining fungus.
Cancel preserves the landmark. Confirmed removal clears all original
landmark flags, the map label and the added fungus and retains the altered
shelf contours. The trace records the label before the targeted HUD refresh,
the nearby depth readbacks, and unchanged state for the six bases and nine
units across all seven player slots.
[Classic natural landmark contract](ui/classic-natural-landmark.md) ·
[Original observations](ui/observations/smac-gog-classic-natural-landmark.json)

The original Scout Patrol adds seven measured checkpoints. The Action menu
opens Patrol, and the left-button drag shows a green preview within
[433,264,529,313] viewport pixels while the Scout remains selected at
native (19,67). Releasing moves it to (18,66). Ordinary Turn Complete
reaches (17,65) in MY2102, (18,66) in MY2103 and the original home tile
in MY2104. The native order field is 24 on both legs and 0 at both
endpoints. The index preserves the preview's viewport endpoints and
all native actor tiles. The paired waypoint case below records a separate route. The separate Hive encounter below covers interruption.
[Original Scout Patrol contract](ui/scout-patrol-locations.md) ·
[Original observations](ui/observations/smacx-gog-2.0-scout-patrol-locations.json)

The original Governor route adds 45 checkpoints including all ten ordinary
mission years and the editor, election and Council windows. Deirdre wins the
real election 3–2 and the original welcome appears before the first Trade Pact
call. On that already-opposed ballot, Veto registers Nay and fails 0–6. Repeal
U.N. Charter is refused in MY2110 and opens uncast in MY2111. Retrying the
old Trade Pact in MY2111 still shows its distinct 20-year same-proposal notice.
The final ballot indexes 52 measured viewport rectangles. The observer records
screen and native state from all factions and the paired calendar readbacks.
[Original Governor interval contract](ui/planetary-governor-cooldown.md) ·
[Original observations](ui/observations/smacx-gog-2.0-planetary-governor-cooldown.json)

The original Classic Save overwrite adds 20 checkpoints after the five
recorded first-save checkpoints. Real Cancel preserves the selected Save
row and private file bytes. Fresh original Load restores the Unity Rover
at (28,22) with native movement spent 3. A second warning accepted with OK
replaces the file. Another fresh original Load restores the Rover at
(26,22), movement spent 9, and selects the adjacent Scout at (25,23).
The observed warning and both wide action buttons are indexed. Tab leaves
both buttons' paint unchanged. The Bunker caption shifts 144 pixels right
and 24 up with the native base tile unchanged. All seven player slots,
six bases and nine units are covered.
[Classic Save overwrite contract](ui/classic-save-overwrite.md) ·
[Original observations](ui/observations/smac-gog-classic-save-overwrite.json)

The original Scout Patrol waypoint pair records 16 checkpoints across
two routes to (15,67). The direct Scout arrives in MY2102. Pressing Space
while holding the drag at (17,65) adds two measured connecting segments
and brings the Scout through that waypoint in MY2102, then to the common
endpoint in MY2104. The original next turn resumes the outward route
from native order field 0 at the intermediate waypoint. The preview's
native and viewport endpoints are indexed separately, alongside both
routes' seven-player world and diplomacy readbacks.
[Original Patrol waypoint contract](ui/scout-patrol-waypoint.md) ·
[Original observations](ui/observations/smacx-gog-2.0-scout-patrol-waypoint.json)

The original Classic autosave case adds 19 checkpoints after 17 previously
recorded launcher steps. The enabled MY2113 turn creates one actual autosave.
The player clears the measured Preferences checkbox before MY2114. Sparta
Command completes a Colony Pod and changes its population and mineral
stock. The automatic save bytes remain unchanged. A fresh original Load
selects the auto directory and restores MY2113, 121 credits, two bases and
four units, including both Mind Worm tiles and the earlier city state.
The original camera changes the city caption position while the native tile
stays fixed. The trace captures the checkbox, Pod notice, Mind Worm tutorial
Close, selector and all seven player slots.
[Classic autosave contract](ui/classic-autosave.md) ·
[Original observations](ui/observations/smac-gog-classic-autosave.json)

The seeded original Scout Patrol encounter adds eight checkpoints. The drag
points toward (23,71), then the Scout moves to (19,69), spends its movement
and has native order field 0 when Yang calls. Declining keeps that position
and order. The original Hive Scout enters Gaia's Landing at (19,67) during
Turn Complete. The Security Chief reports seizure and five lost credits.
Acknowledging the notice removes the remaining Gaian Scout and marks its
player slot eliminated. Wine reports an unhandled page fault immediately
afterward. The trace records the original order preview, call and notice
controls and all seven native player slots through the compatibility boundary.
[Original Patrol encounter contract](ui/scout-patrol-encounter.md) ·
[Original observations](ui/observations/smacx-gog-2.0-scout-patrol-encounter.json)

The original Marine Detachment pair records 40 Workshop and naval layouts.
The Transport Foil picker offers the original No Special Ability row. The
Gun Foil offers Marine Detachment, raises its quote from 16 to 24 minerals
and applies the variant while keeping the stock design. Both original boats
launch to (20,66) and show 120:7 against the matched damaged Hive Transport
at (21,67). Both seeded attacks sink it, after the measured promotion and
damage readbacks. The map clears the actual vehicle-presence flag at the
sinking. A successful boarding outcome remains open.
[Original Marine Detachment contract](state_trace/design-workshop-marine-detachment.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-design-workshop-marine-detachment.json)

The original Classic autosave rotation adds 19 checkpoints after the seven
recorded first-autosave checkpoints. Enabled MY2113 writes slot 1. Enabled
MY2114 writes the new state to slot 1 and moves the original bytes to slot 2.
Independent original Loads restore the two respective years, city stocks,
four and five units, and both Mind Worm routes. The newest entry opens the
original Mind Worm tutorial and recenters its map pointer. The measured
selector, notices, player slots and city and unit tiles are all preserved.
Capacity and expiration beyond the two writes remain open.
[Classic autosave slots contract](ui/classic-autosave-slots.md) ·
[Original observations](ui/observations/smac-gog-classic-autosave-slots.json)

The original Governor Charter decision pair adds six checkpoints after
the same verified MY2111 pre-vote state. Yea passes Repeal 4–2 and the
reopened agenda offers Reinstate U.N. Charter. Veto adds an actual Nay,
ties the vote 3–3 and shows the original Measure Fails. The reopened
agenda still offers Repeal. Both branches return to MY2111. The trace
measures the decision, acknowledgment and reintroduced agenda, with all
seven factions and the 1,600-tile state checked through both decisions.
[Original Governor Charter decision contract](ui/planetary-governor-charter-choice.md) ·
[Original observations](ui/observations/smacx-gog-2.0-planetary-governor-charter-choice.json)

The location index also exposes previously recorded Social Engineering
and report text bands, city stock cells, map thumbnails, Datalinks content,
covered Hotseat regions, and native terrain edits and tile readbacks. Each
entry points to its original observed field and retains its coordinate space.

The original Classic 800×600 viewport adds five title and map-menu
checkpoints. Fresh original processes capture all 33 labels and button
plates, including the Down, Up, Enter and Escape focus changes. Each
measured glyph and plate matches the 1024×768 dimensions and shifts 224
pixels left and 168 pixels up. The index contains the 66 measured
rectangles in their original viewport coordinates.
[Classic 800×600 menu contract](ui/classic-menu-viewport.md) ·
[Original observations](ui/observations/smac-gog-classic-menu-viewport.json)

The original cross-edition Save and Load pair covers two different genuine
files. Alien Crossfire opens the Classic Conquer MY2169 save and restores
the measured seven player slots, six bases and nine units. The original
Unity Rover spends its remaining move to reach (26,22). Classic shows its
original Load Error for the seeded first-city Alien Crossfire save. Error
OK returns to Load Game and the same file still appears selected when the
selector reopens. Both routes cover the measured selectors, controls and
transferred actor positions. Each transfer preserves its source bytes.
[Classic to Alien Crossfire contract](ui/classic-to-crossfire-load.md) ·
[Alien Crossfire to Classic contract](ui/crossfire-to-classic-load.md) ·
[Original Alien Crossfire observations](ui/observations/smacx-gog-2.0-classic-to-crossfire-load.json) ·
[Original Classic observations](ui/observations/smac-gog-classic-crossfire-to-classic-load.json)

The original Antigrav Struts comparison adds 22 measured Workshop and map
layouts. Both branches remove and reselect the ability and apply the
8-mineral slot 65 design. The first eastward move costs three native movement
units in both cases. Stock leaves selection at (21,67), while the Struts
Scout stays selected with one move remaining. The next input moves the Struts
Scout to (23,67), spending six in total. A third input places the tile inspector
at (23,67) in both branches. Native unit position and occupancy identify
which tile contains each Scout independently of the inspector. The trace
tracks actor-marker locations, map labels and all seven player slots.
[Original Antigrav Struts contract](state_trace/design-workshop-antigrav-struts.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-design-workshop-antigrav-struts.json)

The original Hive Commlink frequency offer adds 27 checkpoints across
purchase and refusal. In this declared first-contact fixture Yang offers
Zakharov's frequency for 10 credits. Buying moves the Gaian and Hive
treasuries from 11/10 to 1/20, sets reciprocal Gaian–University contact
and adds the measured Zakharov row to the map Commlink. Refusal keeps the
earlier treasuries and contact list. Both branches close the encounter
and retain the measured seven-player world and 1,600 tiles.
[Original Commlink frequency contract](state_trace/first-contact-frequency-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-first-contact-frequency.json)

The original Classic Workshop at 800×600 adds 21 checkpoints and 988
measured rectangles. It follows the first-base confirmation and tour,
then records the Workshop draft, Weapon picker, hover, Colony Module
selection, Cancel, reopen and Done. The center anchors shift 112 pixels
left and 168 pixels up from the 1024×768 recording. The roster pitch
changes from 72 to 49 pixels, and the original painted action and picker
edges keep their measured one- and five-pixel differences.
[Classic 800×600 Workshop contract](ui/classic-workshop-viewport.md) ·
[Original observations](ui/observations/smac-gog-classic-workshop-viewport.json)

The original Classic Play-by-Email handoff adds 18 checkpoints across
two separate private Classic installations. The Hive sends a protected
Spartan turn through the Save and Exit selector. The recipient uses the
original Hotseat/Play-by-Email Load Multiplayer Game route and restores
all 21 cities and 64 units before opening the turn. Opening shows MY2251
and 486 credits. Three Spartan unit counters and one unit order change
during activation, and all actor tiles stay fixed. The original home
readback matches the painted Assassin's Redoubt label for the selected
Speeder. The file transfer is local and its source bytes stay unchanged.
[Classic Play-by-Email contract](ui/classic-pbem-transfer.md) ·
[Original observations](ui/observations/smac-gog-classic-pbem-transfer.json)

The original Deep Pressure Hull comparison adds 30 Workshop and map
checkpoints. The original Foil transport can apply the ability and changes
its quote from 24 to 32 minerals. The matched Infantry transport picker
omits it. Both observer Foils reach (22,66) and reveal the target tile at
(24,66). The surface target gains Gaian visibility, opens communications
and paints a measured badge. The Sub Transport remains hidden on that
visible tile. Original terrain occupancy and the all-player native state
are recorded in both routes.
[Original Deep Pressure Hull contract](state_trace/design-workshop-deep-pressure-hull.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-design-workshop-deep-pressure-hull.json)

The original Classic Conquer map at 800×600 adds seven checkpoints and
170 measured rectangles. It loads an original Classic save generated during
each run. Z moves Bunker 118's painted label right 32 pixels and down 2.
X restores the city labels and controls, with a separate one-pixel change
in the minimap water edges. All six cities, nine units and seven player
slots retain their native state through zoom. A west step then spends the
Unity Rover's saved move and selects the Scout Patrol.
[Classic 800×600 map contract](ui/classic-map-viewport.md) ·
[Original observations](ui/observations/smac-gog-classic-map-viewport.json)

The original Hive Probe Team theft adds four checkpoints and fifteen scoped
events. The ordinary original MY2101 AI turn enters the Probe routine first
with the Gaian Scout target and again with Gaia's Landing. The Operations
Director displays the Centauri Ecology download notice while its ownership
mask is still Gaian-only. After acknowledgment the native mask adds Hive
ownership with Hive still active. The original Probe returns to (1,3) and
its morale field rises from 1 to 2. The trace measures the notice and OK
control, all player slots and original map positions through MY2102.
[Original Hive Probe Team contract](state_trace/ai-hive-probe-theft-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-hive-probe-theft.json)

The original Classic Dogpile home correction binds the existing world
and seeded records to five fresh native checkpoints. Direct signed
shorts at byte 46 resolve the original unit home in all 321 unit rows.
The older observer's byte-12 value differs for 316 rows. The original
Speeder and Hive Garrison home captions confirm the corrected base names.
The correction preserves the historical evidence and old replay hashes,
and the location index retains each painted home and the selected unit tile.
[Classic Dogpile home-slot contract](ui/classic-dogpile-home-slots.md) ·
[Original observations](ui/observations/smac-gog-classic-dogpile-home-slots.json)

The original guarded-capital Probe case adds four checkpoints and
fourteen scoped events. The Gaian Scout uses Hold on Gaia's Landing.
The Hive skips the moved Scout's separate target call, enters the base
mission and shows the same Centauri Ecology download notice. After OK
it gains the technology and the original Probe returns to (1,3), as in
the unguarded trace. The record checks notice geometry, both maps,
all seven factions and the native Scout states.
[Original guarded Probe contract](state_trace/ai-hive-probe-guard-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-hive-probe-guard.json)

The original Repair Bay pair adds 50 action checkpoints and 1,482
measured rectangles. Each original Foil boards the damaged Scout through
its ordinary cargo controls and sails to (24,66). After the MY2101–2102
turn the carried Scout's damage falls from 6 to 5 aboard either transport.
The native cargo link and unit order persist, and both ships paint
Cargo 1/2. The record covers the matched one-year route and all seven
player slots.
[Original Repair Bay contract](state_trace/design-workshop-repair-bay.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-design-workshop-repair-bay.json)

The original Alien Crossfire TCP/IP route adds sixteen checkpoints and
145 measured rectangles across two fresh pairs on private loopback.
The real Host and Join forms accept typed names. Host returns to the
Multiplayer title focus, with Wine 11.20 reporting unsupported DirectPlay
session creation. The original Join error includes Try Again and OK.
Retry issues another enumeration and the same Game Not Found dialog.
The trace records the forms, focus, error, retry and return. A successful
session, lobby and connected turns remain open.
[Original TCP/IP loopback contract](ui/tcp-loopback.md) ·
[Original observations](ui/observations/smacx-gog-2.0-tcp-loopback.json)

The original Classic Bunker 118 city at 800×600 adds nine checkpoints
and 295 measured rectangles. Double-click opens the city. The Resource,
Support and Psych tabs retain their measured focus, and the queue
paints eight waiting rows at a twelve-pixel pitch. Choose Production
shows fifteen card slots and seven named projects. Right moves the
white outline from Scout Patrol to Colony Pod. Cancel returns to the
original Scout Patrol project, then OK returns to the map. All six
cities, nine units and seven player slots match the saved state.
[Classic 800×600 city contract](ui/classic-city-viewport.md) ·
[Original observations](ui/observations/smac-gog-classic-city-viewport.json)

The original Alien Crossfire multiplayer setup at 800×600 adds ten
matching checkpoints and 119 viewport rectangles. The title and Hotseat
glyphs translate 224 pixels left and 168 up from the 1024×768 recording
with the same dimensions and labels. The original Multiplayer Setup
and Host or Join windows narrow, and Host or Join wraps its question
before One? The original Join highlight, Cancel, Hotseat and Escape
return the declared focus to Multiplayer.
[Alien Crossfire 800×600 menu contract](ui/crossfire-menu-viewport.md) ·
[Original observations](ui/observations/smacx-gog-2.0-crossfire-menu-viewport.json)

The original Hunter-Seeker comparison adds sixteen checkpoints. Its
Scenario Editor assigns the project to Gaia's Landing through measured
project and location pickers. The native table confirms entry 15 at the
capital. On the ordinary Hive turn the Probe moves to (18,68), and Yang
opens Channel 10. Closing the original call resumes the turn and the
Probe finishes at (17,67). In the watched interval the records contain
the Probe movements and the same Gaian-only Centauri Ecology ownership.
The trace checks the protected capital, notice geometry and native actor
state through MY2102.
[Original Hunter-Seeker Probe contract](state_trace/ai-hive-probe-hunter-seeker-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-hive-probe-hunter-seeker.json)

The original Classic Social Engineering at 800×600 adds twelve
checkpoints, 1,105 measured rectangles and 216 native location points.
The record follows the actual tour, four policy rows, ten Spartan ratings,
and the three allocation controls with their lock state. With Labs
locked at 50%, the first Psych increase displays 40/10/50. Cancel restores
50/0/50 and retains the lock. Reset displays 50/0/50. The next original
Psych click displays 30/20/50, which persists after OK and reopening.
[Classic 800×600 Social Engineering contract](ui/classic-social-viewport.md) ·
[Original observations](ui/observations/smac-gog-classic-social-viewport.json)

The original Alien Crossfire Datalinks at 800×600 adds eight
checkpoints, 635 viewport rectangles and fourteen native actor locations.
Sixteen category controls retain the recorded labels, order and selection
from the 1024×768 trace. The smaller capture shows 20 visible list slots,
while the earlier one shows 26. The original Tech Advances arrows scroll
the list down and up. Selecting Adaptive Economics opens its article,
Back restores Adaptive Doctrine, and Exit returns to the map.
[Alien Crossfire 800×600 Datalinks contract](ui/crossfire-datalinks-viewport.md) ·
[Original observations](ui/observations/smacx-gog-2.0-crossfire-datalinks-viewport.json)

The original Classic Headquarters and reports at 800×600 add nine
checkpoints with 258 viewport rectangles and 162 native location points.
The complete 18-row HQ cascade uses a 14-pixel pitch, compared with 20
pixels in the 1024×768 capture. Energy Banks displays 91 reserves.
Laboratory shows six advances and the Biogenetics card. Bases changes
the list to Sparta Command, Ironholm and Bunker 118. Restoring Technology
then Energy Banks preserves both report states, and Close returns to MY2169.
[Classic 800×600 Headquarters contract](ui/classic-reports-viewport.md) ·
[Original observations](ui/observations/smac-gog-classic-reports-viewport.json)

The original Fuel Nanocells pair adds 44 measured layouts and 1,375
rectangles. The original Workshop offers the ability with both aircraft
technologies available, and the authored Needlejet quote rises from 16
to 24 minerals. At home the matched aircraft display 20/20 and 24/24 fuel.
One east move displays 19/20 and 23/24. The first accepted off-base turn
action displays 10/20 and 12/24 in MY2101. Both aircraft are absent by
settled MY2102 after the next original confirmations. The record covers
the visible warnings, original UI and all player slots at each boundary.
[Original Fuel Nanocells contract](state_trace/design-workshop-fuel-nanocells.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-design-workshop-fuel-nanocells.json)

The original Hive Unity Scout Chopper adds three checkpoints and 22
events. During its ordinary turn it evaluates a visible held Gaian Scout
at (2,6), flies from (1,5) to the Hive capital at (1,3), then writes the
same tile with movement spent increased from 3 to 24 thirds. The watched
battle call uses evaluation option 0. Both actors survive through
MY2102. The trace records the actual AI order, all seven player slots,
the native aircraft positions and settled map HUD.
[Original Hive Chopper contract](state_trace/ai-hive-chopper-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-hive-chopper.json)

The original Alien Crossfire Audio/Visual Preferences at 800×600 adds
twelve checkpoints with 444 viewport rectangles, 224 native logical
rectangles and fourteen native points. The trace measures fourteen button
faces, eight checkboxes, four sliders and their arrows. Cancel discards
the Whole Unit Blinks draft. The original OK commits the bit and a second
OK clears it. Both outcomes remain visible on reopening.
[Alien Crossfire 800×600 Audio/Visual contract](ui/crossfire-audio-visual-viewport.md) ·
[Original observations](ui/observations/smacx-gog-2.0-crossfire-audio-visual-viewport.json)

The Original Locations index adds the verified 1024×768 frame dimensions
to the Hunter-Seeker editor and diplomacy measurements. Its map tiles
retain native map coordinates. The index also fills the fixed 1024×768
dimensions for seven earlier original records, including the Deep Radar
viewport projections and the Super Former and Fungicide menu locations.
[Original location index](original_locations.py)

The original Classic Headquarters icon route adds twelve checkpoints,
277 viewport rectangles and 216 native actor points at 800×600. It
opens all seven observed report destinations and measures the selected
icon and report headings. Icons follow a 39-pixel horizontal pitch.
The original Budget displays 91 energy reserves via either route, and
Close on Score returns to the map in MY2169.
[Classic report icon contract](ui/classic-report-icons.md) ·
[Original observations](ui/observations/smac-gog-classic-report-icons.json)

The original Hive Gun Penetrator adds three checkpoints and 113 watched
native events. The Hive generates the standard Needlejet recipe after
receiving its declared private Air Power fixture. In its ordinary turn,
the aircraft evaluates six rival actor tiles, then flies west through
ten tiles to (8,60). The native trace has zero committed battle entries.
The visible Scout survives undamaged and the empty Gaian capital keeps
its owner. The checkpoints measure the original city, turn and year
glyphs, along with all-player state, camera and native actor locations.
[Original Hive Needlejet contract](state_trace/ai-hive-needlejet-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-hive-needlejet.json)

The original Alien Crossfire Game and Map Preferences add 21 checkpoints,
610 viewport rectangles, 192 native logical rectangles and fourteen actor
points at 800×600. Both tabs show eight measured checkboxes. Pause at End
retains its draft across tabs, and Cancel discards both edits. OK from
Game commits Pause at End and clears Show Base Names. The actual Gaia's
Landing and production captions disappear, then reappear at the same
positions after OK from Map restores both preferences.
[Alien Crossfire 800×600 Game and Map contract](ui/crossfire-game-map-preferences.md) ·
[Original observations](ui/observations/smacx-gog-2.0-crossfire-game-map-preferences.json)

The original Alien Crossfire compact Datalinks sweep adds nineteen
checkpoints with 1,134 viewport rectangles, 336 original local and 336
registry rectangles, and fourteen actor points. Each of the sixteen
category buttons opens an observed article title matching the 1024×768
sweep. The original keeps twenty row slots even for the four-entry
Reactor Types list, where it shows no scrollbar. The trace records the
native library capacity, widget registrations, painted catalog and Exit.
[Alien Crossfire compact category sweep](ui/crossfire-datalinks-compact-sweep.md) ·
[Original observations](ui/observations/smacx-gog-2.0-crossfire-datalinks-compact-sweep.json)

The original Alien Crossfire Advanced, Warning and Automation route
adds eighteen checkpoints and 43 checkbox rows across four pages.
At 800×600, the native Warning More and Back registration is partly
covered by the HUD. The original label and two visible fill bands
remain measurable, and both clicks work. The facility-warning draft
persists across tabs and Cancel discards it. OK clears its native bit,
and a second OK restores it. The index records 633 viewport rectangles
and 166 native logical rectangles for this route.
[Alien Crossfire compact Advanced Preferences](ui/crossfire-advanced-preferences.md) ·
[Original observations](ui/observations/smacx-gog-2.0-crossfire-advanced-preferences.json)

The original Heavy Transport comparison adds three cases and 76 measured
layouts with 2,578 rectangles. The installed rules withhold Heavy
Transport. Two private fixtures use the same one-field prerequisite
change and author the same original Foil with the ability. Its original
quote rises from 24 to 32 minerals. The stock carrier takes two Scouts
and leaves the third at the dock. Heavy Transport carries all three
linked Scouts on the same real northeast move to (20,66). The trace
measures the picker, original boarding control, shortcut and cargo HUD.
[Original Heavy Transport contract](state_trace/design-workshop-heavy-transport.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-design-workshop-heavy-transport.json)

The original Hive Laser Artillery pair adds six checkpoints. Both cases
use the same declared private design and capture an ordinary opponent
turn. With the Scout at (3,3), the gun issues six option-1 battle calls,
each returning zero, and holds at (1,5). With the Scout at (2,6), the
gun makes one option-0 call and returns to its capital at (1,3). Both
original defenders stay healthy. The trace measures the city, year and
turn glyphs and verifies every faction and actor through MY2102.
[Original Hive artillery contract](state_trace/ai-hive-artillery-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-hive-artillery.json)

The original Alien Crossfire Workshop at 800×600 adds eleven checkpoints,
731 viewport rectangles, 234 native client and 234 local rectangles.
The trace covers its tour, action controls, six cards and twenty visible
Weapon picker regions. Hover highlights Colony Module in the fourth
row and third column. The original changes the native weapon from 0
to 17 and shows Colony Pod at 24 minerals. Cancel and reopening restore
the Scout Infantry draft and its 8-mineral quote.
[Alien Crossfire compact Workshop contract](ui/crossfire-workshop-viewport.md) ·
[Original observations](ui/observations/smacx-gog-2.0-crossfire-workshop-viewport.json)

The original Alien Crossfire city at 800×600 adds ten checkpoints,
463 viewport rectangles, 98 native logical rectangles and fourteen actor
points. Enter opens the city. Resource, Support and Psych display their
original content and native tab values 0, 2 and 1. Queue shows fifteen
slots with five projects. Left changes focus from Colony Pod to Scout
Patrol, and Cancel restores the city with its eight waiting rows empty.
OK returns to the map with the original Formers project at nine minerals.
[Alien Crossfire compact city contract](ui/crossfire-city-viewport.md) ·
[Original observations](ui/observations/smacx-gog-2.0-crossfire-city-viewport.json)

The original compact Workshop component route adds fourteen checkpoints,
1,052 viewport rectangles, 241 native client and 241 local rectangles.
Chassis, Shielding and Reactor show nine, fourteen and four measured
card frames. The first Special Ability choice shows No Special Ability.
The second card opens the original Chief Engineer Neural Grafting
warning with its illustration, text and OK. Each input returns to the
same native draft after Escape, and Done returns to the map.
[Alien Crossfire compact Workshop components](ui/crossfire-workshop-components.md) ·
[Original observations](ui/observations/smacx-gog-2.0-crossfire-workshop-components.json)

The original 800×600 queue editing route adds eighteen checkpoints,
669 viewport rectangles and sixty native logical rectangles. Insert
and Delete immediately change the waiting list. Cancel restores the
previous list, while OK retains the edit. The first Insert clears the
native Governor active bit. Cancel keeps that bit clear while the city
button still paints selected. The later OK refreshes the style, and the
map shows Formers without the Governor prefix. The active project, nine
minerals and the other six cities retain their recorded state.
[Alien Crossfire compact queue editing](ui/crossfire-city-queue.md) ·
[Original observations](ui/observations/smacx-gog-2.0-crossfire-city-queue.json)

The original Nerve Gas Pods forecast adds three cases, 33 measured
layouts and 1,138 rectangles. The Workshop applies the ability to the
same eight-mineral Scout recipe. The original tactical choice opens
before movement, and the conventional choice and stock contrast show
12:7. The armed choice shows 18:7 and paints its +50% bonus. Calling off
each attack restores movement, preserves both units and shows the
original queued Communications Officer prompt.
[Original Nerve Gas Pods forecast contract](state_trace/design-workshop-nerve-gas.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-design-workshop-nerve-gas.json)

The original Pirates Transport Foil pair adds six checkpoints and
measures all-player state, map controls and native ship coordinates.
The ordinary AI retains the Scout and Foil at Safe Haven in the port
case. From the declared offshore tile (1,75), the original Foil crosses
(39,75) and reaches Port Svensgaard at (37,75). Both cases retain the
Scout at Safe Haven with no observed boarding. The route's named
tile records include contours. The outside checksum covers the other
projected native fields after a boot-varying contour byte was isolated.
[Original Pirates Transport Foil contract](state_trace/ai-pirate-transport-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-pirate-transport.json)

The original compact Workshop naming routes add 21 checkpoints.
Rename selects the default Scout Infantry text and measures the typed
name and insertion caret. The first Cancel rolls back the text. OK
updates the original draft and the outer Cancel restores it. Attempting
Apply on the renamed intrinsic recipe opens the Operations Director
warning. OK selects the stock Scout Patrol slot 2.
[Alien Crossfire compact Workshop rename](ui/crossfire-workshop-rename.md) ·
[Rename observations](ui/observations/smacx-gog-2.0-crossfire-workshop-rename.json) ·
[Original intrinsic Apply warning](ui/crossfire-workshop-duplicate-apply.md) ·
[Apply observations](ui/observations/smacx-gog-2.0-crossfire-workshop-duplicate-apply.json)

The original Alien Crossfire Hurry route at 800×600 adds sixteen
checkpoints, 169 viewport rectangles and 28 actor points. The city
quotes 32 energy with 11 available and opens the original partial
payment field. Cancel leaves 11 energy and nine minerals. Confirming
ten credits leaves one and raises minerals to eleven. The Formers
estimate changes from seven to five turns and rival treasuries retain
their observed values.
[Alien Crossfire compact Hurry](ui/crossfire-city-hurry.md) ·
[Original observations](ui/observations/smacx-gog-2.0-crossfire-city-hurry.json)

The original Alien Crossfire Headquarters at 800×600 adds twelve
checkpoints and 388 viewport rectangles. All seven icons match the
Classic locations. Each activates its original Gaian report and
measures the Datalinks and Close footer. The route samples eleven
energy reserves, Centauri Ecology, Gaia's Landing operations and a
score of two. All seven factions retain their native actor and treasury
state through the original close and return to the map.
[Alien Crossfire compact Headquarters reports](ui/crossfire-report-icons.md) ·
[Original observations](ui/observations/smacx-gog-2.0-crossfire-report-icons.json)

The original Show Base Names restart adds twelve checkpoints, 216
viewport rectangles and sixty native rectangles. OK hides both map
captions. The original Quit confirmation exits the old process. Its
fresh title retains the native setting off. Starting the same seeded
game returns the setting to on and restores both map caption locations.
Reopening the original Map Preferences confirms the restored checkmark.
[Alien Crossfire compact preference restart](ui/crossfire-preferences-restart.md) ·
[Original observations](ui/observations/smacx-gog-2.0-crossfire-preferences-restart.json)

The original compact Workshop roster and presets add fourteen checkpoints
and 1,101 rendered rectangles. Each of two Right clicks shifts one cell.
The first Left keeps the observed cells in place and the second shifts
one cell back. The original Formers draft quotes sixteen minerals.
Transport opens a technology warning, and Garrison changes the preview to
Scout Infantry at eight. Cancel and reopen restore the opening draft.
Two private first-tour pointer frames show different bounds. That
animation remains open while the static route repeats exactly.
[Alien Crossfire compact roster and presets](ui/crossfire-workshop-roster.md) ·
[Original observations](ui/observations/smacx-gog-2.0-crossfire-workshop-roster.json)

The original Pirates cargo release adds six checkpoints. At Safe
Haven, the Foil releases the Scout on the same tile. From the declared
offshore fixture, the Foil carries the Scout to (2,74), releases it,
and the Scout takes its own action to land at (3,73). The trace observes
the original native location, order and link writes at each stage.
The seven-player world and measured Gaian HUD retain their observed
scope while the cargo moves outside the viewport.
[Original Pirates cargo release](state_trace/ai-pirate-boarded-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-pirate-boarded.json)

The original compact Laboratory, Base Operations and Datalinks route
adds nineteen checkpoints and 905 viewport rectangles. Laboratory
Bases displays Gaia's Landing lab output with the Biogenetics card.
Base Operations exposes Citizens, Garrison and eight Best Bases
rankings. Laboratory Datalinks opens Biogenetics. The original Gene
Splicing link and Back change the native article from 0 to 49 to 0,
and list top from 0 to 14 to 11. Exit restores Laboratory Technology
selection and Close returns to MY2101 with the same observed world.
[Alien Crossfire compact report navigation](ui/crossfire-report-navigation.md) ·
[Original observations](ui/observations/smacx-gog-2.0-crossfire-report-navigation.json)

The original compact Save and cold Load adds seventeen checkpoints,
252 viewport rectangles, sixty native logical rectangles and fourteen
actor points. Save writes the named original file and Quit closes the
process. Cold Load selects the file, shows the original difficulty,
leader and year, and restores the measured seven-player world. Show
Base Names stays off on the restored map and in its reopened preference.
The saved bytes remain in the private capture throughout.
[Alien Crossfire compact Save and cold Load](ui/crossfire-compact-save-restart.md) ·
[Original observations](ui/observations/smacx-gog-2.0-crossfire-compact-save-restart.json)

The original Hive Supply Crawler comparison adds twelve checkpoints.
Both routes move the original stock unit through (3,3) to (5,3)
and issue the nutrient convoy order. At MY2105 the Hive capital
has adjusted nutrient intake eight with the declared home assignment
and five without one. Surplus and stock are six and fifteen, or three
and twelve. Raw nutrient intake, mineral stock, worked tiles, native
actor positions and the other factions match the recorded scope.
[Original Hive Supply Crawler convoy](state_trace/ai-supply-crawler-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-supply-crawler.json)

The original compact World and Detail Map route adds eleven checkpoints.
It locates both original toolbar tooltips, the shared pane, viewport
anchors and the native camera. The original starts without a painted
overview frame. World clicks move the camera to (19,33) and (25,65).
C restores the camera fields and the same click in Detail keeps them
fixed. The trace measures 140 viewport rectangles, 77 native rectangles
and all original actor and camera coordinate points in the route.
[Alien Crossfire compact minimap](ui/crossfire-minimap-viewport.md) ·
[Original observations](ui/observations/smacx-gog-2.0-crossfire-minimap-viewport.json)

The original compact city Rename route adds twelve checkpoints, 314
viewport rectangles, seventy native logical rectangles and fourteen
actor points. The Chief Librarian dialog shows the original selected
name and the entered name's insertion caret. Cancel retains Gaia's
Landing. The second edit and OK store Trace Port, which appears on
the city and map. Original production, nine minerals and the queues
remain in the recorded native scope.
[Alien Crossfire compact city Rename](ui/crossfire-city-rename.md) ·
[Original observations](ui/observations/smacx-gog-2.0-crossfire-city-rename.json)

The original compact Workshop Upgrade route adds 27 checkpoints and
1,014 painted rectangles. The original first builds Laser Infantry
in slot 66. Its Upgrade quote shows forty credits. Cancel preserves
the unit, designs and treasury. The original focus moves through No
and Yes. Confirmation changes the treasury from 112 to 72 and moves
the same unit and the active project to slot 65. The native locations,
Workshop usage display, and city project are measured independently.
[Alien Crossfire compact Workshop Upgrade](ui/crossfire-workshop-upgrade.md) ·
[Original observations](ui/observations/smacx-gog-2.0-crossfire-workshop-upgrade.json)

The original compact Alien Crossfire Social Engineering route adds
thirteen checkpoints, 1,097 painted viewport rectangles, 504 registered
client and local rectangles and fourteen native actor points. The tour,
four policy rows, ten painted society ratings, effects, three allocation
controls and footer are measured. Cancel restores the original 50/0/50
rates and retains the Labs lock. Reset also shows 50/0/50. The next Psych
increase displays 30/20/50. OK keeps those rates through reopening.
Native allocations, lock bits, draft ratings and original paint are sampled
independently, with all seven players' allocation values and actor state.
[Alien Crossfire compact Social Engineering](ui/crossfire-social-viewport.md) ·
[Original observations](ui/observations/smacx-gog-2.0-crossfire-social-viewport.json)

The original compact Workshop Upgrade shortfall adds eleven checkpoints,
377 viewport rectangles, 84 native and local rectangles and 164 actor
points. In the matched setup without the declared 100-credit bonus, the
original quotes forty credits while the treasury holds twelve. The notice
has one OK response. Down leaves it in place, and Return and a later OK
click each dismiss it. The existing unit, designs, active project and
queues stay in their observed state. The city still offers both tested
designs.
[Alien Crossfire compact Workshop shortfall](ui/crossfire-workshop-upgrade-insufficient.md) ·
[Original observations](ui/observations/smacx-gog-2.0-crossfire-workshop-upgrade-insufficient.json)

The original Hive Crawler mineral convoy adds seven checkpoints. A
declared tile change on arrival at (5,3) preserves the Farm and adds a
Mine and mineral bonus in place of the nutrient bonus. The original AI
writes order 3. The action's return also reads native resource selector
1, independently corroborated through the original human Convoy
dialog. The next upkeep records adjusted mineral intake and surplus of
six and stock of twenty. The prior matched nutrient route has three
and seventeen. The capture samples all seven factions and the Gaian
HUD while the Crawler remains offscreen.
[Original Hive Crawler mineral convoy](state_trace/ai-crawler-minerals-contract.md) ·
[Original observations](state_trace/observations/smacx-gog-2.0-ai-crawler-minerals.json)

The original compact Map zoom and viewport pick adds twelve
checkpoints and 325 painted rectangles. The Map submenu records all
six zoom rows and their shortcut glyphs. The relative Zoom In and
Out clicks close the submenu and keep its parent open. Clicks and
shortcuts sample native zoom 2, 0 and -2, with corresponding tile
pitches and the moving Scout highlight and city caption. Clicking the
empty east tile centers (21,67) while the world stays fixed.
Backspace changes to View mode and C restores (19,67), with lit
view-cursor bounds at both positions.
[Alien Crossfire compact Map zoom and pick](ui/crossfire-map-zoom.md) ·
[Original observations](ui/observations/smacx-gog-2.0-crossfire-map-zoom.json)

The original compact Map zoom presets add 16 checkpoints and
536 viewport rectangles. Actual menu clicks and shortcuts reach
the same Standard In (0), Standard Out (−6), Full In (16) and
Full Out (−14) native zoom values with the target at (19, 67).
Full Out measures an 8 × 4 tile pitch and a (320, 113) pixel origin.
The city and production captions disappear in that view. All seven
factions, their units, bases and treasuries retain their observed state.
[Alien Crossfire compact zoom presets](ui/crossfire-map-zoom-presets.md) ·
[Original observations](ui/observations/smacx-gog-2.0-crossfire-map-zoom-presets.json)

The original compact Pause at End of Turn trace adds two repeat-2
cases with eleven checkpoints and 173 viewport rectangles. Both
check the same draft and issue Hold to the last ready Scout. Cancel
retains the setting off and the original advances to MY2102.
OK leaves the game at MY2101 until a click on Turn Complete.
The six rival units keep their MY2101 positions during the pause
and move during the round. The two paths agree on the observed
MY2102 world and all seven treasuries.
[Alien Crossfire Pause at End](ui/crossfire-pause-at-turn-end.md) ·
[Original observations](ui/observations/smacx-gog-2.0-crossfire-pause-at-turn-end.json)

## Other gameplay and presentation domains

| Domain | Existing original observations | Scenario families still needed |
| --- | --- | --- |
| Launch, setup and first-city journey | Menu selection/navigation including separate classic Start Game, map size, difficulty, custom rules, faction identity and Planetfall geometry, custom dimensions, roster/faction identity, first base and one turn, opening backdrop samples, sampled pod landing and tutorial paths. [UI inventory](ui/README.md) · [Opening sequence](ui/opening-sequence-contract.md) · [Setup controls](state_trace/setup-controls/contract-v1.md) | Intro playback and skip, complete menu/option branch transitions, map/scenario/save selectors, min/max and rejected inputs, stock expansion and mixed rosters, preference side effects and launch/return paths. |
| Map and exploration | Bounded distance routines, selected generated-world dimensions, road and full-movement fungus traces, first-city tile census, rendered anchors, relative and preset zoom stops, eastward pan, and viewport and minimap picking. [Helper contracts](contracts.md) · [Road network](ui/road-network-contract.md) · [Fungus entry](ui/reference-drafts/fungus-full-entry-contract.md) | Additional generation, topology, picking and scroll contexts, additional fog, reveal and shared visibility, altitude and coastlines, landmarks, pods and artifacts, pathfinding and wrapping, map/scenario editor and file round trips. |
| Terrain, terraforming and ecology | Declared land yields and a subset of Former execution, AI Forest completion, menus and road interactions. [Economy contracts](economy/README.md) · [Former work](ui/former-work-contract.md) · [Terraform menu](ui/terraform-menu-work-contract.md) | Sea and advanced orders, work cooperation and automation, completion/cancellation, transport and network infrastructure, height and adjacent effects, ecological damage, random phenomena, sea level and native growth/encounters. |
| Unit orders, travel and support | Selection, Hold/Skip/Wait/Sentry and scoped activation/movement, disbanding and recycling. [UI inventory](ui/README.md) · [Former movement](ui/former-movement-contract.md) · [Unit recycling](ui/unit-recycling-contract.md) | Order/context discovery across unit classes, durable automation, queued routes, stacking and zone restrictions, further naval and air travel, fuel exhaustion, further transport and cargo variants, healing, morale, support/home base, and probe operations. |
| Combat and conquest | Original helper odds and morale, human and Hive attacks, psi, native life, and an ordinary defeated defender followed by a separate Classic ownership transfer. [Defended base capture](ui/classic-conquer-capture.md) | Further air, naval, artillery and stacked combat, retreat, base defense and capture variants, scenario objective completion and conquest victory. |
| Bases, citizens and production | Bounded founding, joining, rename, first-city HUD and citizen choice locations, starvation, startup stocks, switch loss, Choose Production focus, waiting-queue insert and delete, confirmed partial and full Hurry payments and actual Workshop unit births. [UI inventory](ui/README.md) · [Economy](economy/README.md) · [Startup production](ui/initial-production-controls-contract.md) | Multi-city navigation, growth and starvation across conditions, drones/talents/specialists, further allocation and Governor contexts, remaining queue and Hurry branches, facility and Secret Project lifecycles, capture, relocation and loss. |
| Research, economy, social policies and reports | Technology helpers, early progress and two original AI research completions, Laboratory Summary, Datalinks history, Energy Banks and first-turn reserve change, Base Operations and Politics preview, queueing and first-next-turn activation. [Helper contracts](contracts.md) · [Early science](ui/early-science-variants-contract.md) · [Base Operations](state_trace/base-operations-contract.md) | Additional research and unlock paths, policies and cost variants, policy application in other years and factions, Energy/Labs/Psych edits, commerce and inefficiency, maintenance cases, further Datalinks routes, and other reports. |
| Diplomacy, probes, council and endings | First contact, Truce and Treaty, Pact formation and cancellation, trade and borrowing, Probe Team infiltration, Governor and Supreme Leader, Global Trade and Unity salvage. The Economic Victory reaches score, Replay, world exit or continued play. Classic Conquer reaches separate victory and time-limit defeat reports. Transcendence reaches the project chronicle, credits and score. [Trade](ui/planetary-global-trade-vote.md) · [Economic ending](ui/energy-market-ending.md) · [Classic victory](ui/classic-conquer-eradication.md) · [Transcendence](ui/transcendence-projects.md) | Remaining first-contact and negotiation branches, probe missions and counters, further Council outcomes and the Governor call interval, alternate victory and defeat paths, score variants and other post-victory controls. |
| Save/load, settings, maps and scenarios | First-city Save, Cancel and same-process Load, painted selector geometry, and restoration of a retired Workshop design are recorded. One Audio/Visual preference edit covers Cancel and reopening. A fresh Classic single-player Load restores a saved scenario Rover, its remaining movement and all six cities and nine units, with a measured camera recenter. The two cross-edition cases cover acceptance of the tested Classic save in Alien Crossfire and Classic's Load Error for the tested Alien Crossfire save. [Classic fresh load](ui/classic-conquer-save-resume.md) · [Cross-edition load](ui/classic-to-crossfire-load.md) · [Saved-fixture scope](ui/reference-archives/unit-menu-context-saved-v26/README.md) | Other save phases, additional autosave slots and overwrite variants, invalid saves, setup changes and persistent preferences, additional scenario-editor tool branches, map exchange and other save versions across editions. |
| Multiplayer | TCP/IP and Hotseat setup menus, both human handoffs, a protected save and fresh resume, and complete native actors and tiles in the Classic Dogpile views. A protected Play-by-Email save also transfers between private original installations. [Protected save and resume](ui/classic-hotseat-save-resume.md) · [Dogpile world](ui/classic-hotseat-dogpile-world.md) · [Play-by-Email transfer](ui/classic-pbem-transfer.md) | Further rounds and faction combinations, additional Play-by-Email turns, host and join sessions, lobby and role setup, chat, reconnect, network synchronization and failures. |
| Presentation and accessibility | Bounded menu text and ordering, selected HUD values, sampled backdrop/landing visuals. Separate original telemetry proves constructor, destructor and focus/modal writes in an intro-disabled prefix. Repeat-backed captures enumerate the upper map and lower HUD registries, including Preferences, Workshop, Social Engineering and the first-city picker transition. Additional captures measure gameplay menus, Datalinks, reports, prompts, first-city tooltips and world anchors. The Classic title, map menus and Workshop have paired 800×600 and 1024×768 location records. The original Main audio control has a paired virtual PCM capture. The startup movie asset lookup is repeat-verified up to the Wine fault. [Opening movie lookup](ui/opening-movie-request.md) · [Opening art](ui/opening-art-contract.md) · [Pod landing](ui/pod-landing-contract.md) · [Presentation capability record](state_trace/presentation-original-capability-v1.json) | Other native roots, unregistered paint, intermediate lifecycle and focus timing, additional viewport sizes and live resize, more tooltips and their timing, typography, animation frame pacing, video, sound and music requests, individual playback, physical devices and timing. Record audio requests and actual playback separately. |
| Installed data and customization | Declared edits to source labels, faction data, rules and production inputs, with corresponding observed changes. [Installed-data and UI scope](README.md) | Broader rule tables, alternate language/encoding, data precedence and invalid inputs, user scenarios/custom factions, prerequisites, and source-dependent presentation or side effects. |

## Capturing the remaining scenarios

1. Freeze the scenario input with the edition, executable and installed-data
   identities, fixture mutations, random controls, input sequence and expected
   checkpoint plan. Use the same original build only where it runs the
   feature under study.
2. At each action checkpoint capture every player's declared state, every
   native unit and base on the map, the acted-on controls and any intervening
   events. Include entities outside the active player's visibility. A world
   snapshot and a presentation event stream have their own completeness checks.
   Distinguish a verified no-change checkpoint from a missing observer.
3. Record through the existing runner with at least two fresh independent
   executions. Bind the accepted output to inputs and the recorder version.
   Preserve partial, divergent and rejected evidence with its cause. Keep raw
   game files and assets in private capture storage.
4. Update the scenario row and list the observed fields, controls, event
   channels, boundaries and exclusions. Add separate cases for positive,
   rejected and canceled transitions, alternate actors and late-game branches
   where applicable. A completion count requires each in-scope scenario family
   and channel to have an explicit verified result or an outstanding entry.

[Reference isolation](AGENTS.md) · [Reference recorder](compare.py) ·
[All-player recorder and replay](state_trace/run.py) ·
[Checkpoint and field contract](state_trace/schema-contract.md)
