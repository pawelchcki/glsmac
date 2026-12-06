# Classic SMAC combat helpers

The pinned Classic executable returned identical observations on two runs of 2,199 cases. Each complete output matches its Alien Crossfire counterpart on the same public input, including both morale slots after every strength call and the selected terrain label. Cases retain the expansion reference's identifiers. The generator selects inputs that exist in both editions, omitting Soporific Gas, Dissociative Wave, Brood Pit and Cloudbase Academy.

| Original operation | Shared cases | Input fixture and observable result |
| --- | ---: | --- |
| Basic conventional strength | 4 | Two infantry on adjacent lowland tiles, no bases, abilities or home-base bonuses. Both attack directions return basic offense and defense in raw helper units. Each call also records both native morale output slots, initially −1. |
| Tile defense | 480 | A defending faction-2 unit at (1, 1) on a four-column staggered map, an optional attacker, eight altitude bands, rockiness, forest/fungus and individual feature bits. The helper returns defense in half-units and leaves a label pointer identifying rocky, forest, fungus or the initial sentinel. |
| Strategic psi | 676 | For factions 1–7, two fresh component calls use land psi ratio terms, enemy weapon and armor estimates, faction PSI percentage and independent Dream Twister and Neural Amplifier host ownership. Both run the Classic psi modifier and return integer strategic weapon and armor scores. |
| Base morale and lifecycle | 1,039 | Conventional land, sea and air morale modifiers, breeding and native lifecycle in raw levels. The set covers every subset of eight shared local facilities (256), every ownership combination of three conventional projects at pending MORALE −2 and −1 (54), and every ownership combination of six native-training projects (729). |

The strength fixture uses four successive checkpoints. Offense can change morale slot 0 and defense can change slot 1. Each isolated call receives the two observed slots from the previous checkpoint. A pair of opposed social and faction morale ratings produces strengths 640, 112, 448 and 160 in order. With the same unequal weapons, armor and morale ratings, the designated damage-only pair gives identical checkpoints.

The terrain fixture executes the original helper with synthetic pointers to the three label-table entries. On flat fungus, the defending owner's Pholus Mutagen returns 4 and selects fungus. With the attacking owner it returns 2 and leaves the sentinel. Flag-only river, bunker and sensor cases cover the direct terrain query. Neighboring sensor coverage and the rest of the combat calculation require other calls.

Classic Psi Attack occupies component slot 12 and Psi Defense occupies slot 9. The shared input names refer to those components in their respective editions. With enemy ratings 12 and 8, faction PSI zero and land ratio 3 to 2, the Classic scores are 12 and 8 with both projects absent, 18 and 8 with only an owned Dream Twister, and 12 and 12 with only an owned Neural Amplifier.

The morale fixture uses measured base slots 0–2, owned project host 3 and rival host 4. In the case with all six native-training projects owned, the Classic base returns +4 breeding and +6 native lifecycle. Every call starts with fresh, fully declared fixture state. These observations end at the helper return. Final odds, assigned production morale, attacks, damage, RNG, promotions and combat displays require separate traces.

[Classic cases](../cases/classic-smac-combat.json) · [Classic repeat-2 observations](../observations/smac-gog-classic-combat.json) · [Expansion sources and contracts](../combat/README.md)
