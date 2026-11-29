# Classic single-player save and fresh-process Load

Two fresh runs of the pinned Classic original reproduce 14 checkpoints after the seven frozen launch checkpoints from [Classic Conquer](classic-conquer-capture.md). Each run writes a private original save, quits the original process through its UI, launches another original process, and resumes the saved game from the title menu.

[Declared inputs](cases/classic-conquer-save-resume.json) · [Original recorder](classic_conquer_save_resume_original.py) · [Paired observations](observations/smac-gog-classic-conquer-save-resume.json) · [Asset-free tests](../test_classic_conquer_save_resume.py)

## Recorded behavior

- The original Bunker 118 Unity Rover moves west from (30,22) to (28,22) at MY2169 with one move left. Ordinary Save opens at the copied game root. Entering the visible `saves` directory and typing `TRACE.SAV` writes a real, nonempty original file when confirmed.
- A second ordinary west move brings the live Rover to (26,22) and switches the active selection to the Scout at (25,23). The original quit dialog starts on No. Selecting Yes exits that process. The first fresh title Load offers the same save. Cancel returns to the title with Load Game selected, and reopening selects the same saved row.
- Confirming Load restores the entire observed six-base and nine-unit world from the save, including the Bunker 118 Rover at (28,22) and its visible one remaining move. All seven player slots are accounted for. Load shifts the measured Bunker 118 caption and project 96 viewport pixels right with the same native base coordinate. The HUD identifies the same active Rover and tile.
- The same west movement after loading returns the Rover to (26,22), matches the native movement readback and selects the same Scout at (25,23). Only the Rover's observed coordinates and movement counter change during each movement. The year and 91-credit HUD are conserved.

The recorder checks the old and new PIDs differ, records the original quit return status, and verifies that the original save file stays byte-identical through cancellation, Load and resumed play. Raw files, file digests, PIDs, and viewport images stay private. Public evidence contains measured coordinates, visible selections and documented native actor fields. The exercise covers one original single-player save in the supplied scenario. Later turns, overwrite, additional save files, corrupted input, and cross-edition compatibility are outside its scope.

## Reproduce

Use the pinned Classic original assets, Wine, Tesseract, and the configured Windows Python environment inherited by the original UI drivers.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-conquer-save-resume.json \
  --command 'python3 tools/behavior-tests/ui/classic_conquer_save_resume_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-conquer-save-resume-raw' \
  --output /tmp/smac-gog-classic-conquer-save-resume.json --timeout 420 --repeat 2 --jobs 2

PYTHONPATH=tools/behavior-tests python3 -m unittest test_classic_conquer_save_resume
```
