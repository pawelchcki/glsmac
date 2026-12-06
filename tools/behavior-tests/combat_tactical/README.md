# Original tactical combat traces

The five suites contain **12,919 repeat-2 observations** from GOG Alien Crossfire 2.0. They extend Wave 1 from basic strengths, artillery strength, interceptor dispatch, production morale, strategic psi and terrain defense into tactical decisions and changes to game state. [Wave 1 scope](../combat/README.md) · [Tactical reference catalog](reference-catalog.json)

| Contract | Cases | What the original reports |
| --- | ---: | --- |
| [Tactical strengths](strength_contract.md) | 1,268 | Conventional and psi strength, both morale slots, ordered percentages and labels, and terrain and battle state. Includes independent ability, PLANET, facility, project, native lifecycle and terrain controls. |
| [Defender selection](defender-contract.md) | 1,345 | Selected vehicle and 2,856 ordered candidate visits, including skipped defenders, comparison scores, ties and changes of leader. |
| [Promotion, monoliths and withdrawal](promotion_contract.md) | 1,977 | Stored and effective morale, healing, monolith disappearance, stack reordering, withdrawal eligibility, seeded damage, actual escape destinations and tile occupancy. |
| [Odds, bombardment and battle resolution](resolution_contract.md) | 4,869 | Evaluation return, displayed odds, round sequences, damage floors, eligible stack casualties, actual roster compaction, gas activation and consequences, base population loss and amphibious assault gates. |
| [Planet Busters and strategic defense](planetary_contract.md) | 3,460 | Ordered ODP and Flechette attempts, remaining pods, blast search coordinates, crater terrain and improvements, selected atrocity recipient and two-party diplomacy changes. |

The full-function calls and the instruction ranges within larger callers have different entry conditions. The individual contracts specify which state is supplied, what the original decides and the exact stopping point. For example, the original chose and moved a retreating unit in the land withdrawal traces. The blast-footprint trace stops at the first occupied tile's removal dispatch. Rendering, human weapon-use prompts, full city ownership transfer and a continuous strike through global climate recalculation remain outside these suites.

Two requested modifiers produced neutral contrasts. Varying the defender's PLANET rating alone preserved the recorded psi outcomes in the independent PLANET matrix. Changing base population from one to sixteen preserved the strength outputs in all 108 paired base fixtures. The separate assault cases demonstrate when the original changes population after combat. [Strength contrasts](strength_contract.md) · [Base assault contract](resolution_contract.md)

## Provenance and verification

The recording runtime was CPython 3.13.12 with Unicorn 2.1.4 and pefile 2024.8.26. The executable is 3,084,288 bytes with SHA-256 `01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf`. The shared reference harness came from repository revision `7bbad617f36cb544bff249528ed7d7b80f79ae82`. The observation files bind the inputs and identify their adapters. Each adapter verifies the executable before loading optional modules and creates fresh synthetic state for each case. Each of the two recorder runs starts a separate adapter process.

The 41 tactical unit tests passed with system Python 3.14.3. Catalog validation verified all suite and case fingerprints. The native and WASM candidate adapters each reported 12,919 unsupported cases, zero matches, zero mismatches and zero errors. These contracts remain outside candidate passing totals.

Of 106 broader harness and Wave 1 tests, 77 passed, 28 skipped and one failed. The repository-wide registration test enumerates catalogs explicitly and omits the tactical catalog. It reports exactly the five new case files as missing from its combined inventory. [Registration test](../test_audit.py)

Run the asset-free checks from the repository root.

```sh
T=tools/behavior-tests
PYTHONPATH="$T" python3 -m unittest discover -s "$T" -p 'test_combat_tactical_*_original.py' -v
python3 "$T/audit.py" --catalog "$T/combat_tactical/reference-catalog.json" --validate-only
```

For a fresh recording, set `EXE` to the supported local executable and choose an empty output directory. The generator recreates only the synthetic cases. The recorder writes observations after both complete runs agree.

```sh
T=tools/behavior-tests
OUT="$(mktemp -d)"
for topic in strength defender promotion resolution planetary; do
  python3 "$T/generate_combat_tactical_${topic}.py" || exit 1
  PYTHONPATH="$T" "$T/.venv/bin/python" "$T/compare.py" record \
    --repeat 2 --timeout 600 --cases "$T/cases/combat-tactical-${topic}.json" \
    --command "$T/.venv/bin/python -m combat_tactical.${topic}_original --exe '${EXE}'" \
    --output "$OUT/smacx-gog-2.0-combat-tactical-${topic}.json" || exit 1
done
```
