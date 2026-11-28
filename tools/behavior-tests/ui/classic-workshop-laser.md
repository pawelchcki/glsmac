# Classic Workshop Laser Squad creation and production availability

Two independent launches use the pinned GOG classic `terran.exe`. The recorder
changes only the Gaian starting-technology token in its private copy of
`gaians.txt` from `Ecology` to `Physic`, which makes Applied Physics available
at startup. It verifies the exact source change by reversing it and records
both file hashes. The rendered [first-base landing prefix](classic-landing-locations.md)
still matches the independent stock trace. The original Weapon picker exposes
Laser, and the original game handles every input after startup.

| Checkpoint | Observed classic response |
| --- | --- |
| First city production before Apply | The twenty-cell picker lists Scout Patrol, Colony Pod, and Stockpile Energy. Colony Pod is the current project. |
| Open Workshop | After the first-use Tour offer, Empty Slot #1 shows a Laser Squad draft with 2-1-1, cost 20 and prototype cost 20. |
| Open Weapon and choose Laser | The picker highlights Laser (Weapon 2) and also labels Hand Weapons and Colony Module. Seventeen cells show only silhouettes. Selecting the already-highlighted Laser preserves the unapplied draft. |
| Apply and Done | The same quote remains. The roster replaces Empty Slot #1 with `1. Laser`, highlights it, and displays `EXAMINING PREVIOUS DESIGN`. Done returns to the map. |
| Reopen and select the committed design | Empty Slot #2 starts with the 10-mineral Scout Infantry draft and the roster still shows `1. Laser`. Selecting that entry restores Laser Squad and its quote. The context pane displays 0 active and 0 in production. |
| First city production after Apply | Laser Squad precedes the original three choices. Colony Pod remains selected as the city project. Cancel preserves the city, whose visible queue stays empty. |

The observer measures the original frames, component cards, captions and
quotes, twenty Weapon picker cells and their visible silhouettes, tour
offer, preview, roster and selection, action buttons, presets, city project
and queue controls, and twenty production cells with visible names, icons
and detail lines. Bounds are half-open 1024 × 768 viewport pixels from the
top-left. Recipe names, quotes, the roster's new name, and production choices
are read from original paint. Unseeded terrain can change production income
and the width and value of the time estimates. The recorder compares the full
city projection within each run and retains the actual vertical glyph bounds
of the varying estimate lines in the repeat-backed record.

This capture follows a classic design in the same running game. Native
design/faction fields, save-file persistence, actual production, generated
terrain and animated models remain outside this case. Screenshots stay private.

[Declared input](cases/classic-workshop-laser.json) ·
[Original observations](observations/smac-gog-classic-workshop-laser.json) ·
[Classic stock Apply](classic-workshop-stock-apply.md)
