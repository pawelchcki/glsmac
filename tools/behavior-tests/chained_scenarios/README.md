# Chained original-executable scenarios

Four suites follow **2,208 synthetic scenarios** through **39,024 ordered checkpoints** in the GOG Alien Crossfire 2.0 executable. Each case uses one initialized Unicorn memory image from its first call to its last. The adapters schedule the actions and read the results. The executable makes the gameplay decisions. Each contract identifies the full calls, bounded caller segments, readback fields and environmental services used in its fixture. [Standalone reference catalog](reference-catalog.json)

| Suite | Scenarios | Checkpoints per scenario | What carries across steps |
| --- | ---: | ---: | --- |
| [Economy](economy.md) | 432 | 12 | Policy confirmation writes all 11 pending ratings and debits the treasury. The hurry handler spends the remaining credits. Support charges enter the mineral ledger, and psych spending reaches the citizen rows. |
| [Combat](combat.md) | 432 | 9 | The selected defender's strength enters the round calculation. The surviving design is followed through promotion, casualty removal, roster compaction and a monolith visit. |
| [Diplomacy and Council](diplomacy-council.md) | 576 | 32 | Treaty and atrocity changes persist through friction, mood, patience, Council queries for all seven factions, proposal eligibility, probe morale and a second mind-control price comparison. |
| [Base lifecycle](base-lifecycle.md) | 768 | 15 | Worked land and orbital intake feed specialist assignments, growth, mood and Stockpile Energy. Capture then uses the resulting population and determines plunder and facility survival. |

Every output has a `checkpoints` array in execution order. Each element names its `step`. Combat rounds, modifier lists and citizen rows are nested inside the corresponding checkpoint. For example, the 6,640 individual damage writes in combat count as detail within the 432 round-loop checkpoints.

The pinned executable is 3,084,288 bytes with SHA-256 `01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf`. Recordings used CPython 3.13.12, Unicorn 2.1.4 and pefile 2024.8.26. Shared harness and fixture code came from revision `0d33dcb1cdcf353f2af69227d5df3c835e0c49fe`. Each observation file records the adapter fingerprint and binds the complete input suite and individual cases to their hashes.

A second repeat-2 recording with the entire case order reversed reproduced all 2,208 outputs by case ID, including the recorded intermediate checkpoints. System Python 3.14.3 passed all 24 asset-free tests for these suites.

## Validate and reproduce

From the repository root, the following commands validate the frozen evidence and exercise cross-step and paired-case checks using system Python.

```sh
b=tools/behavior-tests
notes=/tmp/smac-tracing-notes/chained-original-scenarios
mkdir -p "$notes"
PYTHONPATH="$b" python3 -S -m unittest discover -s "$b" -p 'test_chained_scenarios_*_original.py' -v
python3 "$b/audit.py" --catalog "$b/chained_scenarios/reference-catalog.json" \
  --validate-only --report "$notes/validation.json"
```

Set `EXE` to a local copy of the pinned executable. Each generator writes only synthetic inputs. Each recorder starts two independent adapter processes and writes evidence after the complete responses agree. This Bash example uses a fresh directory for new recordings.

```bash
set -e
b=tools/behavior-tests
export PYTHONPATH="$b"
notes=/tmp/smac-tracing-notes/chained-original-scenarios
mkdir -p "$notes"
out=$(mktemp -d "$notes/record.XXXXXX")
for topic in economy combat diplomacy-council base-lifecycle; do
  stem=${topic//-/_}
  module=${stem}_original
  if [[ $topic == combat ]]; then module=combat_chain_original; fi
  python3 "$b/generate_chained_scenarios_${stem}.py"
  "$b/.venv/bin/python" "$b/compare.py" record --repeat 2 --timeout 600 \
    --cases "$b/cases/chained-scenarios-$topic.json" \
    --command "$b/.venv/bin/python -m chained_scenarios.$module --exe \"$EXE\"" \
    --output "$out/smacx-gog-2.0-chained-scenarios-$topic.json"
done
```

The native and WASM candidate adapters report all four contracts as unsupported. These observations are original-only evidence. The repository-wide `test_every_recorded_suite_is_registered_exactly_once` enumerates catalogs explicitly and reports the four new case files as missing from its combined inventory. The standalone catalog covers all four case and observation pairs. [Global inventory test](../test_audit.py)
