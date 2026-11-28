# Classic Workshop Obsolete and return to production

Two fresh runs of the pinned GOG classic `terran.exe` independently
match the stable state in the [Laser Squad build and selection route](classic-workshop-laser-production.md).
The inherited Applied Physics fixture and two-mineral city precondition
yield one completed Laser Squad in Mission Year 2103. Gaia's Landing also
has Laser Squad as its current project with an empty waiting queue.

| Input | Observed classic response |
| --- | --- |
| Obsolete | The normal `1. Laser` roster card becomes a white `Obsolete (1)` card. The Workshop displays the Scout Infantry draft in Empty Slot #2. |
| Select the obsolete card | Laser Squad still reads cost 20, 1 active and 1 in production. The context says Obsolete. The recorder measures the red preview caption when visible. |
| Done and open the city picker | The selected built Laser Squad stays available on the map. Gaia's Landing still has Laser Squad at ten turns. Its picker offers Scout Patrol, Colony Pod and Stockpile Energy with no visible focus. |
| Cancel and reopen Workshop | The city project stays the same. Reopening the Workshop restores the normal `1. Laser` roster entry, whose preview shows Prototype Complete when selected. |
| Mark again, select and Apply | The Workshop recenters the selected `Obsolete (1)` card while retaining the context label and usage counts. |
| Toggle Obsolete, then Done and open the city picker | The Workshop switches its preview to the Colony Pod basic design and restores the normal Laser entry. The picker shows Laser Squad first and focused. Cancel preserves the current project. |

The recorder measures the roster and highlight, Workshop buttons, preview and
red banner text, city project and queue, all twenty production
picker cells, and the selected unit HUD. Bounds are half-open 1024 × 768
viewport pixels from the top-left. The unit miniatures move by a pixel as
their poses change. The recorder checks that they appear in their observed
parent controls and measures the controls. Mission year, displayed treasury,
built unit and visible city project stay fixed throughout the interaction.

This covers the rendered classic state of one built design and one current
city project. Native flags, additional cities or units, nonempty queues,
actual production while marked, and banner cadence remain outside the case.
The available recordings showed timing variation in the red banner. Original
screenshots stay private.

[Declared input](cases/classic-workshop-laser-obsolete.json) ·
[Original observations](observations/smac-gog-classic-workshop-laser-obsolete.json)
