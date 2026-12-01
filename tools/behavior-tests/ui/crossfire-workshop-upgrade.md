# Original Alien Crossfire compact Workshop Upgrade

The pinned GOG Alien Crossfire executable runs through Wine 11.20 at physical 800×600. The
[case](cases/crossfire-workshop-upgrade.json) starts with the same copied Gaian source and
seed-1 flat arid map as the [1024×768 Upgrade case](design-workshop-upgrade.md).
The copied source replaces Centauri Ecology with Applied Physics, adds Industrial Base,
and grants 100 extra credits. Native state at MY2101 matches that recording, including
111 credits and the original's prototyped Synthmetal Garrison and Laser Squad.

The original Workshop's Weapon and Apply create a 16-mineral Laser Infantry in slot 66.
The original city Change picker shows Laser Infantry and Laser Squad, and Return changes
Gaia's Landing's active project to Laser Infantry. A guarded private setup changes only
this city's stock from 13 to 15 after the original confirms the project. One real Hold
on the opening Scout ends the original turn. In MY2102 the original produces unit 7 at
tile (19, 67), home base 0, and consumes the stock. The treasury reaches 112.

| Original action | Observed result |
| --- | --- |
| Select Laser Infantry and press Upgrade | Operations Director quotes 40 credits to retrofit the single 2-1-1 Laser Infantry to the 2-2-1 Laser Squad. The default focus is “No, we can't afford that.” The game shows 112 available. |
| Return on the default, reopen, Down and Up | Return closes the quote and restores the selected 16-mineral Laser Infantry. Reopening starts at the same default. Down selects “Yes, we need to modernize our weaponry.” Up selects the first row. Each focus and decline preserves the world, original roster, both designs, city projects and queues, and every treasury. |
| Reopen, Down and Return | The treasury drops from 112 to 72. Unit 7 retains its owner, coordinates, home, damage and movement fields and changes from slot 66 to 65. Gaia's Landing switches the active project in place. The original removes slot 66 from the design table and the Workshop selects the 24-mineral Laser Squad. Its visible usage reads “1 active” and “0 in production” while the native city project already points to it. All other observed world and design state is preserved. |
| Done | The original returns to the map in MY2102. The paid upgrade and all observed queue and world changes persist. |

Measured half-open rectangles use physical viewport pixels. The
[recording](observations/smacx-gog-2.0-crossfire-workshop-upgrade.json)
contains 27 checkpoints across two matching original runs, including every quote
panel, body line, row, focus and button. Exterior bounds come from visible frame differences along the sides of the original dialog,
outside the rotating preview. The capture moves the actual pointer to an inert corner
after opening and closing the quote to clear any restored hover from the Upgrade button.
The inset and interior use paint and glyph palettes. The large original quote corroborates punctuation and word shapes
that the compact OCR occasionally misreads. The 800×600 capture also binds
the exercised city, map, Workshop and production controls and retains all
seven original factions' observed world, units, bases, queues and energy.
The Workshop tour's animated leader and the moving design preview are
outside the static geometry checks. The case covers an empty waiting queue
and a single eligible unit. Timing, audio and alternate eligibility remain
outside this route.

| Element | Physical bounds |
| --- | --- |
| Dialog exterior | `[134, 171, 665, 428]` |
| Inset outline | `[141, 178, 658, 423]` |
| No row | `[153, 343, 644, 362]` |
| Yes row | `[153, 365, 644, 384]` |
| OK control | `[153, 393, 644, 413]` |

## Re-record

Use the original assets, Wine and Windows Python helper from the
[stock case](design-workshop-trace.md).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-workshop-upgrade.json \
  --command 'python3 tools/behavior-tests/ui/crossfire_workshop_upgrade_original.py --assets /path/to/original --wine /path/to/wine --artifacts /tmp/smac-compact-workshop-upgrade-raw' \
  --output /tmp/smac-compact-workshop-upgrade.json --repeat 2 --jobs 1 --timeout 600
python3 -m unittest discover -s tools/behavior-tests -p 'test_crossfire_workshop_upgrade.py'
```
