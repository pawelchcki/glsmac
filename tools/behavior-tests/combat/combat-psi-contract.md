# Strategic psi weapon and armor values

`combat.strategic_psi.v1` measures two integer strategic component scores in GOG Alien Crossfire 2.0. In each of 676 synthetic faction states, the game values the Psi Attack weapon and the Psi Defense armor for the same faction. The project ownership matrix independently assigns each project to the evaluated faction, a different faction, or no base. A second matrix varies enemy component ratings around zero and rounding boundaries, the land psi ratio, and the faction's PSI modifier.

| Input | Unit and supported values |
| --- | --- |
| `faction` | Evaluated player faction slot, integer 1 through 7 |
| `faction_psi_percent` | Faction rule PSI modifier in percentage points, integer −100 through 100. Zero selects the neutral rule. |
| `enemy_best_weapon`, `enemy_best_armor` | Cached faction estimates of the enemy's best weapon and armor, each in integer component-rating units, 0 through 99 |
| `land_psi_offense`, `land_psi_defense` | Offense and defense terms of the land psi ratio in the rules table, each an integer 1 through 8. The stock ratio is 3 to 2. |
| `dream_twister_owner`, `neural_amplifier_owner` | Faction owning the project-hosting base, integer 1 through 7, or JSON null for an unbuilt project |

The fixture selects expansion rules, weapon slot 15 and armor slot 9, each with a component rating of −1. A built Dream Twister occupies synthetic base 0 and a built Neural Amplifier occupies synthetic base 3. Each score is a separate fresh call with the same fixture. All game data accessed on these paths are read-only.

| Output | Original call and unit |
| --- | --- |
| `weapon_score` | Integer returned by `weap_strat` for the psi weapon, in strategic weapon-score units |
| `armor_score` | Integer returned by `arm_strat` for the psi armor, in strategic armor-score units |

Both routines call the original `psi_factor` with their own computed score and role arguments. For example, faction 3 with PSI +25, enemy weapon 12, enemy armor 8 and the stock land ratio returns weapon 15 and armor 10 with both projects absent. The same fixture with both project bases owned by faction 3 returns weapon 22 and armor 15.

The caller supplies the cached enemy ratings directly. Cache production, concrete native units, the Planet social rating, Empath Song, Trance, morale, terrain, and sea/air combat are outside this contract. The two strategic values do not establish tactical battle odds, damage or victory probability. This record covers the pinned expansion executable only.

## Reproduction

Run from the checkout root with the reference dependencies installed. Set the observation destination to a fresh path.

```sh
python3 tools/behavior-tests/generate_combat_psi.py
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --repeat 2 --cases tools/behavior-tests/cases/combat-psi.json \
  --command 'tools/behavior-tests/.venv/bin/python -m combat.combat_psi_original --exe ../smac-assets/terranx.exe' \
  --output /tmp/combat-psi-new-observations.json
```
