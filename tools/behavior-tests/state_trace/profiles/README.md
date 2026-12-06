# Multi-turn state trace profiles

These tools build and compare ordinary `game.state_trace.v1` checkpoints. Start with the synthetic scenario below to try a regression across four turns, three players and nine optional domains. All commands run from the repository root with system Python 3.11+.

## Find the first divergence

This example changes one damage roll at `combat` and one treasury balance at `works`. The fixture's example assertion allows the damage roll to vary between 0 and 2 hit points. The treasury balance still requires exact agreement.

```sh
export PYTHONPATH=tools/behavior-tests
python3 - <<'PY'
from copy import deepcopy
from compare import read_json
from state_trace.profiles.diff_explainer import explain_diff, render_markdown
from state_trace.profiles.golden_fixtures import FIXTURES, load_fixture

fixture = load_fixture()
reference = fixture["output"]
candidate = deepcopy(reference)
points = {point["id"]: point["state"] for point in candidate["checkpoints"]}
points["combat"]["combat_event"]["events"][0]["damage"]["attacker"] = 2
points["works"]["social_engineering"]["players"]["amber"]["credits"] -= 1

report = explain_diff(reference, candidate, fixture["input"],
                      random_bounds=read_json(FIXTURES / "combat-bounds.json"))
print(render_markdown(report))
PY
```

For file-based comparisons, give the CLI the case input and the two raw output objects containing `checkpoints`. This self-comparison exits 0. Substitute an adapter's output for the second copy of `trace.json` to investigate a run.

```sh
profiles=tools/behavior-tests/state_trace/profiles
python3 "$profiles/diff_explainer.py" \
  --case-input "$profiles/fixtures/case-input.json" \
  --reference "$profiles/fixtures/trace.json" \
  --candidate "$profiles/fixtures/trace.json" --format markdown
```

Use `--format json` for every changed field and its values. Strict comparison is the default. `--random-bounds FILE` accepts inclusive numeric intervals scoped to a single checkpoint and path. The reference value must lie in the interval, and the candidate must supply the same numeric type. An allowed change remains visible in the exact difference count. Declare bounds from the scenario contract before inspecting a candidate. The example interval is an invented test condition.

`first_divergence` groups every domain that changed at the earliest checkpoint. `first_unaccepted_divergence` identifies the earliest observed candidates for root-cause investigation. `first_plan_deviation` includes the index and both checkpoint identities when the sequences disagree. `later_cascade_candidates` identifies subsequent checkpoints with unaccepted differences. Trace order establishes when a difference became visible. A causal explanation requires a controlled replay.

Entity paths use JSON segments. A player, unit or base uses its logical ID, a design uses its faction and slot, and a directed diplomatic relation uses its owner and peer. For example, `["social_engineering","players","amber","credits"]` names one faction's treasury. The event path in the bounds file selects the first combat with attacker `kite` and defender `skiff`. Presentation uses channel, object ID, lifecycle kind and occurrence. Probe actions use actor, target, action and occurrence. Bloom positions use x, y and occurrence. Occurrence counts start at zero for each identity within a checkpoint. Relative order changes remain observable.

CLI exit codes are 0 for agreement under the selected assertions, 1 for a mismatch or declared coverage gap, and 2 for invalid input. The reference must match the requested plan. Diagnosing an existing pair of outputs runs neither engine. Use the existing scenario runner for evidence binding and strict recorded replay. [State trace runner](../README.md)

## Build a checkpoint and compare digests

```python
from state_trace.profiles.builder import build_checkpoint, build_snapshot, domain_digests

state = build_snapshot(
    turn=1, map={"width": 4, "height": 2},
    players=[{"id": "amber"}, {"id": "indigo"}], units=[], bases=[],
    combat_event={"schema": "combat_event.v1", "events": []},
)
opening = build_checkpoint("opening", "initial", state, coverage={"combat_event": True})
opening_hashes = domain_digests(opening["state"])
```

Supply the entire observed roster and its units and bases, including opponents. Add a tagged domain as a keyword argument. An empty event list records a quiet interval. Omitting a profile leaves it outside that snapshot. Declare a missing requested observation with a false coverage flag. Use `validate_reference_output(output, case_input)` to check the assembled trace against its complete action plan.

