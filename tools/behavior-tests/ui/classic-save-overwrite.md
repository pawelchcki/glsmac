# Classic single-player Save overwrite

Two sequential repetitions in fresh original Classic Alpha Centauri game copies trace one existing-file Save declined and one accepted. Each repetition uses the shipped Conquer scenario, matches the seven accepted launch checkpoints and reproduces the first five checkpoints of the [original first Save and fresh Load](classic-conquer-save-resume.md). The retained trace has 25 checkpoints, including 20 new checkpoints and two fresh-process Loads per repetition.

[Declared inputs](cases/classic-save-overwrite.json) · [Original recorder](classic_save_overwrite_original.py) · [Repeat-verified observations](observations/smac-gog-classic-save-overwrite.json) · [Asset-free tests](../test_classic_save_overwrite.py)

## Observed sequence

1. The Bunker 118 Unity Rover moves ordinarily from (30,22) to (28,22) at MY2169. Saving as `TRACE.SAV` through the original selector creates a private nonempty file. A second west move reaches (26,22) and passes the HUD selection to the Scout Patrol at (25,23).
2. Opening Save again highlights the existing file row and selects the same filename in the entry field. Clicking Save OK opens the original `WARNING` dialog with the prompt `TRACE.SAV already exists. Overwrite?`. The Save title and all three list rows remain visible above it. Neither warning button has selected paint at the recorded checkpoints. Tab leaves the observed warning paint unchanged.
3. Clicking warning Cancel returns to the underlying Save selector with the existing file and entry still selected. Clicking Save Cancel closes the selector and keeps the original live Rover at (26,22). The saved content stays byte-identical. A confirmed quit and fresh title Load from the same filename restores the earlier Rover position (28,22) and its one remaining move. The HUD selects the Rover.
4. The same ordinary west move reaches (26,22) again. Choosing the existing file opens the same warning. Clicking warning OK writes a different original save at the same path and returns to the map. A second confirmed quit and fresh title Load restores the Rover at (26,22) and selects Scout Patrol at (25,23). The Rover's observed native movement counter is 3 after the first Load and 9 after the second.
5. The loaded views both show MY2169 and 91 credits. The painted Bunker 118 caption appears 144 pixels right and 24 pixels up in the second loaded view relative to the first, with the same native base location in both. All seven player slots are accounted for, all six bases and eight other units match their starting observed fields, and the selected native tile flags in the world profile remain unchanged.

| Element | Measured viewport rectangle |
| --- | --- |
| Save frame | [354, 154, 670, 546] |
| Selected existing Save row | [359, 230, 664, 246] |
| Save filename selection excluding the blinking caret column | [366, 479, 434, 493] |
| Overwrite warning frame | [261, 255, 763, 546] |
| Warning prompt glyphs | [375, 293, 647, 308] |
| Warning OK | [271, 322, 508, 342] |
| Warning Cancel | [514, 322, 751, 342] |

Rectangles use 1024×768 viewport pixels with a top-left origin and exclusive bottom/right edges. The evidence samples visible paint at settled checkpoints. Invisible keyboard focus and caret cadence remain unmeasured. The recorder reads the active save before and after each pointer decision. All writes to that path come from the original game. Raw saves, their digests, screenshots and process IDs stay private. The single-scenario route leaves default Enter/Escape behavior within the warning, simultaneous save files, auto-saves, failures and cross-edition compatibility open.

## Reproduce

Use the pinned Classic executable, Wine, Tesseract and the configured Windows Python environment used by the existing original UI drivers. The repetitions run sequentially.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-save-overwrite.json \
  --command 'python3 tools/behavior-tests/ui/classic_save_overwrite_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-save-overwrite-raw' \
  --output /tmp/smac-gog-classic-save-overwrite.json --timeout 500 --repeat 2 --jobs 1

PYTHONPATH=tools/behavior-tests python3 -m unittest test_classic_save_overwrite
```
