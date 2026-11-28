# Alien Crossfire production of the automatic Recon Rover

Two fresh pinned GOG Alien Crossfire runs replay the
[affirmative automatic-design proposal](design-workshop-auto-design-proposal-yes.md)
through its last city checkpoint and match the frozen result. That fixture
uses the seeded Gaian arid map and a private `RESEARCH, 12` faction bonus.
The construction uses normal game controls and the city's existing mineral
stock. This case makes no additional source changes.

| Checkpoint | Original result |
| --- | --- |
| MY2106, Gaia's Landing production | Recon Rover slot 64 is already prototyped and offered at two turns with stats 2-1-2. Confirming it replaces Formers as the current project and keeps 14 stored minerals. |
| MY2107, after one normal turn | Gaia's Landing has 15 stored minerals and one turn remaining. The independent Scout Patrol remains the only Gaian unit. |
| MY2108, after the second normal turn | The original creates Gaian Recon Rover runtime unit 7, with native design slot 64 and home base 0 at map tile (19, 67). It is selected with two moves and no orders. The city stock resets to zero and the active project stays Recon Rover. |
| MY2108, simultaneous discovery | Doctrine: Flexibility adds Laser Skimship, Sea Formers and Sea Colony Pod to the native roster. The original then shows an Operations Director proposal above the painted production notice. Confirming the default No and choosing Progenitor Psych returns to the map with the new Rover still selected. |
| MY2108, reopen city and production | The Recon Rover and Scout Rover remain available at 16 turns each, with Recon Rover selected. The city retains Recon Rover as the current project and all eight waiting rows stay empty. |

The capture reads all seven players, bases, unit positions and home bases,
active prototype rows, city project and stored minerals, and the native
viewport camera and unit selection. The viewport measurement covers
production cards and focus, city project and queue controls, the mineral grid,
the breakthrough and proposal, and the selected unit, stack and birth notice
on the original HUD. Bounds are half-open 1024 × 768 pixels from the top left.
The case ends with the Rover at its home city in MY2108. Original screenshots
and the private faction source remain local.

Run the asset-free checks with
`python -m unittest discover -s tools/behavior-tests -p test_workshop_auto_recon_production.py`.

[Declared case](cases/design-workshop-auto-recon-production.json) ·
[Original observation](observations/smacx-gog-2.0-design-workshop-auto-recon-production.json)
