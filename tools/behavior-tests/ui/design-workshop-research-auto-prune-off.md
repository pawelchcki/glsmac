# Alien Crossfire research with Auto-prune disabled

Two fresh original runs pair with the frozen
[default automation reference](design-workshop-research-auto-design.md).
They use the same pinned Alien Crossfire installation, seeded Gaian arid map,
private `RESEARCH, 12` fixture, and directed research order.

The original Preferences checkbox for Auto-prune obsolete units is cleared
and committed with OK. Reopening the panel before research and after the
Doctrine: Mobility discovery shows Auto-prune still clear and Design units
automatically still checked.

| Original checkpoint | Auto-prune disabled |
| --- | --- |
| MY2105 Applied Physics | Laser (2) becomes available. The Workshop opens the same uncommitted Laser Squad draft and Gaia's Landing keeps the same city production offers. |
| MY2106 Doctrine: Mobility | Speeder (2) becomes available. The game generates the same prototyped Recon Rover slot 64 and Scout Rover slot 65. Unity Mining Laser slot 20 remains unmarked for the Gaians. The default automation run marks that row obsolete. At this checkpoint the remaining prototype rows match. |
| Operations Director | The real proposal opens and defaults to No. The trace focuses Yes, returns focus to No and confirms it. The game reaches the same next research chooser. |
| Workshop and Gaia's Landing | The visible Workshop roster and city production chooser match the default automation run. The two Rovers remain available at two turns and Command Center is listed. Formers stays selected with an empty waiting queue. Unity Mining Laser is absent from both original production lists in this city. |

The recorder compares the full native faction, tech, base, and unit state at
shared checkpoints and keeps the full active prototype table. It measures
the original Preferences, proposal, research, Workshop and city controls
and labels in half-open 1024 × 768 viewport rectangles. The trace ends in
MY2106 before another turn or a production change. Raw captures and the
private faction file remain local.

Run the asset-free tests with
`python -m unittest discover -s tools/behavior-tests -p test_workshop_research_auto_prune_off.py`.

[Declared case](cases/design-workshop-research-auto-prune-off.json) ·
[Original observation](observations/smacx-gog-2.0-design-workshop-research-auto-prune-off.json)
