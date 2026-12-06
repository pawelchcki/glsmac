# Classic SMAC tactical combat traces

The five suites contain **10,503 observations from the GOG Classic `terran.exe`**, each verified by two independent runs. The cross-edition matrix accounts for these cases and all 12,919 rows in the archived Alien Crossfire tactical suites. It reports 8,805 full-output matches, 1,060 strength comparisons with one additional SMAX field, and 494 differences involving nerve-gas atrocity dispatch or diplomacy. Another 144 Classic planetary events use an edition-specific diplomacy contract. [Cross-edition matrix and witnesses](edition-diff-ct.md) · [Reference catalog](reference-catalog.json)

| Classic suite | Cases | What the original reports |
| --- | ---: | --- |
| [Strength](strength.md) | 1,060 | Both strengths and morale levels, terrain label and ordered modifiers across common equipment, abilities, projects, bases, terrain, psi and native lifecycle. |
| [Defender selection](defender.md) | 1,345 | Selected vehicle and 2,856 ordered visits with candidate strengths, scores, ties, skipped entries and changes of leader. |
| [Promotion, monoliths and withdrawal](promotion.md) | 1,929 | Morale, healing, monolith disappearance, stack reordering, withdrawal eligibility, seeded damage rounds, escape destination and occupancy. |
| [Battle resolution](resolution.md) | 4,869 | Evaluation and odds, combat and bombardment damage, casualties and roster compaction, gas activation and consequences, base losses and amphibious assault decisions. |
| [Planetary combat](planetary.md) | 1,300 | Ordered orbital interception attempts and sacrifices, pod use, blast scan order, terrain and faction-visible crater changes, victim dispatch and two-party diplomacy. |

## Executables and recording

| Executable | Bytes | SHA-256 |
| --- | ---: | --- |
| Classic SMAC, `terran.exe` | 3,190,840 | `0a61eb3642df750c0d5e516c3e3efeb4ad5ae7e1ce3163617759449327952a01` |
| Alien Crossfire, `terranx.exe` | 3,084,288 | `01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf` |

Classic recordings used CPython 3.13.12, Unicorn 2.1.4 and pefile 2024.8.26. The shared harness and SMAX archives came from revision `80e6e661f95e704ce52f38cd494062ea18648bc2`. Each adapter uses the Classic PE loader's size, hash and layout checks. The contracts describe which stages run continuously and which take caller-supplied state at a checkpoint. Only synthetic case inputs, adapter code, observed outputs and documentation are required to replay the matrix. [Classic runtime](../classic_smac/runtime.py) · [SMAX archive provenance](../combat_tactical/README.md)

From the repository root, set `EXE` to the local Classic executable. Each generator recreates its input file. The recorder writes fresh observations into a new directory after its two runs agree.

```sh
T=tools/behavior-tests
export PYTHONPATH="$T"
OUT="$(mktemp -d)"
for topic in strength defender promotion resolution planetary; do
  python3 "$T/generate_classic_smac_ct_${topic}.py" || exit 1
  "$T/.venv/bin/python" "$T/compare.py" record --repeat 2 --timeout 600 \
    --cases "$T/cases/classic-smac-ct-${topic}.json" \
    --command "$T/.venv/bin/python -m classic_smac_combat.${topic}_original --exe '${EXE}'" \
    --output "$OUT/smac-gog-classic-ct-${topic}.json" || exit 1
done
```

## Verification

All 30 new asset-free tests passed with system CPython 3.14.3. All five generators reproduced the archived case files byte for byte. A second repeat-2 capture of all five suites reproduced every observation, case fingerprint and adapter metadata field. The dedicated catalog passed integrity validation for all 10,503 observations. The native and WASM candidate adapters each reported 10,503 unsupported cases, zero matches, zero mismatches and zero errors.

```sh
T=tools/behavior-tests
PYTHONPATH="$T" python3 -m unittest discover -s "$T" -p 'test_classic_smac_ct_*_original.py' -v
python3 "$T/audit.py" --catalog "$T/classic_smac_combat/reference-catalog.json" --validate-only
PYTHONPATH="$T" python3 -m classic_smac_combat.edition_matrix
```

Of 108 broader comparison, protocol, candidate, catalog and combat tests, 107 passed. The global registration test enumerates catalogs explicitly and reports exactly these five new case files as missing from its combined inventory. [Global registration test](../test_audit.py)
