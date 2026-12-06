# Classic SMAC planetary events and deep diplomacy

Five original-only suites contain **26,792** Classic fixtures. They cover every one of the **26,791** fixtures in the five planetary-events and five deep-diplomacy SMAX archives, plus a Classic Ascent-production control. Every Classic observation comes from two independent executions of the pinned GOG `terran.exe` under Unicorn. Fresh executions of the pinned `terranx.exe` reproduced all ten SMAX archives. [Edition differences](edition-diff-pe.md) · [Reference catalog](reference-catalog.json)

| Classic suite | Cases | Scope |
| --- | ---: | --- |
| [Ecology](ecology.md) | 4,864 | Native capture and stack transfer, bloom and spawn decisions, warming, Council climate schedules, shorelines and planetpearls |
| [Pods and rules](pods-rules.md) | 7,748 | Monoliths, artifact fallback and study, rating and score, market and victory checks, transcendence and seeded event indices |
| [Stacks](stacks.md) | 3,656 | Vehicle links and tile flags, component aggregates, design eligibility, sensor coverage and Former actions |
| [Diplomacy](diplomacy.md) | 7,700 | Treaties, trade, loans, map transfers, probe decisions and technology acquisition |
| [Council](diplomacy-council.md) | 2,824 | Proposal order, cooldowns, AI preferences and ballots for seven factions, and energy or technology terms for buying votes |

The Classic executable is 3,190,840 bytes with SHA-256 `0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01`. The SMAX executable is 3,084,288 bytes with SHA-256 `01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf`. The recording environment used Python 3.13.12, Unicorn 2.1.4 and pefile 2024.8.26 on harness base `81bd3414dac07f2a8b3c3b8c741a7cc963afe2d8`. The catalog splits Council from the remaining 7,700 diplomacy cases to respect the protocol's 10,000-case limit.

## Verify the checked-in evidence

From the repository root, system Python can validate the original evidence, repeat metadata, deterministic generators, complete comparison matrix and decision witnesses without an executable or emulator dependency.

```sh
h=tools/behavior-tests
PYTHONPATH="$h" python3 -m unittest discover -s "$h" -p 'test_classic_smac_pe_*_original.py' -v
python3 "$h/audit.py" --catalog "$h/classic_smac_events/reference-catalog.json" \
    --validate-only --report /tmp/classic-pe-validation.json
```

All 28 suite and edition-matrix tests passed with system Python 3.14.3. Original replay reproduced all 26,792 Classic outputs. The native and WASM candidate dispatchers each reported 26,792 unsupported cases and zero errors.

Two repository-wide registration checks remain red. The audit test enumerates catalogs explicitly and omits the five new evidence pairs. The older Classic edition-matrix test applies a global filename pattern to its original catalog and already failed on the harness base. The standalone catalog validates all five suites.

## Reproduce a Classic recording

Set `topic` to `ecology`, `pods-rules`, `stacks`, `diplomacy` or `diplomacy-council`. The generators preserve the shared expansion fixtures and require only system Python. Recording requires the local executable and pinned reference environment. The capture command writes to a new temporary directory. The final command runs the original once more against the stored evidence.

```sh
topic=ecology
exe=/path/to/terran.exe
h=tools/behavior-tests
export PYTHONPATH="$h"
python="$h/.venv/bin/python"
module=$(printf '%s' "$topic" | tr '-' '_')
cases="$h/cases/classic-smac-pe-$topic.json"
record="$h/observations/smac-gog-classic-pe-$topic.json"
command="$python -m classic_smac_events.${module}_original --exe \"$exe\""
scratch=$(mktemp -d)
python3 "$h/generate_classic_smac_pe_$module.py"
"$python" "$h/compare.py" record --repeat 2 --timeout 600 \
    --cases "$cases" --command "$command" --output "$scratch/$topic.json"
"$python" "$h/compare.py" compare --timeout 600 \
    --cases "$cases" --command "$command" --reference "$record"
```
