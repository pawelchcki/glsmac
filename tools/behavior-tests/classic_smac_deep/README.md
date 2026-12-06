# Classic SMAC deep original tracing

Five repeat-2 recordings cover **21,724** synthetic gameplay cases in GOG Classic SMAC. The edition matrix compares them with 16 Alien Crossfire archives and identifies every shared-input difference. [Deep edition matrix and witnesses](edition-diff-deep.md) · [Reference catalog](reference-catalog.json)

| Suite | Classic cases | Recorded behavior |
| --- | ---: | --- |
| [Diplomacy and probe teams](diplomacy.md) | 5,025 | Mind-control and corner-market prices, probe morale and rates, friction, mood, patience, Council votes and eligibility, atrocities and reputation |
| [Combat, movement and design costs](combat-world.md) | 4,944 | Artillery, interception dispatch, adjacent movement, one- and two-ability prototype costs and single-unit upgrade prices |
| [Base ecology and garrison](ecology-garrison.md) | 1,334 | Terraforming weight, mineral accounts, eco-damage, force upkeep, police, pacifism and ordered citizen rows |
| [AI helpers, scores and ZOC](ai-mapgen.md) | 5,987 | Technology valuation and seeded choices, component selection, faction might, rankings, score and zone of control |
| [Map helpers](ai-map.md) | 4,434 | Elevation, climate/region edits and seeded resource/pod queries |

## Reproduce a capture

The reference runner reads a local unmodified `terran.exe` and verifies its size and SHA-256 before importing pefile or Unicorn. Each case initializes synthetic state. The recorder starts two independent adapter processes and compares all outputs and implementation metadata before writing the record. The recorded environment used CPython 3.13.12, pefile 2024.8.26 and Unicorn 2.1.4. The inherited harness and SMAX archives are from base revision `d58b3c7e660e56b5021a067a7e7612eb5d8a206d`. The catalog and adapters in this revision reproduce the deep recordings. [Shared gated loader](../classic_smac/runtime.py) · [Pinned dependencies](../requirements-reference.txt)

| Edition | Executable | SHA-256 |
| --- | --- | --- |
| Classic | `terran.exe` | `0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01` |
| Alien Crossfire | `terranx.exe` | `01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf` |

Select `diplomacy`, `combat-world`, `ecology-garrison`, `ai-mapgen` or `ai-map`. The following Bash commands run from the repository root. Set `classic_exe` to the installed executable and choose a fresh output path.

```sh
bt=tools/behavior-tests
topic=ecology-garrison
module=${topic//-/_}
classic_exe=/path/to/terran.exe
export PYTHONPATH="$bt"
python3 "$bt/generate_classic_smac_deep_${module}.py"
"$bt/.venv/bin/python" "$bt/compare.py" record --repeat 2 --timeout 600 \
  --cases "$bt/cases/classic-smac-deep-${topic}.json" \
  --command "$bt/.venv/bin/python -m classic_smac_deep.${module} --exe '${classic_exe}'" \
  --output "/tmp/smac-gog-classic-deep-${topic}-repeat2.json"
```

## Verify offline

```sh
bt=tools/behavior-tests
PYTHONPATH="$bt" python3 -m unittest discover -s "$bt" -p 'test_classic_smac_deep_*_original.py' -v
python3 "$bt/audit.py" --catalog "$bt/classic_smac_deep/reference-catalog.json" --validate-only
PYTHONPATH="$bt" python3 -m classic_smac_deep.edition_matrix --table
```

The standalone audit validates all 21,724 records. Both the native and WebAssembly candidate adapters report all 21,724 as unsupported. These counts describe the original executables. The existing repo-wide catalog inventory enumerates catalogs explicitly, and the older Classic inventory globs both generations of filenames. With this independent deep catalog, those two inventory assertions fail. [Repo-wide inventory](../test_audit.py) · [Earlier Classic inventory](../test_classic_smac_edition_matrix_original.py)
