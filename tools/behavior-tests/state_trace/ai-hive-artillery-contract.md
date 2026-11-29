# Original Hive Laser Artillery target placement

The original Hive takes different actions against the same healthy Gaian Scout in two declared tile placements. With the Scout at (3, 3), original Hive Laser Artillery calls the battle routine six times with option 1, offset 9 and table offset 1. Each battle call returns 0. Each enclosing vehicle action returns 1 with the artillery still at (1, 5), order code 24 and zero movement thirds spent. With the Scout at (2, 6), the Hive makes one option-0 battle entry with offset 2 and table offset 0. Its vehicle action returns 0 at the Hive capital (1, 3), order code 0 and 3 movement thirds spent.

The declared opening uses Citizen, seven factions, RNG seed 1 and the existing 40×80 flat arid map. A private copy of the original rules appends an Infantry, Laser, Scout design with Heavy Artillery. A private copy of the Hive faction source grants that unit at startup. The original parser registers design slot 23 with components [0, 1, 0, 1], domain 0, chassis speed 1 and ability word 32768. The original UI holds the healthy Gaian Scout. The fixture places the artillery at (1, 5), moves the held Scout onto the declared target tile, sets its Hive visibility marker to 4 and sets the two bilateral relationship words to 24. Both encounter tiles already have the Hive visibility bit in the original map. The original Hive Scout remains in its capital. Only the target location differs between cases.

The original end-turn control starts both runs. The pinned Windows observer tracks the gun’s native vehicle action entry and return, battle entry options and targets, returns from the option-1 battle calls, Scout damage writes and native faction turn entry. The far case records 33 events, including two additional option-0 calls by other actors. The adjacent case records 10 events. Neither route shows a Scout damage write. Its damage remains 0 and its coordinates remain at the declared location when MY2102 settles.

Each run retains three checkpoints with native state for all seven factions, eight actors, seven cities, research, directed relationships, treasuries and a terrain digest with four named tile records. The 1024×768 map camera stays at (19, 67) at these checkpoints. The measured Gaia’s Landing label, Turn Complete control and mission year glyphs remain in the viewport, and the checkpoints have no native battle rectangles. The observer establishes the native calls and damage readback. It does not identify the reason for those calls, confirm projectile animation or actual bombardment damage, or establish effects on other targets or later turns.

Run two independent originals for each case using the pinned game and Windows Python helper. Keep recorder artifacts in a private directory.

```sh
python tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/state_trace/cases/ai-hive-artillery.json \
  --command "python tools/behavior-tests/state_trace/ai_hive_artillery_original.py --assets $SMAC_ORIGINAL_ASSETS --wine $SMAC_WINE --artifacts $SMAC_PRIVATE_ARTIFACTS" \
  --output tools/behavior-tests/state_trace/observations/smacx-gog-2.0-ai-hive-artillery.json \
  --repeat 2 --jobs 1 --timeout 600
```
