# Original resignation, score and Archives

The [paired original scenarios](cases/resign-locations.json) start in the
supported GOG Alien Crossfire 2.0 executable at MY2101. Both use startup seed 1,
the declared 40×80 flat arid input map, the Gaian human and the original first
Gaian city setup. Human inputs follow the normal Menu → Game → Resign path.
The second scenario uses a fresh original process as well as a fresh seed setup.

Return on the default refusal dismisses the confirmation and leaves the
primary gameplay menu open. Selecting the affirmative row and clicking OK
opens the Gaian score panel. It displays Population +1, Technology +1 and total
score 2. Close opens the Planetary Archives and displays the seeded retirement
holobook title and 0% rating. The native world, masks and year match the opening
state at every observed checkpoint. The native modal flag returns to zero only
on the observed default refusal route.

The [record](observations/smacx-gog-2.0-resign-locations.json) contains five
checkpoints for refusal and seven for acceptance. It retains the Menu button,
nine menu headers, Game cascade rows, confirmation frame and labels, both
choice locations and selection states, and the confirmation's OK control. It
also measures the score frame, row labels and actual values, both score
controls, the lower-HUD caption and seven icons, plus the Archives title,
explanation, book, portrait, divider, holobook title, rating and Close control.
Rectangles use half-open 1024×768 viewport coordinates. Text and paint are read
from original pixels. Native turn, modal and player masks are read
independently. Each accepted checkpoint requires two stable observations within
each original run, and the recorder requires two fresh runs of each route.

This route ends on entering the Archives. Its Close behavior, the score
Datalinks action, other factions, retirement ratings and the other paths to the
endgame remain open. The world guard covers the fields in the existing
all-player snapshot. The capture records no audio or timing claim.

Run from the repository root with the [original capture environment](../README.md#capture-or-compare-with-the-original).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/resign-locations.json \
  --command 'python3 tools/behavior-tests/ui/resign_locations_original.py --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/smac-original-resign' \
  --output /tmp/smacx-gog-2.0-resign-locations.json \
  --timeout 440 --repeat 2 --jobs 2
```

Asset-free checks from `tools/behavior-tests` use
`python3 -m unittest test_resign_locations`.
