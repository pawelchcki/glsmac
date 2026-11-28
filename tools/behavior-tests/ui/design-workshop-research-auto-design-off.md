# Alien Crossfire research with Auto Design disabled

This case pairs with the frozen [Auto Design enabled reference](design-workshop-research-auto-design.md).
Two isolated original GOG Alien Crossfire runs use the same installation, seeded
map, Gaian research bonus, faction, difficulty, research goals, and turn inputs.
The original Preferences checkbox for Design units automatically is cleared and
confirmed with OK. Reopening Preferences before research and again after the
second discovery shows the choice remains cleared. Auto-prune obsolete units
stays checked.

The recorder reads the full original seven-player faction, unit, base and
research state and the original active prototype table, including the Gaian
obsolete bit. At shared checkpoints the original all-player world reads match the
enabled reference. Painted UI locations use half-open 1024 × 768 viewport
rectangles from the top left. Raw captures and the private Gaian source remain
local.

| Checkpoint | Auto Design disabled |
| --- | --- |
| MY2105, Applied Physics | The real breakthrough names Laser (2). The Weapon picker gains Laser in the same cell, and both runs show the uncommitted Laser Squad draft at 16 minerals. |
| MY2106, Doctrine: Mobility | The real breakthrough names Speeder (2). Its OK button opens the next research chooser directly. The enabled run opens the Operations Director's proposal first. |
| MY2106, Workshop | The existing prototype table is retained, with no Recon Rover or Scout Rover in the Gaian Workshop. Unity Mining Laser remains unmarked for the Gaians. Cancel leaves the open draft uncommitted. |
| MY2106, city production | Command Center is available in both runs. The two new Rover offers appear in the enabled recording only. The disabled run keeps Formers selected, a Scout Patrol in the Gaian fielded roster, and an empty waiting queue. |

The case ends at MY2106 after inspecting city production and the persisted
preference. It covers one directed research order and one pair of automatic
settings.

Run the asset-free checks with
`python -m unittest discover -s tools/behavior-tests -p test_workshop_research_auto_design_off.py`.

[Declared case](cases/design-workshop-research-auto-design-off.json) ·
[Original observation](observations/smacx-gog-2.0-design-workshop-research-auto-design-off.json)
