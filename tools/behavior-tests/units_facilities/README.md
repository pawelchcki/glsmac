# SMAX unit and base reference traces

These five suites record helper results and state transitions for 9,499 cases in the GOG Alien Crossfire 2.0 executable. Each suite ran in two independent adapter processes. The recorder verified identical outputs and metadata across both runs. Every case starts with a fresh synthetic fixture.

| Contract | Cases | What the original reports |
| --- | ---: | --- |
| [Repair and monoliths](repair-contract.md) | 1,079 | Remaining damage, orders and phase bookkeeping for the active and rival vehicles, including owned and foreign project controls |
| [Speed, aircraft fuel, cargo and orbital range](mobility-contract.md) | 4,498 | Movement allowances, flight-turn counters and refuelling decisions, transport capacity and faction drop range |
| [Population and nutrients](growth-contract.md) | 1,471 | Population goal, required Hab facility, nutrient accounting, growth or starvation decision, population and stock at the checkpoint |
| [Facility upkeep and availability](upkeep-contract.md) | 1,347 | Treasury charge, half-credit carry, liquidation refunds and construction eligibility across all 41 ordinary facilities |
| [Unit production](production-contract.md) | 1,104 | Base production-row quote and output flag for the prototype surcharge, including native-unit and colony-plan boundaries |

The availability contract identifies 440 composed queries that execute the original technology and base-rule regions around a Windows filename check. The repair, aircraft and growth contracts name the checkpoints that precede presentation, vehicle destruction or base recalculation.

The adapters check the executable SHA-256, `01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf`, before importing pefile or Unicorn. Captures used CPython 3.13.12, Unicorn 2.1.4 and pefile 2024.8.26. The recorder, common oracle and shared combat runner came from repository revision `19573a092f92cbbb81f1b8ef826cae6a165f3fce`. Each observation file includes source hashes, the suite fingerprint and a fingerprint for every input. The public tests also pin the SHA-256 of each complete canonical observation array.

The native and WASM candidate adapters both report all 9,499 cases as unsupported. These entries are available for future candidate implementation and comparison.

## Verify the evidence

Run from the repository root with system Python. Neither step requires the executable, Unicorn or pefile.

```sh
PYTHONPATH=tools/behavior-tests python3 -m unittest discover \
  -s tools/behavior-tests -p 'test_units_facilities_*_original.py' -v
python3 tools/behavior-tests/audit.py \
  --catalog tools/behavior-tests/units_facilities/reference-catalog.json \
  --validate-only --report /tmp/units-facilities-validation.json
```

## Reproduce a capture

Select `repair`, `mobility`, `growth`, `upkeep` or `production`. The generator recreates the checked-in inputs. The recording command requires a new output path and a local copy of the supported original. Run it from the repository root with the reference dependencies installed in the indicated virtual environment.

```sh
topic=repair
h=tools/behavior-tests
python3 "$h/generate_units_facilities_${topic}.py"
PYTHONPATH="$h" "$h/.venv/bin/python" "$h/compare.py" record \
  --cases "$h/cases/units-facilities-${topic}.json" --repeat 2 --timeout 400 \
  --command "$h/.venv/bin/python -m units_facilities.${topic}_original --exe /path/to/terranx.exe" \
  --output "/tmp/smacx-units-facilities-${topic}-repeat2.json"
```

Compare the fresh record's `suite_sha256`, `reference` and `observations` with the checked-in record. A new capture has its own timestamp. The [reference catalog](reference-catalog.json) supports the same audit command with `--target native` or `--target wasm` in place of `--validate-only` for checking candidate support.
