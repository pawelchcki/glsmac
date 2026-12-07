# Artillery duel and bombardment strengths

`combat.artillery_strengths.v1` measures the two integer strengths and the ordered modifier lists produced by GOG SMAX 2.0 `battle_compute`. The 354 duel cases cover every ordered pair of the eight altitude levels, stock and custom rule percentages, asymmetric weapons and morale. The 300 bombardment cases pair a land gun or surface ship with a conventional land defender, varying armor, elevation, bunker and sensor placement.

| Input | Unit and bounds |
| --- | --- |
| `mode` | `duel` requests weapon-to-weapon artillery strength (native flags 3). `bombardment` requests artillery versus a non-artillery defender (flags 1). |
| `attacker`, `defender` | Each has `triad` of `land` or `sea`, `altitude` in original integer elevation levels (land 3–7, water 0–2), signed component ratings `weapon` 1–24 and `armor` 1–12, and stored vehicle `morale` 0–6. |
| `bunker` | Boolean. A true value places a bunker on the bombardment target. |
| `sensor` | One defender-owned Sensor Array on the target at (2, 0), nearby at (3, 1), distant at (7, 7), or absent. The values are `target`, `near`, `distant`, and `none`. Coordinates use original staggered-map units. Duels require an absent sensor and bunker. |
| `altitude_percent`, `land_guns_percent`, `sensor_percent` | Integer rule values in percentage points, 0–100. The stock values are 25 per elevation level, 50 for land-based guns against ships in duels, and 25 for a sensor. |

The fixture places undamaged units owned by factions 1 and 2 at (0, 0) and (2, 0) on a flat 8×8 map. Both have fission reactors, neutral faction and social morale, and conventional combat plans. Land artillery has Heavy Artillery, and ships use a foil chassis. Bombardment targets have infantry chassis and zero abilities. Other squares are clear lowland. Bases, projects and faction combat bonuses are absent and unrelated combat-percentage fields are held at zero.

| Output | Observed state |
| --- | --- |
| `strengths` | Attacker and defender strength, in the engine's integer combat-strength units, read from the two caller-supplied output words. |
| `morale` | Attacker and defender combat morale as written by the original helpers, in integer levels. |
| `modifiers` | The attacker and defender lists, in native display order. Each entry has a `label` token copied by the original code from the synthetic text table and a signed `percent` from its parallel modifier array. |
| `battle_state` | The two integer battle-state scratch words after the call. |
| `terrain_label` | The final terrain-label scratch pointer, expressed as its synthetic token or null if untouched. The land-target fixtures can leave `rocky` in this scratch slot even when the displayed modifier is `open_ground`. |

For a level-5 land attacker against a level-3 land target, with both morale levels at 3 and a bunker, the stock percentage cases report 1728 attack and 864 defense with the distant sensor. Moving the sensor to (3, 1) yields 1080 defense and adds a 25-point entry after the bunker entry.

Each case starts a fresh, memory-checked Unicorn instance. The two 25-element coordinate-offset tables for the sensor scan come from the fingerprinted executable. The bombardment scan has a bounded allowance of 5,000 instructions. The shared conventional fixture used for this capture is `combat_original.py` with SHA-256 `0b115322a174d1580ba19161dce01edcfa054b44aefe37d33fbfd49b15a48f04`. The observation metadata identifies the executable, emulator and adapter sources.

The caller supplies the battle mode. Fire eligibility, targeting and range, target selection, hit and damage rolls, bombardment damage caps, destruction, psi, aircraft, bases and their facilities, and the rendered battle window lie outside the contract. The observations measure the expansion executable only.

## Reproduction

Run from the checkout root with the reference dependencies installed. Record into a fresh path.

```sh
python3 tools/behavior-tests/generate_combat_artillery.py
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --repeat 2 --timeout 120 --cases tools/behavior-tests/cases/combat-artillery.json \
  --command 'tools/behavior-tests/.venv/bin/python -m combat.combat_artillery_original --exe ../smac-assets/terranx.exe' \
  --output /tmp/combat-artillery-observations.json
```
