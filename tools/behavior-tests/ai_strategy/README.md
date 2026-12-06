# Original AI strategic and base decisions

Five suites contain **13,366 original-game cases**. Each observation required two independent executions of the pinned GOG Alien Crossfire 2.0 executable through `compare.py record --repeat 2`. A third execution matched every published output. The catalog binds each input to its observation. [Reference catalog](reference-catalog.json)

| Suite | Cases | What was observed |
| --- | ---: | --- |
| [Social engineering](social.md) | 1,141 | Four recommended policy models and 39,013 ordered candidate scores across technology access, faction goals, population and rival relations |
| [Base production](production.md) | 4,663 | Unit choices and alternatives in a one-base economy, priority claims on unit/facility/project scores, retool classes, maintenance and prototype demand |
| [Governor and specialists](governor.md) | 3,260 | Worked tiles, specialist slots, intake, base flags and the choice among seven specialists |
| [Diplomatic attack preference](diplomacy.md) | 1,388 | Attack decisions with directed treaties, headquarters, regional force balances and an optional supporter |
| [Colony, former and upgrade decisions](colony.md) | 2,914 | Settlement location values, proposed former orders and fleet upgrade decisions with vehicle, queue and treasury effects |

The executable SHA-256 is `01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf`. The recording environment used Python 3.13.12, Unicorn 2.1.4 and pefile 2024.8.26. Each adapter checks the executable fingerprint before loading the optional reference dependencies. The observations carry executable and adapter provenance. Synthetic worlds and rule tables define the callable scope in each contract.

The native and WASM candidate adapters report all 13,366 cases as unsupported on each target. Complete AI turns, autonomous design pruning, and choosing between live facility and secret-project builds remain open. The repository-wide registration test enumerates catalogs explicitly and currently reports these five case files as unregistered. The standalone audit below validates all five file pairs.

## Validate without installed game assets

Run from the root of the checkout.

```sh
d=tools/behavior-tests
python3 "$d/audit.py" --catalog "$d/ai_strategy/reference-catalog.json" --validate-only
PYTHONPATH="$d" python3 -m unittest discover -s "$d" -p 'test_ai_strategy_*_original.py' -v
```

## Reproduce a recording

Set `topic` to `social`, `production`, `governor`, `diplomacy` or `colony`. The generator deterministically recreates the checked-in inputs. The recording command below uses a fresh temporary directory. The final comparison runs the original once more against the published evidence.

```sh
topic=governor
exe=/path/to/terranx.exe
d=tools/behavior-tests
export PYTHONPATH="$d"
py="$d/.venv/bin/python"
cases="$d/cases/ai-strategy-$topic.json"
record="$d/observations/smacx-gog-2.0-ai-strategy-$topic.json"
cmd="$py -m ai_strategy.${topic}_original --exe \"$exe\""
capture_dir=$(mktemp -d)
python3 "$d/generate_ai_strategy_${topic}.py"
"$py" "$d/compare.py" record --repeat 2 --timeout 400 \
    --cases "$cases" --command "$cmd" --output "$capture_dir/capture.json"
"$py" "$d/compare.py" compare --timeout 400 \
    --cases "$cases" --command "$cmd" --reference "$record"
```
