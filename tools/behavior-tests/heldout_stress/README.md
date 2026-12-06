# Held-out SMAX stress suites

These five suites contain 8,733 distinct synthetic inputs for 46 algorithms. Each expected output came from three matching executions of the pinned GOG Alien Crossfire 2.0 executable through one of 35 existing original adapters. Two executions produced the recording and a third checked it. The standalone [reference catalog](reference-catalog.json) pairs the five case files with their observations.

| Suite | Cases | Algorithms | Original adapters |
| --- | ---: | ---: | ---: |
| [Combat](combat.md) | 1,600 | 5 | 5 |
| [Economy](economy.md) | 1,600 | 5 | 5 |
| [World rules](world.md) | 2,205 | 11 | 5 |
| [Diplomacy, probes, units and facilities](diplomacy-units.md) | 1,600 | 10 | 10 |
| [AI and Alien Crossfire](ai-smax.md) | 1,728 | 15 | 10 |

## Held-out identity and replay

A case is identified for exclusion by its algorithm and the protocol's canonical JSON representation of its entire input. IDs, descriptions and expected outputs do not participate. Object field order is immaterial. Array order and JSON types are preserved. Each generator reads every other repository `cases/*.json` corpus, including older blind suites and nested corpora, excluding exactly the five files in this catalog. It rejects previously seen inputs before assigning a new case ID. The asset-free tests independently check every stored pair against that corpus and across the five new files. They also regenerate each suite in two interpreter processes with different hash seeds.

At capture time the exclusion corpus contained 100,457 rows in 504 files, with 84,572 distinct pairs. A separate scan checked 46 additional inputs in 13 tracked protocol suites outside those directories. Both scans found zero collisions. Held-out identity is measured on inputs. Different inputs can legitimately give the same answer.

For blind evaluation, supply only the case request to the candidate and keep the observation files on the comparison side. The two candidate audits at this revision reported 8,733 unsupported cases apiece, zero mismatches and zero errors. Candidate implementation and end-to-end gameplay remain open. The standalone catalog is outside the release lanes and the repository-wide registration test's explicit catalog list.

## Verify without game assets

Run from the checkout root with system Python. The tests bind every input to its observation and verify the exact recorded-file bytes, canonical observation arrays, executable identity and dispatcher provenance. They also check the fingerprints of the complete third-run comparison reports. The latter include the matching case IDs in order, aggregate counts and metadata reported by the fresh adapters. The [fingerprints](fingerprints.json) permit verifying the saved evidence offline.

```sh
export PYTHONPATH=tools/behavior-tests
python3 -m unittest discover -s tools/behavior-tests -p 'test_heldout_stress_*_original.py' -v
python3 tools/behavior-tests/audit.py --validate-only \
  --catalog tools/behavior-tests/heldout_stress/reference-catalog.json \
  --report /tmp/heldout-stress-validation.json
```

## Reproduce an original recording

The source adapters and comparison protocol came from harness revision `a43a23c3c9f5636207e84d7039ac9049090c318e`. Input generation and asset-free testing used CPython 3.14.3. Recording used CPython 3.13.12, Unicorn 2.1.4 and pefile 2024.8.26. The supported `terranx.exe` is 3,084,288 bytes with SHA-256 `01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf`. The social-engineering adapter also fingerprints the adjacent stock rules and faction files.

Choose a topic from `combat`, `economy`, `world`, `diplomacy-units` or `ai-smax`. The generator restores that topic's case file. The recorder requires a fresh output path. The dispatcher partitions the request by verified adapter, forwards the original observations in request order and retains the complete provenance returned by each child process.

```bash
topic=world
exe=/path/to/terranx.exe
export PYTHONPATH=tools/behavior-tests
py="$PYTHONPATH/.venv/bin/python"
cases="$PYTHONPATH/cases/heldout-stress-$topic.json"
record="$PYTHONPATH/observations/smacx-gog-2.0-heldout-stress-$topic.json"
command="$py -m heldout_stress.original --exe \"$exe\""
scratch=$(mktemp -d)
python3 "$PYTHONPATH/generate_heldout_stress_${topic//-/_}.py"
"$py" "$PYTHONPATH/compare.py" record --repeat 2 --timeout 600 \
  --cases "$cases" --command "$command" --output "$scratch/repeat2.json"
"$py" "$PYTHONPATH/compare.py" compare --timeout 600 \
  --cases "$cases" --command "$command" --reference "$record" --report "$scratch/third.json"
```

A fresh recording has a new capture timestamp. Its suite fingerprint, canonical observation array and reference metadata can be compared directly to the checked-in record. The reference reports describe bounded synthetic fixtures for the expansion executable.
