# Tracing framework

Start with `trace_cli.py doctor` to check the evidence in a checkout. Use `replay-diff` when you need to know whether a GLSMAC target agrees with a recording.

## What the framework measures

- **Original capture.** A synthetic case names a versioned contract and supplies its typed input. For x86 probes, `UnicornRuntime` verifies the local GOG executable's SHA-256 against the requested edition before running bounded 32-bit calls. The capture environment pins Unicorn 2.1.4 and pefile 2024.8.26. The recorder requires identical results and provenance from two independent executions, then binds each observation to its case and suite fingerprints. [Runtime](unicorn_runtime.py) · [Capture protocol](README.md#capture-or-compare-with-the-original)
- **Evidence inventory.** The 28 catalogs register 201 reference suites across Alien Crossfire (`terranx.exe`) and Classic SMAC (`terran.exe`). The broader audit binds 582 recording files, including records outside the catalogs. A recorded row establishes what the original did on that input. Candidate agreement requires an executed comparison on the named target. [Coverage ledger](original-trace-coverage.md)
- **Blind and chained suites.** The two held-out collections exclude previously used contract and typed-input pairs across editions. Only requests reach the candidate. The comparator retains the answers. In the chained scenarios, each case starts with fresh fixture state and keeps one Unicorn world across its calls, so later checkpoints include the effects of earlier decisions. The two editions have 39,024 paired checkpoints across 2,208 cases. [Held-out wave 1](heldout_stress/README.md) · [Wave 2](heldout_stress_v2/README.md) · [Chained edition comparison](classic_smac_chained/edition-diff-chained.md)
- **World checkpoints.** `game.state_trace.v1` follows all players, units and bases through a declared action sequence. Its nine optional profiles cover diplomacy, council, social engineering, research, workshop, combat events, probe events, ecology and presentation. The coverage bridge relates standalone contracts to these domains, core fields or extensions. Only observed world payloads contribute to checkpoint coverage. [World contract](state_trace/schema-contract.md) · [Profile fields and fixtures](state_trace/profiles/README.md) · [Coverage bridge](state_trace/profiles/coverage_bridge.py)

## Inspect a checkout

Run from the repository root with system Python. These commands read checked-in evidence and a synthetic world fixture.

```sh
b=tools/behavior-tests
cli="$b/trace_cli.py"
python3 "$cli" doctor                         # Registration, hashes, mappings and schemas
python3 "$cli" audit --format markdown        # Active, excluded and unbound evidence
python3 "$cli" invariants --format markdown   # Schemas and same-input cross-edition outputs
python3 "$cli" coverage --format markdown     # Counts by edition, domain and adapter
python3 "$cli" registry --edition paired --only-with-heldout
python3 "$cli" replay-diff --suite same-row-distance --validate-only

f="$b/state_trace/profiles/fixtures"
python3 "$cli" state-diff --case-input "$f/case-input.json" \
  --reference "$f/trace.json" --candidate "$f/trace.json" --format markdown
```

For a real divergence, pass the raw case input and the two corresponding output objects containing `checkpoints`. The report identifies the first differing checkpoint and field. To execute a helper candidate, use the replay commands below.

## Add a repeat-2 suite and wire candidate parity

1. **Define the contract and cases.** Specify the edition, units, controlled globals and RNG inputs, checkpoint order, outputs, and where observation stops. Give each case a unique ID, a versioned `algorithm` and an `input` object in a new `cases/*.json`. Include boundary cases and observable state changes. [Case format](cases/map-distance.json) · [Bounded contracts](contracts.md)

2. **Capture the original.** On a reference machine, install the pinned packages in a local virtual environment. The adapter verifies its executable, initializes the fixture, restores it before each case and reads the original's results. Below is a reproducible capture of the existing map-distance suite. Substitute the new case file and its verified adapter for a new suite. Set `EXE` to the local GOG `terranx.exe` for this example. [Reference dependencies](requirements-reference.txt) · [Recorder](compare.py)

   ```sh
   b=tools/behavior-tests
   scratch=$(mktemp -d)
   cases="$b/cases/map-distance.json"
   runner="$b/.venv/bin/python $b/original.py --exe \"$EXE\""
   python3 "$b/compare.py" record --repeat 2 --cases "$cases" \
     --command "$runner" --output "$scratch/repeat2.json"
   ```

3. **Register the evidence.** For a new suite, put the recorder's output at a fresh path under `observations/`. Add one `references` entry with a unique `id`, `cases` path and `observations` path. Collection `reference-catalog.json` paths are relative to `tools/behavior-tests/`. If you create a catalog for shared-root cases, include it in the inventory test's explicit catalog list. Map each new standalone algorithm to reviewed scopes in the coverage bridge. For a genuine edition difference or schema variant, publish the comparison and cite it in the invariant check. Run `doctor`, `invariants` and `test_audit` to verify registration and bindings. [Catalog example](classic_smac_chained/reference-catalog.json) · [Inventory test](test_audit.py) · [Invariant checks](trace_invariants.py)

4. **Implement and replay the candidate.** Give a fresh implementation context only the contract, synthetic cases, recorded observations and existing GLSMAC source. For helper contracts, expose the GLSMAC operation through `glsmac.cpp` and register its input encoding and output type in `glsmac.py`. A specialized runner also needs a dispatch route and a coverage entry. Replay the registered suite ID on both targets. Native helper replay needs a C++23 compiler. WASM helper replay needs Emscripten and Node. [Helper adapter](glsmac.py) · [Target dispatch](replay_diff.py) · [Adapter inventory](trace_coverage_report.py)

   ```sh
   suite=same-row-distance
   python3 "$cli" replay-diff --suite "$suite" --target native --format markdown
   python3 "$cli" replay-diff --suite "$suite" --target wasm --format markdown
   ```

   Record the target, revision and matched, mismatched, unsupported and error counts. Preserve differing case IDs and field paths for regression tests. Credit only matched cases on the target that executed them.

## Clean-room boundary

Keep original executables, byte dumps, disassembly, decompiled pseudocode, translated original algorithms and private research notes outside the checkout. The reference adapter may contain verified addresses, fixture setup and unit conversions. It must execute the original for its answers and reject unknown fingerprints or unsupported inputs. Preserve recorded case and observation values. Add new evidence at new paths. Keep original research material out of candidate implementation contexts. [Behavior-test rules](AGENTS.md)
