# Classic SMAC units and base lifecycle traces

Four suites contain **17,289 repeat-2 observations** from the unmodified GOG Classic `terran.exe`. Ten existing Alien Crossfire archives have **16,219** shared cases. The 31 differences occur in the movement and cargo results for two numeric design slots. [Edition matrix and witnesses](edition-diff-ub.md) · [Reference catalog](reference-catalog.json)

| Suite | Classic cases | Recorded behavior |
| --- | ---: | --- |
| [Units](units.md) | 5,171 | Native and conventional repair, monolith response, movement subunits, fuel and refuelling, carrying capacity and orbital drop range |
| [Facilities](facilities.md) | 3,552 | Population caps, nutrient stores, growth decisions, maintenance charges, liquidation, construction eligibility and prototype surcharges |
| [Orbital intake and specialists](orbital.md) | 3,040 | Orbital contributions before worked tiles, role availability and selection, income, five mood rows and the Golden Age predicate |
| [Base lifecycle](lifecycle.md) | 5,526 | Ranked commerce, plunder, deletion and HQ relocation, seeded facility survival, technology awards, growth and starvation, riots, stockpile and Colony Pod cost |

## Reproduce the recordings

The archive pairs use the harness and expansion recordings from Git revision `dce0ce36a33bf2c06559c42e03d71e5904709848`. The inputs are synthetic. Recording used CPython 3.13.12, Unicorn 2.1.4 and pefile 2024.8.26. Each adapter verifies the executable digest before importing the emulator and PE loader. The recorder compares two independent process responses, including metadata, before writing the observations.

| Edition | Executable | SHA-256 |
| --- | --- | --- |
| Classic SMAC | terran.exe | `0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01` |
| Alien Crossfire | terranx.exe | `01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf` |

From repository root, set `topic` to `units`, `facilities`, `orbital` or `lifecycle` and supply the path to Classic. Each new recording has its own timestamp.

```sh
bt=tools/behavior-tests
topic=orbital
classic_exe=/path/to/terran.exe
export PYTHONPATH="$bt"
scratch=$(mktemp -d)
python3 "$bt/generate_classic_smac_ub_${topic}.py"
"$bt/.venv/bin/python" "$bt/compare.py" record --repeat 2 --timeout 600 \
  --cases "$bt/cases/classic-smac-ub-${topic}.json" \
  --command "$bt/.venv/bin/python -m classic_smac_units_base.${topic} --exe '${classic_exe}'" \
  --output "$scratch/smac-gog-classic-ub-${topic}.json"
```

## Verify offline

These commands read the checked-in evidence with system Python. The standalone catalog also supports native and WebAssembly candidate audits. Both targets currently report all 17,289 cases as unsupported. The edition counts measure agreement between the original executables.

```sh
bt=tools/behavior-tests
export PYTHONPATH="$bt"
python3 -m unittest discover -s "$bt" -p 'test_classic_smac_ub_*_original.py' -v
python3 "$bt/audit.py" --catalog "$bt/classic_smac_units_base/reference-catalog.json" --validate-only
python3 -m classic_smac_units_base.edition_matrix
```

All 30 new tests pass with system Python 3.14.3, including with site packages disabled. The repository-wide catalog registration test enumerates catalogs explicitly and reports the four new case files until this standalone catalog is registered. The earlier Classic inventory test globs every Classic filename, including both the existing deep suites and these four suites. [Repository-wide inventory](../test_audit.py) · [Earlier Classic inventory](../test_classic_smac_edition_matrix_original.py)
