# Wave 2 held-out original-game stress suites

Each of the five suites exercises a bounded set of gameplay decisions on a pinned original executable. Two independent executions of every input produced the recording. A third execution matched every output, including ordered decisions and changes to game state. The [reference catalog](reference-catalog.json) pairs each input file with its recording.

| Suite | Cases | Verified adapters | Examples of controlled inputs and observed decisions |
| --- | ---: | ---: | --- |
| [Combat tactical](../combat_tactical/README.md) | 1,600 | 5 | Equal-strength defenders and one-hit-point differences, morale and withdrawal, damage caps, amphibious gates, orbital and Flechette interception, blast footprints and craters |
| [Base lifecycle](../base_lifecycle/README.md) | 1,600 | 5 | Satellite inventories around population caps, specialist thresholds, tied base rankings and absent trade partners, plunder and facility survival, growth, Golden Age, riots and Stockpile Energy |
| [AI strategy](../ai_strategy/README.md) | 1,632 | 5 | 136 cases per algorithm, spanning ordered policy scores, production claims and retooling, worker and specialist assignments, directed attack preferences, colony sites, Former orders and fleet upgrades |
| [Planet events](../planet_events/README.md) | 2,264 | 5 | Native stack capture, warming and shoreline visibility, planetpearls, pod and artifact decisions, calendar and scoring boundaries, victory, all 22 random-event selection indices, stack movement, designs, sensors and Formers |
| [Classic SMAC](../classic_smac/README.md) | 1,680 | 14 | 60 single-control pairs per adapter in the Classic, [deep](../classic_smac_deep/README.md) and [tactical](../classic_smac_combat/README.md) libraries |

The Classic pairs hold the rest of the fixture fixed. Examples include hurry payments just below and at the early-hurry threshold, component budgets one unit below and at the component cost, designations in defender stacks, and one remaining orbital defense attempt versus an exhausted inventory. The linked contracts specify each checkpoint, its units, the supplied fixture state and where execution stops.

## Input exclusion and blind evaluation

The unit of exclusion is the algorithm name and the canonical JSON of the whole input, across both editions. This preserves JSON types and array order and ignores IDs, object key order, labels and expected outputs. Each generator reads every other repository `cases/*.json`, including nested directories, the Wave 1 suites and any Wave 2 siblings already present. It rejects duplicate proposals before assigning an ID. Sampling uses fixed seeds and public fixture inputs. The Classic and planetary generators also reuse bounded input shapes from the earlier suites.

An independent scan found **8,776 distinct Wave 2 inputs** and zero duplicates within a suite, between suites or against the 193,745 prior rows in 539 files (147,015 distinct prior inputs). The asset-free tests repeat the scan against the current checkout and regenerate all five suites under two Python hash seeds.

For a blind evaluation, pass the probe request to the candidate and keep the observation file on the comparison side. The native and WebAssembly candidate audits each matched 120 Classic human research-cost cases. They reported 8,656 unsupported cases, zero mismatches and zero errors. The evidence covers the adapter checkpoints listed above. Complete turns, interactive battles and full-game equivalence remain outside its scope.

## Verify the evidence without game assets

Run from the checkout root with system Python. The tests validate the case and suite fingerprints, the original executable for each adapter, the recorded file bytes and the digest of each complete third-run report. Each report includes per-case statuses, order, totals and metadata from the fresh adapter processes. [Recording and replay digests](fingerprints.json)

```sh
T=tools/behavior-tests
PYTHONPATH="$T" python3 -S -m unittest discover -s "$T" -p 'test_heldout_v2_*_original.py' -v
python3 "$T/audit.py" --catalog "$T/heldout_stress_v2/reference-catalog.json" \
  --validate-only --report /tmp/heldout-v2-validation.json
```

Wave 2 has a standalone catalog. The repository-wide inventory test enumerates catalogs explicitly and reports the five Wave 2 suites as unregistered.

## Reproduce an original recording

The verified child adapters and comparison protocol came from harness revision `aae39e6dd4db0b3f16122a8c9068d19303b9e120`. Input generation and asset-free testing used CPython 3.14.3. Recording and third replay used CPython 3.13.12, Unicorn 2.1.4 and pefile 2024.8.26.

| GOG executable | Bytes | SHA-256 |
| --- | ---: | --- |
| SMAX 2.0 `terranx.exe` | 3,084,288 | `01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf` |
| Classic SMAC `terran.exe` | 3,190,840 | `0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01` |

Set `install` to the local game directory with the original executables and stock data. Choose one of `combat-tactical`, `base-lifecycle`, `ai-strategy`, `planet-events` or `classic-smac`. The dispatcher selects an edition before routing shared algorithm names. It delegates to the existing adapter CLIs and preserves each child's provenance. The following Bash commands regenerate the cases, capture twice to a fresh path, and compare a third original execution with the published record.

```bash
T=tools/behavior-tests
export PYTHONPATH="$T"
topic=classic-smac
install=/path/to/game
py="$T/.venv/bin/python"
cases="$T/cases/heldout-v2-$topic.json"
if [[ "$topic" == classic-smac ]]; then
  exe="$install/terran.exe"
  record="$T/observations/smac-gog-classic-heldout-v2-classic.json"
else
  exe="$install/terranx.exe"
  record="$T/observations/smacx-gog-2.0-heldout-v2-$topic.json"
fi
scratch=$(mktemp -d)
command="$py -m heldout_stress_v2.original --suite $topic --exe \"$exe\""
python3 "$T/generate_heldout_v2_${topic//-/_}.py"
"$py" "$T/compare.py" record --repeat 2 --timeout 600 --cases "$cases" \
  --command "$command" --output "$scratch/repeat2.json"
"$py" "$T/compare.py" compare --timeout 600 --cases "$cases" \
  --command "$command" --reference "$record" --report "$scratch/third.json"
```

A new recording gets a new capture timestamp. Its suite fingerprint, observations and reference metadata can be compared directly with the published record.
