# Classic SMAC original tracing library

Four repeat-2 recordings cover **16,590** synthetic gameplay cases in GOG Classic SMAC. The checked-in comparison pairs 15,279 of them with Alien Crossfire observations. The 102 differences are confined to hurry quotes and payments for production ID −68. [Edition comparison and witness](edition-diff.md) · [Reference catalog](reference-catalog.json)

| Suite | Classic cases | Contract |
| --- | ---: | --- |
| Core | 7,618 | [Map, technology, human research cost, growth, industry and prototype prices](core-contract.md) |
| Combat | 2,199 | [Conventional strengths, morale checkpoints, strategic psi and terrain labels](combat.md) |
| Economy | 4,382 | [Seven factions × 256 social policies, upheaval, hurry, energy and inefficiency](economy-contract.md) |
| Tiles | 2,391 | [Base squares, workers, land and sea improvements, fungus and Former work](tiles-contract.md) |

## Executables and runtime

| GOG executable | Bytes | SHA-256 |
| --- | ---: | --- |
| Classic `terran.exe` | 3,190,840 | `0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01` |
| Alien Crossfire `terranx.exe` | 3,084,288 | `01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf` |

The capture environment used Python 3.13.12, Unicorn 2.1.4 and pefile 2024.8.26. The Classic loader checks the executable size and SHA-256 before importing either optional dependency. Each case initializes fresh state. The recorder compares complete responses and implementation metadata on two independent runs. The economy adapter also verifies the stock Classic social rules and seven faction files beside the executable. Their digests appear in its recording. [Pinned dependencies](../requirements-reference.txt) · [Classic loader](runtime.py)

## Asset-free verification

Run from the repository root. The unit tests verify deterministic generation, input bounds, capture provenance, recorded witnesses, cross-edition output equality and the exact hurry differences.

```sh
PYTHONPATH=tools/behavior-tests python3 -m unittest discover \
  -s tools/behavior-tests -p 'test_classic_smac_*_original.py' -v
python3 tools/behavior-tests/audit.py \
  --catalog tools/behavior-tests/classic_smac/reference-catalog.json --validate-only
PYTHONPATH=tools/behavior-tests python3 -m classic_smac.edition_matrix
```

The branch-wide inventory test in `test_audit.py` enumerates reference catalogs explicitly. At base `07a62075` its list omits the Classic catalog, so that inventory assertion reports these four suites as unregistered. The standalone Classic audit validates all four records.

## Recording from a local installation

Select `core`, `combat`, `economy` or `tiles`. Set `classic_exe` to the local unmodified executable and select a fresh output path. The generator reads synthetic fixture definitions independently of the observations.

```sh
topic=core
classic_exe=/path/to/terran.exe
bt=tools/behavior-tests
python3 "$bt/generate_classic_smac_${topic}.py"
PYTHONPATH="$bt" "$bt/.venv/bin/python" "$bt/compare.py" record \
  --cases "$bt/cases/classic-smac-${topic}.json" --repeat 2 --timeout 600 \
  --command "$bt/.venv/bin/python -m classic_smac.${topic} --exe '${classic_exe}'" \
  --output "/tmp/smac-gog-classic-${topic}-repeat2.json"
```

The host-native and WebAssembly GLSMAC core adapters also matched all 7,618 Classic core cases. A separate headless WebAssembly replay matched the 1,080 archived SMAX base-square and land-worker cases that agree with Classic. Three display-free candidate suites covering research cost, prototype cost and terraforming rules passed 44 scenarios and 156 assertions. The candidate runs used the helper sources at base commit `07a6207517c40a3561a36208ee842ff891161287` and the headless WASM binary with SHA-256 `09a50531130049cffa1d7ec6fc04c10675415dcc714de05299b806a81b6efa9e`.
