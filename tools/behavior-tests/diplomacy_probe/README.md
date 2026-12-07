# Original diplomacy, Council and probe traces

The five suites contain 6,368 synthetic cases recorded against the unmodified
GOG Alien Crossfire 2.0 `terranx.exe`, SHA-256
`01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf`.
Each suite passed two independent recording runs and a third original execution
against the stored outputs. The recording environment used Python 3.13.12,
Unicorn 2.1.4 and pefile 2024.8.26. The standalone catalog pairs each case file
with its recording. The asset-free tests check input, output and executable
fingerprints. [Reference catalog](reference-catalog.json)

| Contract | Cases | What each case observes |
| --- | ---: | --- |
| [Base pricing](pricing.md) | 1,245 | Direct mind-control price and the same base's corner-market contribution in energy credits |
| [Council votes and election eligibility](council-contract.md) | 1,131 | Votes and candidate eligibility for each of the seven faction slots |
| [Friction, mood and patience](friction.md) | 1,081 | Stored and cached friction after each change, mood index and patience in each direction, including surrendered pacts |
| [Probe morale and mission rates](morale.md) | 2,069 | Effective morale, signed result and the exact rate text published to the dialog parameter |
| [Atrocities, sanctions and reputation](atrocity.md) | 842 | Ordinary and major event counters, victim flags, sanction turns, integrity and the resulting directed reputation |

The native and WASM candidate adapters currently report all 6,368 cases as
unsupported on each target. These original observations are available for
future implementation and replay. The global registration test enumerates
catalogs explicitly. Integration needs to add this standalone catalog to that
list for the new inputs and observations to pass repository-wide registration.

## Verify the evidence without game assets

Run from the repository root with system Python.

```sh
python3 tools/behavior-tests/audit.py \
  --catalog tools/behavior-tests/diplomacy_probe/reference-catalog.json --validate-only
PYTHONPATH=tools/behavior-tests python3 -m unittest discover \
  -s tools/behavior-tests -p 'test_diplomacy_probe_*_original.py' -v
```

## Reproduce an original recording

Set `topic` to `pricing`, `council`, `friction`, `morale` or `atrocity`. The
example writes a new record outside the checkout and compares a fresh execution
to the checked-in evidence. The recorder requires an unused output path.

```sh
topic=pricing
exe=/path/to/terranx.exe
export PYTHONPATH=tools/behavior-tests
python="$PYTHONPATH/.venv/bin/python"
cases="$PYTHONPATH/cases/diplomacy-probe-$topic.json"
record="$PYTHONPATH/observations/smacx-gog-2.0-diplomacy-probe-$topic.json"
command="$python -m diplomacy_probe.${topic}_original --exe \"$exe\""
"$python" "$PYTHONPATH/compare.py" record --repeat 2 --timeout 400 \
  --cases "$cases" --command "$command" --output "/tmp/diplomacy-probe-$topic-repeat2.json"
"$python" "$PYTHONPATH/compare.py" compare --timeout 400 \
  --cases "$cases" --command "$command" --reference "$record"
```

Each contract documents the fixture and the end of the observed call sequence.
Unit subversion computes its quote inside the probe mission dialog. Tech theft
enters technology selection or acquisition. Per-base trade energy is calculated
inside the broader base-energy update. Those paths, Council resolution
outcomes and actual mission success or detection remain open.
