# Original basic conventional combat strength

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
