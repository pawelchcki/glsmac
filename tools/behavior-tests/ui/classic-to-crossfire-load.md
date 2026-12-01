# Classic save in Alien Crossfire

Each of two sequential independent runs creates its own genuine Classic original save in the shipped Conquer scenario and opens an exact copy from the pinned Alien Crossfire original title menu. The source matches the seven accepted scenario launch points and five points through Save in the [Classic save trace](classic-conquer-save-resume.md). Six target checkpoints record the Alien Crossfire controls and outcome.

[Declared inputs](cases/classic-to-crossfire-load.json) · [Original recorder](classic_to_crossfire_load_original.py) · [Repeat-verified observations](observations/smacx-gog-2.0-classic-to-crossfire-load.json) · [Asset-free tests](../test_classic_to_crossfire_load.py)

## Original behavior

- Classic saves `TRACE.SAV` after the Unity Rover moves west to (28,22) in MY2169. The recorder copies the full resulting file unchanged into the second disposable game's `saves` directory and then starts Alien Crossfire. The destination uses its own Wine prefix and display.
- The Alien Crossfire title Load selector lists the parent and `auto` directories and highlights `TRACE.SAV`. Cancel returns to the title with Load Game selected. Reopening restores the same file selection. The selector frame, icon and row positions, filename field, OK and Cancel are measured. Native date, dimensions and actor counts are zero at these title and selector checkpoints.
- Confirming Load goes directly to the Alien Crossfire map. The HUD reads MY2169 and 91 credits, and the native turn counter is 69. The native loads match the measured Classic actor state across all seven player slots, six cities and nine units. The Bunker 118 Unity Rover is at (28,22), with its saved original home and movement, and the HUD displays one remaining move. Alien Crossfire paints the Bunker 118 label and project using its own faction palette.
- An ordinary west move uses the remaining movement to reach (26,22) and selects the Scout Patrol at (25,23). The observed world retains the rest of the actors, and the original save bytes stay unchanged through Load and play.

Viewport bounds use half-open 1024×768 pixels. The retained native state includes actor positions, ownership, supported-unit association, city population and mineral stock, and unit damage, order and movement counters. Raw saves, digests and screenshots stay private. The result covers this single Classic Conquer save with the pinned Alien Crossfire executable. General save compatibility and expansion-only content remain open.

## Reproduce

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` and use the pinned Classic and Alien Crossfire originals from the supplied asset directory, Wine and Tesseract.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-to-crossfire-load.json \
  --command 'python3 tools/behavior-tests/ui/classic_to_crossfire_load_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-to-crossfire-load-raw' \
  --output /tmp/smacx-gog-2.0-classic-to-crossfire-load.json --timeout 550 --repeat 2 --jobs 1

PYTHONPATH=tools/behavior-tests python3 -m unittest test_classic_to_crossfire_load
```
