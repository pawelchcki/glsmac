# Base morale and lifecycle modifiers

`combat.base_morale_modifiers.v1` measures what a synthetic base contributes to conventional unit training and native lifecycle in GOG Alien Crossfire 2.0. Each case makes five independent calls on the same initial base fixture. Every call starts a fresh Unicorn instance with read-only game state and a private stack.

| Input | Meaning |
| --- | --- |
| `base_slot` | Index 0, 1 or 2 of the base whose training is measured. |
| `faction_id` | Owner of that base, from 1 through 7. |
| `pending_morale` | Signed pending Social Engineering MORALE rating, −4 through +4. |
| `faction_psi` | Signed faction PSI rule in percentage points, −50 through +50. |
| `facilities` | Unique installed facilities from the list below. All omitted facilities are absent. |
| `projects` | Map of project name to `own` or `rival`. An omitted project is unbuilt. Owned projects reside in base slot 3, under the measured faction. Rival projects reside in slot 4, owned by the next faction cyclically in slots 1–7. |

The supported local facilities are `childrens_creche`, `biology_lab`, `command_center`, `naval_yard`, `aerospace_complex`, `bioenhancement_center`, `centauri_preserve`, `temple_of_planet` and `brood_pit`. The facility matrix covers all 512 subsets, including isolated facilities and overlap.

The project matrices cover all absent, owned and rival combinations for four training projects (`command_nexus`, `maritime_control_center`, `cloudbase_academy`, `cyborg_factory`) and six native training projects (`xenoempathy_dome`, `pholus_mutagen`, `voice_of_planet`, `cyborg_factory`, `dream_twister`, `neural_amplifier`). The 162 conventional project cases include paired MORALE −2 and −1 observations. The native project matrix contains 729 cases. Another 90 exercise local/project overlap, signed faction PSI controls and all nine pending MORALE ratings.

| Output | Observed units and source |
| --- | --- |
| `conventional.land`, `.sea`, `.air` | Raw morale modifier in levels returned separately by `morale_mod` for each conventional triad. |
| `breeding_modifier` | Raw integer native breeding modifier from `breed_mod`. |
| `native_lifecycle_modifier` | Raw integer native lifecycle training modifier from `worm_mod`, before a caller assigns or caps a unit's level. |

The 1,493 observations apply to these base queries. Vehicle production, final assigned morale, map and combat morale, application of Children's Creche in battle, promotions, monolith visits, retreat and RNG are outside this contract. The original observation and suite hashes allow asset-free integrity checks. Candidate replay is a separate task.

To repeat the capture from the repository root, use a fresh output path and set the executable path to your copy.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --repeat 2 --timeout 300 --cases tools/behavior-tests/cases/combat-morale.json \
  --command 'tools/behavior-tests/.venv/bin/python -m combat.combat_morale_original --exe /path/to/terranx.exe' \
  --output /tmp/smacx-combat-morale.json
```

[Cases](../cases/combat-morale.json) · [Repeat-2 observations](../observations/smacx-gog-2.0-combat-morale.json)
