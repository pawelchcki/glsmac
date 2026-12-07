# Classic tactical strengths and ordered modifiers

The 1,060 cases call Classic `battle_compute` from entry to return. They use the public inputs of the Alien Crossfire tactical strength grid. Faction 1 attacks faction 2 on adjacent squares of a flat 8×8 synthetic map. Wild cases substitute faction 0 and Mind Worm design 8. Named psi weapons use Classic component slot 12 and expansion slot 15, with offense −1 in both fixtures. The remaining chassis, named equipment, abilities, project ownership, terrain, and rules follow the shared contract. [Full fixture and units](../combat_tactical/strength_contract.md)

The output contains the two raw integer strengths, both effective morale slots, the final terrain token (null when untouched), and the ordered labels and signed percentage modifiers shown for each combatant. Labels identify distinct pointers into synthetic text. The game builds compound terrain labels using the punctuation in its own image. Classic stores the two morale values beside the modifier counts. SMAX exposes a further pair of scratch values under `battle_state` in its recordings. The archive comparison checks every shared field including list order.

| Strength family | Shared fixtures | SMAX-only fixtures |
| --- | ---: | ---: |
| Terrain, bases and training | 608 | 0 |
| Wild lifecycle and independent PLANET | 206 | 0 |
| Stacked conventional modifiers and air modes | 124 | 0 |
| Psi and components | 47 | 144 |
| Elevation, projects, assault and landed ships | 75 | 0 |
| Ordered expansion modifiers | 0 | 64 |
| **Total** | **1,060** | **208** |

All 144 excluded psi combinations use a Resonance laser, Resonance bolt, or Resonance armor. All 64 excluded order cases use the Resonance laser and Soporific Gas, and half add Dissociative Wave. The generator filters on both units' components and abilities while preserving each retained input and case ID. The expansion captures contain those edition-specific mechanics. The filter never substitutes conventional equipment for them. The original grid has no alien faction fixture.

The SMAX archive isolates the Resonance bonus against a common control. Against psi armor, changing the conventional weapon in `psi-0549` to a Resonance laser (`psi-0596`) or bolt (`psi-0644`) adds a +25% Resonance attack label and raises offense from 768 to 960. With a psi attacker, changing conventional armor in `psi-0513` to Resonance 3 (`psi-0525`) or 8 (`psi-0537`) adds a +25% Resonance defense label and raises defense from 512 to 640. Both common controls match the Classic recording on every shared field. Each of the 144 excluded psi inputs has a paired grid control when all Resonance components are changed to conventional ones. All 144 change the final strengths in SMAX, and 48 also change the ordered modifiers. The 64 excluded order cases have no shared grid control that preserves their other inputs after removing expansion equipment.

All 1,060 shared cases agree on strengths, morale, terrain label and ordered modifiers. For example, `stacked-1253` reports attacker Fanatic +25% and defender Tachyon +200%, Sensor +25% and Jammer +50%, in that order. The final strengths are 1,280 and 2,880. Population changes from 1 to 16 preserve every observed field in all 108 paired base fixtures. The caller handles combat initiation, damage resolution and presentation outside this computation.
