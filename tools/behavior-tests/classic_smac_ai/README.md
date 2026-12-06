# Classic SMAC strategic AI reference

Five suites record **12,682** Classic decisions and compare them with **13,366** archived Alien Crossfire cases. Of the 12,682 pairs, 12,486 agree on the entire output. The 196 differing pairs involve production retool classes, conditional facility upkeep or the expansion’s optional settlement water mode. The comparison identifies all 684 expansion-only fixtures and can print both outputs for each difference. [Edition diff and witnesses](edition-diff-ai.md) · [Classic reference catalog](reference-catalog.json)

| Suite | Classic cases | Captured decision |
| --- | ---: | --- |
| [Social engineering](social.md) | 1,141 | Four recommended policy models and 39,013 ordered candidate scores |
| [Production](production.md) | 3,991 | Unit and alternate choices, recomputed base state, claims, retool classes, maintenance and prototype demand |
| [Governor](governor.md) | 3,260 | Worked coordinates and mask, specialist slots, resource intake, base flags and choice among seven specialists |
| [Diplomacy](diplomacy.md) | 1,376 | Terrestrial attack preference with directed treaties, regional forces, headquarters and an optional supporter |
| [Colony, former and fleet](colony.md) | 2,914 | Settlement values, proposed former orders and offered upgrades with both factions’ treasury, vehicle and queue effects |

The cases execute selected original functions in synthetic worlds. The Classic recorder requires identical outputs and reference metadata in two separate Unicorn processes. Each case restores its fixture or starts a fresh emulation. A third Classic execution matched every published output. An independent replay of the pinned SMAX executable matched all 13,366 outputs in the five expansion archives. The SMAX archives and paired contracts are from repository revision `033674c7ac93c2625391549e6e6b3ce3c28cb500`. Reference recording used CPython 3.13.12, Unicorn 2.1.4 and pefile 2024.8.26. [SMAX contract index](../ai_strategy/README.md) · [Reference dependencies](../requirements-reference.txt)

| Edition | Executable | SHA-256 |
| --- | --- | --- |
| Classic SMAC | `terran.exe` | `0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01` |
| Alien Crossfire | `terranx.exe` | `01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf` |

## Verify without game assets

Run these commands from the checkout root with system Python.

```sh
d=tools/behavior-tests
export PYTHONPATH="$d"
python3 -m unittest discover -s "$d" -p 'test_classic_smac_ai_*_original.py' -v
python3 "$d/audit.py" --catalog "$d/classic_smac_ai/reference-catalog.json" --validate-only
python3 -m classic_smac_ai.edition_matrix --table
```

The native and WASM candidate adapters report all 12,682 cases as unsupported on each target. Complete AI turns, facility and project selection under live competition, and proposing replacement designs remain outside this reference. Two broader inventory tests fail with these filenames. The repository-wide test compares every suite with a fixed list of catalogs that omits this one. The earlier Classic test collects all Classic filenames and compares them with its original four-suite catalog. The standalone audit validates all five new file pairs. [Repository-wide inventory](../test_audit.py) · [Earlier Classic inventory](../test_classic_smac_edition_matrix_original.py)

## Reproduce a Classic archive

Set `topic` to any of `social`, `production`, `governor`, `diplomacy` or `colony`. The generator reproduces the checked-in suite using synthetic inputs. The following commands capture a fresh repeat-2 archive in a temporary directory, then run the original against the published observations.

```sh
topic=governor
exe=/path/to/terran.exe
d=tools/behavior-tests
export PYTHONPATH="$d"
py="$d/.venv/bin/python"
cases="$d/cases/classic-smac-ai-$topic.json"
observations="$d/observations/smac-gog-classic-ai-$topic.json"
runner="$py -m classic_smac_ai.${topic}_original --exe '$exe'"
capture_dir=$(mktemp -d)
python3 "$d/generate_classic_smac_ai_$topic.py"
"$py" "$d/compare.py" record --repeat 2 --timeout 600 \
    --cases "$cases" --command "$runner" --output "$capture_dir/capture.json"
"$py" "$d/compare.py" compare --timeout 600 \
    --cases "$cases" --command "$runner" --reference "$observations"
```
