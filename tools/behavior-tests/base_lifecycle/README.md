# Original base lifecycle traces

Five suites contain **9,776 cases** recorded from the unmodified GOG Alien Crossfire 2.0 `terranx.exe` with `compare.py record --repeat 2`. Each adapter measures original x86 instructions against a fresh synthetic fixture. The case generators use system Python and contain only inputs. The [reference catalog](reference-catalog.json) pairs every suite with its recording.

| Contract | Cases | Observation |
| --- | ---: | --- |
| [Orbital satellites](satellites.md) | 1,676 | Four base intake rows before worked tiles, across independent orbital inventories, population caps, Aerospace Complex, Space Elevator and Cloudbase Academy ownership |
| [Specialists](specialists.md) | 2,036 | Chooser eligibility for seven stock roles, default and upgraded assignments, economy/psych/labs, five mood rows and the subsequent Golden Age predicate |
| [Inter-faction commerce](commerce.md) | 1,173 | Actual base rank and peer lookup sequence, two directions of commerce, faction bonuses, sanctions, Governor, Global Trade Pact and resulting base intake |
| [Capture and plunder](capture.md) | 1,661 | Credit transfers, population, base deletion, HQ relocation, seeded facility survival, project host slots and bounded AI technology awards |
| [Growth and upkeep](growth.md) | 3,230 | Nutrient threshold and rollover, post-growth recalculation, Cloning Vats, starvation, age and riot state transitions, Stockpile Energy and Colony Pod population cost |

The executable is 3,084,288 bytes with SHA-256 `01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf`. Recording used Python 3.13.12, Unicorn 2.1.4 and pefile 2024.8.26. The harness base revision is `49fd9239718ffae98deaa10d34f07e31d48e98e7`. The observations bind each case to its input fingerprint and identify the adapter sources. A third original execution matched all 9,776 checked-in outputs. Each contract describes the original execution boundaries and synthetic inputs.

## Verify the checked-in evidence

Run at repository root. All 38 new tests passed on system Python 3.14.3, including with site packages disabled. They exercise the generators, malformed inputs, binary fingerprint gates, recorded boundary cases and catalog integrity.

```sh
export PYTHONPATH=tools/behavior-tests
python3 -m unittest discover -s "$PYTHONPATH" -p 'test_base_lifecycle_*_original.py' -v
python3 "$PYTHONPATH/audit.py" --catalog "$PYTHONPATH/base_lifecycle/reference-catalog.json" \
  --validate-only --report /tmp/base-lifecycle-evidence-audit.json
```

The native and WASM candidate adapters report the new contracts as unsupported. The standalone catalog can be audited directly. The repository-wide registration test enumerates catalogs explicitly and reports the five new case files until the integration track adds this catalog to that list. With the optional emulator dependencies installed, the existing explicit-instruction-limit guard test also fails on the harness base revision. It expects a 10,000-instruction ceiling and an earlier error string from the legacy oracle.

## Regenerate and replay

Set `topic` to a contract filename stem from the table. Use the local reference virtual environment and an unused output path. The example runs the generator, records two independent original executions, then compares a fresh original execution with the checked-in reference.

```sh
export PYTHONPATH=tools/behavior-tests
topic=growth
exe=/path/to/terranx.exe
python="$PYTHONPATH/.venv/bin/python"
cases="$PYTHONPATH/cases/base-lifecycle-$topic.json"
record="$PYTHONPATH/observations/smacx-gog-2.0-base-lifecycle-$topic.json"
adapter="$python -m base_lifecycle.${topic}_original --exe \"$exe\""
scratch=$(mktemp -d)

python3 "$PYTHONPATH/generate_base_lifecycle_$topic.py"
"$python" "$PYTHONPATH/compare.py" record --repeat 2 --timeout 400 \
  --command "$adapter" --cases "$cases" --output "$scratch/$topic.json"
"$python" "$PYTHONPATH/compare.py" compare --timeout 400 \
  --command "$adapter" --cases "$cases" --reference "$record"
```

The recorded version is the expansion executable. The individual contracts delimit particular simulation and UI decision points. Classic `terran.exe`, human technology selection among multiple eligible choices, riot damage, manual obliteration orders and full-turn treasury settlement remain outside these measurements.
