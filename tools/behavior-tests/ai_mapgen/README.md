# Original AI, map and faction helper traces

These five suites contain 10,976 synthetic cases for the GOG Alien Crossfire 2.0 executable. Each observation was recorded twice in independent adapter processes. A third execution of each suite matched the saved outputs. The recording environment used Python 3.13.12, Unicorn 2.1.4 and pefile 2024.8.26. The executable SHA-256 is `01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf`. [Reference catalog](reference-catalog.json)

| Contract | Cases | What the original reports |
| --- | ---: | --- |
| [Technology valuation and selection](tech.md) | 2,196 | Research and trade values, four priority components, seeded human-slot choices and computer-slot choices on neutral-valued options |
| [Map tiles](map.md) | 4,434 | Elevation in meters, contour, ocean status, climate/rockiness/region edits, and resource and pod classifications |
| [Faction score and rankings](score.md) | 1,213 | Score components and victory bonuses in a two-base world, all-slot might, history and ranking state |
| [Prototype design](design.md) | 1,708 | Original weapon and armor budget choices, chassis selection and reactor level |
| [Zone of control](zoc.md) | 1,425 | Four owner codes on the same map, including competing neighbors, linked vehicle stacks, pacts, visibility and horizontal wrapping |

The fixtures call bounded original helpers with explicitly supplied world state. The technology chooser covers computer slots on paths that complete without a Windows thread-local random draw. Published observations contain the synthetic inputs' fingerprints and outputs. The original adapters require a local, digest-matching executable. System-Python tests use the published evidence.

## Validate the catalog and run the asset-free tests

Run from the repository root.

```sh
dir=tools/behavior-tests
python3 "$dir/audit.py" --catalog "$dir/ai_mapgen/reference-catalog.json" --validate-only
PYTHONPATH="$dir" python3 -m unittest discover -s "$dir" -p 'test_ai_mapgen_*_original.py' -v
```

The native and WASM candidate adapters report all 10,976 cases as unsupported on each target. The global registration test enumerates catalogs explicitly and omits this catalog and the earlier diplomacy-probe catalog. The standalone audit and the suite tests validate the five file pairs here.

## Regenerate inputs and reproduce a recording

Set `topic` to `tech`, `map`, `score`, `design` or `zoc`. The generator reproduces the checked-in case file. The recorder needs an unused output path. Use the original adapter as the comparison command to check a fresh run against the saved evidence.

```sh
topic=design
exe=/path/to/terranx.exe
export PYTHONPATH=tools/behavior-tests
py="$PYTHONPATH/.venv/bin/python"
cases="$PYTHONPATH/cases/ai-mapgen-$topic.json"
record="$PYTHONPATH/observations/smacx-gog-2.0-ai-mapgen-$topic.json"
cmd="$py -m ai_mapgen.${topic}_original --exe \"$exe\""
python3 "$PYTHONPATH/generate_ai_mapgen_${topic}.py"
"$py" "$PYTHONPATH/compare.py" record --repeat 2 --timeout 400 \
    --cases "$cases" --command "$cmd" --output "/tmp/ai-mapgen-$topic-repeat2.json"
"$py" "$PYTHONPATH/compare.py" compare --timeout 400 \
    --cases "$cases" --command "$cmd" --reference "$record"
```