`normalize_snapshot(state)` validates the state through the shared wire contract and returns a detached copy. Dictionary keys sort deterministically, including tile maps and directed relations. Core player, unit and base arrays sort by logical ID. Diplomacy mask positions, design slots in wire order, tech lists, bloom order, and all event sequences retain their recorded ordering, including simultaneous media events. Historical projections and opaque extensions follow the existing wire validator. [Frozen schema](../schema-contract.md)

`domain_digests` returns the SHA-256 of each present top-level state value in protocol-canonical JSON after normalization. Compare keys as well as hashes at each aligned checkpoint. A changed digest identifies the domain to inspect. A domain can diverge and reconverge between two matching endpoints. Coverage and checkpoint IDs live outside the state and are checked by the explainer.

| Profile | Identity and observations |
| --- | --- |
| `diplomacy` | Ordered mask roster, six flags per faction, directed peer friction and commerce, sunspots duration in turns |
| `council` | Seated faction, vote weight and ballot, proposal, governor, winner, phase and cooldowns |
| `social_engineering` | Faction's four models and eleven ratings in native order, allocation percentages, energy credits and upkeep |
| `research` | Faction's target, accumulated labs, owned and available technology IDs, directed or blind mode |
| `workshop` | Faction and design slot, chassis, weapon, armor, reactor, abilities and lifecycle flags |
| `combat_event` | Attacker and defender IDs, relative odds, modifiers, damage, casualties, retreat and battle flags |
| `probe_event` | Acting unit, target and mission, cost in credits, morale and three outcome flags |
| `ecology` | Eco-damage by city, clean minerals by faction, warming and sea-level steps, bloom coordinates |
| `presentation` | Window/dialog text, widget focus and selection, animation frames, media sources and lifecycle times in milliseconds since scenario start |

## Synthetic fixtures

[Case input](fixtures/case-input.json) contains the initial world, ordered actions and checkpoint plan. [Trace](fixtures/trace.json) contains independently editable full snapshots. All names, values, transitions and media sources describe the invented scenario. They carry no original-game evidence.

| Turn | Checkpoint | Observation |
| --- | --- | --- |
| 1 | `opening` | Three factions including native life, both cities, the opponent's unit and quiet event streams |
| 1 | `combat` | Combat odds and damage, a casualty whose ID survives in the event |
| 2 | `works` | Hurried production, new unit, next project, social switch, treasury and lab progress |
| 3 | `ballot` | Weighted seats, uncast vote, dialog and widget creation |
| 3 | `accord` | Council resolution, treaty, directed trade, probe expenditure and widget teardown |
| 4 | `bloom` | Eco-damage, two bloom tiles, native unit, psi combat and retreat |
| 4 | `screening` | Window and overlapping audio, music, animation and video lifecycles with tied timestamps |

`load_fixture()` returns a fresh validated input/output pair. `boundary_examples()` exercises [legal wire values](fixtures/boundaries.json), including a zero odds weight, the highest roster bit, an uncast ballot, a full allocation to labs, and repeated bloom positions. Each variant isolates one field for schema testing. `rejection_examples()` applies each [invalid mutation](fixtures/rejections.json) to a fresh copy of the named checkpoint. Each rejection includes a label and the expected validator diagnostic.

## Connect helper evidence to world observations

```sh
python3 tools/behavior-tests/state_trace/profiles/coverage_bridge.py --format markdown
```

Use `--format json` for algorithm-level mappings and evidence counts. The helper column counts active observation rows bound to the named helper catalogs. The wider standalone count includes UI and uncataloged recordings. World checkpoint columns distinguish typed, legacy and absent payloads. A recorded strength formula can be relevant to `combat_event` while the number of world checkpoints with a tagged combat profile is zero. One helper can relate to several profiles. Core and extension scopes identify observations such as unit movement and terrain that fall outside the nine tagged shapes. New algorithm IDs appear under `unmapped_algorithms` until classified. Synthetic fixtures supply unit-test coverage only.

## Verification

```sh
PYTHONPATH=tools/behavior-tests python3 -m unittest \
  test_state_trace_profiles_builder test_state_trace_profiles_diff \
  test_state_trace_profiles_bridge test_domain_schemas test_trace_audit test_replay_diff -v
```
