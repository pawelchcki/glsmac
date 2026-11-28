# Classic individual Upgrade Unit from Scout Patrol to Laser Squad

Both cases independently replay the stable state of the
[classic Laser Squad production route](classic-workshop-laser-production.md)
on the pinned GOG classic `terran.exe`. The actual Action menu opens with
the original Scout Patrol selected and the completed Laser Squad beside it.
The cases use the accepted Applied Physics fixture and two-mineral starting
city. The funded case adds only `ENERGY, 100` to its private Gaian faction
source, checks the edit by reversing it, and verifies the original's
starting treasury of 111 versus the natural 11.

| Original route | Observed response |
| --- | --- |
| MENU, Action, Upgrade Unit | The command displays Ctrl+U. In both cases the Operations Director quotes 30 energy credits to change Scout Patrol (1-1-1) to Laser Squad (2-1-1). The quoted reserve agrees with the HUD. |
| Natural treasury, OK | The notice has only OK. Acknowledging preserves the selected Scout, its available move, and the displayed treasury. |
| Funded treasury, decline | The default choice is Never mind. Declining preserves the Scout and balance. Repeating the Action command opens the same quote. |
| Funded treasury, select the affirmative choice and OK | The original deducts 30 credits and opens the first-upgrade guide. After Close the visible stack contains two 2-1-1 Laser Squads. Selecting the second card opens a separate base-defense guide with Don't Show Again and Close. |
| Close the guide, inspect the city and Workshop | Gaia's Landing still produces Laser Squad with ten turns shown and eight empty queue rows. The Workshop confirms Prototype Complete, 2 active and 1 in production. Mission Year 2103 and the selected first Laser card remain visible after leaving the city. |

The capture measures the full visible Action submenu, the quote and notice,
their illustration and controls, both guide attachments and choices, the
selected unit and stack cards, and the affected city and Workshop fields.
Bounds are half-open 1024 × 768 viewport pixels from the top-left. Natural
income varies with the generated city. The trace keeps glyph row bounds
for the varying reserve numerals and checks the actual balance and exact
charge within each run. Unit miniature presence and measured parent
controls are used for the animated map sprites.

This is a rendered classic trace at one friendly base with a completed
target prototype. Native IDs, movement spent by the second unit, generated
tile anchors, alternate designs, and later turns remain outside the case.
Original screenshots stay private.

[Declared inputs](cases/classic-workshop-individual-upgrade.json) ·
[Original observations](observations/smac-gog-classic-workshop-individual-upgrade.json)
