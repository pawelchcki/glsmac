# Classic Design Workshop locations and draft cancellation

Two fresh runs start the installed GOG classic `terran.exe` with the
[Gaian first-base route](classic-landing-locations.md). The original opens its
Workshop tour offer on the first `u` keypress. Continue dismisses the offer and
exposes the Scout Infantry draft in Empty Slot #1.

| Checkpoint | Measured locations and original response |
| --- | --- |
| Workshop tour offer | Offer frame, five message lines, Tour and Continue faces and text, visible pointer line, and the Workshop panels and roster fragments visible behind it. |
| Workshop | Component cards and their labels and values, draft preview orbit and text, seven action buttons and labels, ten roster cells and their highlight, two scroll arrows, and fourteen vehicle preset buttons and labels. |
| Weapon picker | Frame, all twenty cells and their silhouettes, and the names, category and value of Hand Weapons (1), Colony Module (10), and Terraforming Unit (6). Seventeen cells paint a silhouette without a label. |
| Escape, reopen, and hover | Escape restores the Scout draft. Reopening reproduces the same picker with Hand Weapons highlighted. Hovering over Colony Module moves the painted highlight to that cell. |
| Colony draft and Cancel | The original changes the preview from Scout Infantry at 10 minerals to Colony Pod at 30 and paints Colony Module as Equipment 10. Cancel closes the Workshop. Reopening restores the Scout draft and selected Empty Slot #1. Done returns to the same measured map HUD. |

Bounds use half-open 1024 × 768 viewport pixels from the top-left. The observer
measures frame, control, glyph and icon pixels. It independently reads the
Workshop title, tour buttons, draft names and quotes, and checks picker label
occupancy. The remaining displayed labels are transcribed from the original
paint. Roster selection and picker highlight refer to their visible fill.
The tour text and original screenshots remain private.

This trace covers the classic UI through these controls. Native classic
faction, unit and design fields, design commit or production, the full guided
tour, map generation, and the animated chassis and central unit sprites remain
outside the observation. The stable preview orbit and static images have
their own recorded locations.

[Declared input](cases/classic-workshop-locations.json) ·
[Original observations](observations/smac-gog-classic-workshop-locations.json)
