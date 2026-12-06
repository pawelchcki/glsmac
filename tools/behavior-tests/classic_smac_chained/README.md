# Classic SMAC chained scenarios

The four adapters run 2,208 synthetic scenarios in the pinned Classic executable. Each scenario keeps one Unicorn world from the first gameplay call through the last readback. The standalone catalog binds the Classic evidence to the same case IDs, algorithms and typed inputs as the archived SMAX suites. The comparison visits every checkpoint in order, including nested round damage, unit records, citizen rows, notice lists and individual Council queries. [Reference catalog](reference-catalog.json) · [Checkpoint-by-checkpoint edition diff](edition-diff-chained.md)

| Classic contract | SMAX counterpart | Cases | Checkpoints per case | Equal checkpoints |
| --- | --- | ---: | ---: | ---: |
| [Economy](economy.md) | [Economy](../chained_scenarios/economy.md) | 432 | 12 | 5,184 / 5,184 |
| [Combat](combat.md) | [Combat](../chained_scenarios/combat.md) | 432 | 9 | 3,888 / 3,888 |
| [Diplomacy](diplomacy.md) | [Diplomacy and Council](../chained_scenarios/diplomacy-council.md) | 576 | 32 | 16,632 / 18,432 |
| [Base lifecycle](lifecycle.md) | [Base lifecycle](../chained_scenarios/base-lifecycle.md) | 768 | 15 | 11,520 / 11,520 |

Across all four suites, 37,224 of 39,024 paired checkpoints agree. The SMAX diplomacy fixture gives faction 1 an alien trait. Classic records seven votes for that faction and SMAX records zero, with corresponding changes to election eligibility. In 72 ordinary-atrocity cases Classic also requests a sanction tip. The sanction duration and subsequent mind-control quotes agree for those cases. The report lists each affected position and a witness. [Diplomacy comparison](edition-diff-chained.md#diplomacy)

## Recording and isolation

| Edition | Pinned executable | Size in bytes | SHA-256 |
| --- | --- | ---: | --- |
| Classic SMAC | terran.exe | 3,190,840 | `0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01` |
| Alien Crossfire | terranx.exe | 3,084,288 | `01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf` |

Classic recordings used CPython 3.13.12, Unicorn 2.1.4 and pefile 2024.8.26. The existing harness and fixture modules are from revision `30988f055c297761f807617a16142dbc5eb7261f`. Each Classic record includes the executable and adapter fingerprints, engine and dependency versions, suite hash and per-case input hashes. The comparison uses the checked-in repeat-2 SMAX observations. [SMAX recording provenance](../chained_scenarios/README.md)

Economy, diplomacy and lifecycle restore an initialized Classic CPU, stack and writable memory before each case. Combat builds a fresh address-bounded Unicorn instance per case from the fingerprinted Classic image. Game writes and random state persist across each chain. Separate repeat-2 runs with reversed case order reproduced all 2,208 Classic outputs by case ID. The contracts describe where the harness supplies UI choices or environmental services and where each native call or bounded caller segment ends.

## Replay without game assets

Run from the repository root with system Python. The diff prints the regenerated report, and the tests check it against the committed copy.

```sh
b=tools/behavior-tests
export PYTHONPATH="$b"
notes=/tmp/smac-tracing-notes/classic-chained-scenarios
mkdir -p "$notes"
python3 -S -m unittest discover -s "$b" -p 'test_classic_smac_chain_*_original.py' -v
python3 -S -m classic_smac_chained.edition_diff
python3 "$b/audit.py" --catalog "$b/classic_smac_chained/reference-catalog.json" \
  --validate-only --report "$notes/validation.json"
```

The native and WASM candidate adapters report all 2,208 cases as unsupported. The repository-wide inventory includes all four Classic suites through the standalone catalog. [Global inventory test](../test_audit.py) · [Cross-edition coverage](../original-trace-coverage.md#classic-and-alien-crossfire-comparisons)

## Reproduce the Classic evidence

Set `EXE` to a local copy of the pinned terran.exe. The generator mirrors the published SMAX synthetic cases. The recorder compares two complete, independently executed responses before writing a fresh output file.

```sh
set -eu
b=tools/behavior-tests
export PYTHONPATH="$b"
notes=/tmp/smac-tracing-notes/classic-chained-scenarios
mkdir -p "$notes"
out=$(mktemp -d "$notes/record.XXXXXX")
python3 "$b/generate_classic_smac_chain_cases.py"
for topic in economy combat diplomacy lifecycle; do
  "$b/.venv/bin/python" "$b/compare.py" record --repeat 2 --timeout 600 \
    --cases "$b/cases/classic-smac-chain-$topic.json" \
    --command "$b/.venv/bin/python -m classic_smac_chained.${topic}_original --exe \"$EXE\"" \
    --output "$out/smac-gog-classic-chain-$topic.json"
done
```
