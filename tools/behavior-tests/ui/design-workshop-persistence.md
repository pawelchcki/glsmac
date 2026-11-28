# Original Workshop design Save and Load

The [recording](observations/smacx-gog-2.0-design-workshop-persistence.json)
uses the original GOG Alien Crossfire 2.0 game and the
[Applied Physics creation fixture](design-workshop-creation.md). The
Gaian/Citizen MY2101 game uses seed 1 and a flat arid 40 × 80 map. The
copied faction source replaces starting Ecology with Applied Physics.
The native Gaian technology list confirms the change before authoring.

1. Open the Workshop, use the Weapon picker and Apply Laser Squad. The
   original creates active slot 64 with Infantry, Laser, no armor and a
   Fission Plant. Its native cost field is 2, both displayed quotes are
   16 minerals, and the design is unprototyped.
2. Leave the Workshop and use the original Save dialog to write
   `LASER.SAV` to the worker's private save directory.
3. Reopen the Workshop, select the saved design, and confirm Retire. The
   design disappears from the native active table. Hold the Scout. The
   current world now has Scout order 2 and the same other observed fields.
4. Reopen the original file selector with Ctrl+L and select `LASER.SAV`.
   The design remains absent and the Scout remains held until the file
   choice is accepted.
5. Accept the filename. By the time the original Load summary paints
   `DIFFICULTY LEVEL: CITIZEN` and `MISSION YEAR 2101`, Laser Squad is
   already back in slot 64 and the Scout has its saved order 0. The native
   world and design stay restored when OK dismisses the summary.
6. Reopen the Workshop and select Laser Squad. The original shows the
   same selected roster card, stats, title and material quotes as when
   the design was selected before retirement.

The [case](cases/design-workshop-persistence.json) has 23 checkpoints
from two independently matching runs. Every checkpoint reads the
native roster, units, bases and research projection for all seven
factions and verifies the other active prototype rows. Three full world
snapshots record the saved, held and restored states. The observer
checks that the original-written save exists and keeps the same bytes
for the rest of that run. The saves and screenshots stay in private
capture directories.

The three selected design views contribute 21 painted bounds in
1024 × 768 viewport pixels, with an upper-left origin and exclusive
right and bottom edges. On Apply, the new design's roster frame is
`[387,706,457,756]`. Reopening and selecting the design before
retirement and after Load places the same selected frame at
`[315,706,385,756]`. That explicit selection also repeats the label
`1. LASER`, stats `2-1-1`, the preview title and both 16-mineral quotes.

The trace covers one unbuilt design and same-process restoration.
Fresh-process Load, overwritten saves, names and designs from other
factions, built or obsolete designs, and animated artwork remain open.

## Re-record

Use the Wine, host vision and Windows Python dependencies described in the
[original Save/Load case](../state_trace/save-load-contract.md#re-record).

```sh
PYTHONPATH=tools/behavior-tests \
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-persistence.json \
  --command 'python3 -m ui.workshop_persistence_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-workshop-persistence-raw' \
  --output /tmp/smac-workshop-persistence-observations.json --timeout 330 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_persistence.py'
```
