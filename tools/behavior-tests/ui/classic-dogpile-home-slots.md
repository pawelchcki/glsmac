# Classic Dogpile unit home-slot correction

The original Classic Dogpile packages contain a field named `home_slot` that reads the signed short at byte 12 of the 52-byte unit record. The original home slot is the signed short at byte 46. Use the corrected observations in this document for home-base relationships. The frozen [opening package](classic-hotseat-dogpile-world.md) and [seeded package](classic-hotseat-dogpile-seeded.md) still provide their original actor, tile and replay baselines.

[Declared inputs](cases/classic-dogpile-home-slots.json) · [Original recorder](classic_dogpile_home_slots_original.py) · [Corrected observations](observations/smac-gog-classic-dogpile-home-slots.json) · [Projection contract](classic_dogpile_home_slots_contract.py) · [Asset-free tests](../test_classic_dogpile_home_slots.py)

## Verified scope

Two fresh sequential repetitions exercise the shipped Dogpile opening and the declared seed 1, 2 and 3 Believer turns. The recorder compares every live legacy checkpoint in full against its frozen world, including all native tile rows and unit fields. At each settled checkpoint it reads byte 12 and byte 46 together from every live original unit record. Each byte-12 read equals the value in the older package.

| Original checkpoint | Unit rows read | Corrected home values |
| --- | ---: | ---: |
| Hive map ready | 64 | 63 |
| Spartan objectives closed | 64 | 63 |
| Seed 1, second Hive incoming call | 63 | 62 |
| Seed 2, second Hive incoming call | 64 | 63 |
| Seed 3, second Hive incoming call | 66 | 65 |

In both opening snapshots unit 50 is the Spartan Trained Chaos Speeder at (8,48). Byte 12 reads 0, which resolves to Sheng-Ji Yang Base. Byte 46 reads 11, which resolves to Assassin's Redoubt. The original Spartan unit card independently paints **Assassin's Redoubt**. The seeded captures also match the painted home of the Hive ECM Plasma Garrison at (3,39) to its corrected native home. The painted bounds use 1024×768 viewport pixels with a
top-left origin. The selected unit tile uses the original Dogpile map coordinates.

Raw captures and full corrected world snapshots stay private. Each correction binds the complete historical observation file SHA-256, the exact source case and a JSON Pointer to the original checkpoint state. The checkpoint retains the canonical hash of that state and the canonical hash of the corrected state. The per-unit rows retain the original unit ID, native slot, observed byte 12, corrected home slot and resolved original base ID and name. A home slot of −1 resolves to no base. The projection contract's `corrected_world(legacy, correction)` checks both hashes and all unit/base identities. It returns the world with exactly the observed `home_slot` replacements.

The older world and seeded packages are historical replay baselines. The seeded, Believer and Intelligence captures include the historical field indirectly in whole-world equality guards. Their specific behavior assertions use observed positions, ownership, counts and viewport state. Conquer and Play-by-Email read byte 46 independently. The correction applies to the five named Dogpile checkpoints on the pinned Classic build.

## Reproduce

Use the original Dogpile dependencies and set `SMAC_UI_WINDOWS_PYTHON_ROOT`. The recorder opens four separate original copies per repetition.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-dogpile-home-slots.json \
  --command 'python3 tools/behavior-tests/ui/classic_dogpile_home_slots_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-dogpile-home-slots-raw' \
  --output /tmp/smac-gog-classic-dogpile-home-slots.json --timeout 600 --repeat 2 --jobs 1

PYTHONPATH=tools/behavior-tests python3 -m unittest test_classic_dogpile_home_slots
```
