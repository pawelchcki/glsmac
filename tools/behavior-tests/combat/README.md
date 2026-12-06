# Original combat traces

These contracts run on GOG Alien Crossfire 2.0 `terranx.exe`, SHA-256
`01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf`.
Each recording used two independent runs with Unicorn 2.1.4 and pefile 2024.8.26.

| Contract | Cases | What the original reports |
| --- | ---: | --- |
| [Artillery](combat-artillery-contract.md) | 654 | Strength on both sides, morale slots and ordered modifiers for conventional duels and bombardment |
| [Interception](combat-interception-contract.md) | 1,215 | Dispatch result, vehicle movement and stack links, tile occupancy and lift state |
| [Base morale and lifecycle](combat-morale-contract.md) | 1,493 | Land, sea and air training, native breeding and native lifecycle modifiers |
| [Strategic psi](combat-psi-contract.md) | 676 | Psi weapon and armor valuations under independently controlled faction and project modifiers |
| [Terrain defense](combat-terrain-contract.md) | 480 | Tile defense factor and selected terrain label |

The [combat reference catalog](reference-catalog.json) contains these 4,518
original observations. The native and WASM candidate adapters report the five
contracts as unsupported. To validate the recordings without installed assets,
run the following from the repository root.

```sh
python3 tools/behavior-tests/audit.py --catalog tools/behavior-tests/combat/reference-catalog.json --validate-only
PYTHONPATH=tools/behavior-tests python3 -m unittest discover -s tools/behavior-tests -p 'test_combat_*.py' -v
```

For a fresh capture, set `topic` to a contract filename suffix and replace
`/path/to/terranx.exe` with the local original. The recorder requires a new
output path.

```sh
topic=terrain
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases "tools/behavior-tests/cases/combat-${topic}.json" --repeat 2 --timeout 240 \
  --command "tools/behavior-tests/.venv/bin/python -m combat.combat_${topic}_original --exe /path/to/terranx.exe" \
  --output "/tmp/smacx-combat-${topic}-repeat2.json"
```

## Basic conventional combat strength

The six cases execute `get_basic_offense` and `get_basic_defense` from the
fingerprint-matched GOG Alien Crossfire 2.0 original. The reference recorder
accepted two independent identical runs, with four ordered checkpoints per case.
The fixture uses two ordinary infantry combatants on adjacent tiles of a
synthetic 4×4 lowland map without bases, fixed reactor 1, positive conventional weapon
offense and armor defense, and distinct owners in slots 1–7. The inputs declare
unit morale, signed social and faction morale, damage, and two supported
ability flags. Nonparticipating faction control fields are initialized to zero.

Each fresh case first records offense for vehicle 0 against 1, then defense
for vehicle 1 against 0. It then reverses the roles and records those same
two calls. Each action retains the original integer return and both native
morale output slots. Slot 0 belongs to the offense call and slot 1 to the
defense call. Both start at −1. A call can change only its own declared output
slot. All other fixture data is read-only. The next independently bounded
original call receives the observed slot values from the previous action.

The returned strengths are raw units of their respective helpers. In the
equal-infantry case, offense returns 256 and defense returns 64 in either
direction, with morale 2 for both. The two declared damaged and undamaged
fixtures produce identical helper observations. In the declared Soporific Gas
case, vehicle 0's defensive strength is 56 and its morale output is 1. Giving
vehicle 0 Dissociative Wave changes those observed outputs to 64 and 2.
These results apply to the two helper calls under the declared conventional
fixture. On-map attack eligibility, final battle odds, combat animations,
reactor damage, random draws, casualties, promotion, retreat, bases, psi and
other battle contexts remain open.

[Cases](basic-strengths-cases.json) · [Original observations](smacx-gog-2.0-basic-strengths.json)

From the repository root, use the pinned reference dependencies and your own
installation of the supported original:

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/combat/basic-strengths-cases.json \
  --command 'python3 tools/behavior-tests/combat_original.py --exe /path/to/terranx.exe' \
  --output /tmp/smacx-basic-strengths.json
python3 -m unittest discover -s tools/behavior-tests -p 'test_combat_original.py'
```
