# Classic per-turn autosave and fresh recovery

Two fresh sequential runs of the pinned original Classic game reproduce 19 checkpoints after the 17 accepted [Explore & Expand launcher](classic-stock-scenario.md) checkpoints. Each run starts from the shipped scenario in a disposable game copy and opens the resulting autosave from a fresh original process. The declared fixture sets both original random seeds to 1 immediately before each ordinary turn confirmation. The recorder verifies the seed readbacks and checks that this setup leaves every measured city and unit field unchanged before the turn. The unseeded pilot and follow-up runs matched the autosave and Load behavior but differed in native Mind Worm routes.

[Declared inputs](cases/classic-autosave.json) · [Original recorder](classic_autosave_original.py) · [Repeat-verified observations](observations/smac-gog-classic-autosave.json) · [Asset-free tests](../test_classic_autosave.py)

## Observed sequence

- The scenario opens in MY2112 with 120 credits and no save file. Basic Preferences shows Autosave Each Turn checked. Confirming an ordinary Turn Complete advances to MY2113 and 121 credits. The game creates one nonempty file at `saves/auto/Alpha Centauri Autosave 1.SAV`. The only input that triggers the write is confirmation of the ordinary end turn.
- Basic Preferences reopens with the same check state. Clicking the autosave checkbox and then OK changes it to off. Confirming the following ordinary turn advances to MY2114 with 122 credits and a genuine Sparta Command Colony Pod. The original Mind Worm tutorial appears during this seeded turn. Close dismisses its overlay and leaves the same measured cities and units. The automatic file remains byte-identical and is still the only save in the copied save directory.
- A confirmed original quit exits the first process. After restart, title Load opens the `saves` directory with the parent row selected and an empty filename field. Double-clicking the visible `auto` row opens the subdirectory and selects the original automatic save in the list and filename field. Load OK restores MY2113, 121 credits, and every measured native actor field from the first turn boundary.
- The saved and recovered worlds each account for seven faction slots, two cities and four units. The skipped-save turn has five units. It places the new Colony Pod at its supporting city Sparta Command and lowers that city's population from two to one. The measured city's minerals are 22 at the opening, 25 in the autosave, and one after producing the Pod. The loaded world returns to the earlier population, 25 minerals and troop positions, including both native Mind Worms. The active HUD tile stays (24,24) and the Sparta Command title and project glyphs appear 240 pixels left and 72 pixels down after the fresh Load. The native city's tile stays fixed.

| Original element | Measured viewport rectangle |
| --- | --- |
| Checked Autosave Each Turn checkbox | [418, 259, 436, 277] |
| Basic Preferences OK | [195, 487, 409, 507] |
| Mind Worm tutorial Close | [24, 725, 684, 745] |
| Title Load selector frame | [361, 160, 681, 541] |
| Selected autosave entry field | [375, 488, 548, 501] |
| Load OK | [373, 511, 519, 531] |
| Load Cancel | [522, 511, 669, 531] |

Viewport rectangles are half-open at 1024×768. The trace also measures every Basic Preferences row and tab, both unspent-move warnings, the tutorial text and map pointer, quit choices, title options, and the directory and file rows. Native map locations and 44-byte staggered tile offsets are recorded for each city and unit. The selected scenario vehicle occupies a native design slot with an empty name field, which the trace preserves. The two dates, city population and unit count distinguish live MY2114 from recovered MY2113. The recorder compares actual save bytes through the disabled turn, quit and fresh Load. Raw saves, hashes, PIDs and screenshots stay private. Autosave slot rotation, subsequent auto writes and preference persistence over process restarts are outside this case.

## Reproduce

Use the pinned Classic executable and the original Wine, Tesseract and Windows Python setup.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-autosave.json \
  --command 'python3 tools/behavior-tests/ui/classic_autosave_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-autosave-raw' \
  --output /tmp/smac-gog-classic-autosave.json --timeout 550 --repeat 2 --jobs 1

PYTHONPATH=tools/behavior-tests python3 -m unittest test_classic_autosave
```
