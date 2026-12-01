# Alien Crossfire first-city save in Classic

Each of two sequential original runs creates a genuine first-city save using the pinned Alien Crossfire executable, then attempts to load an unchanged copy from a fresh pinned Classic title screen. The source repeats the first six observations of the [Alien Crossfire first-city Save trace](../state_trace/save-load-contract.md). Five target checkpoints record the Classic selector, refusal, and return.

[Declared inputs](cases/crossfire-to-classic-load.json) · [Original recorder](crossfire_to_classic_load_original.py) · [Repeat-verified observations](observations/smac-gog-classic-crossfire-to-classic-load.json) · [Asset-free tests](../test_crossfire_to_classic_load.py)

## Original behavior

- Alien Crossfire saves `TRACE.SAV` in a disposable copy after the seeded 40×80 Gaian first-city setup. Native turn 1 contains seven player slots, seven cities and seven units. The Gaian city is at (19,67). The Classic process opens a byte-identical copy in its own separate Wine prefix.
- The Classic title Load selector lists the parent and `auto` directories and highlights `TRACE.SAV`. The filename field shows the selected file. Confirming OK displays **LOAD ERROR** and **ERROR READING FILE** over the title backdrop.
- The original OK dismisses the error and returns to the Classic title with Load Game selected. Reopening Load shows the same file and filename selected again. The transferred file stays byte-identical.
- The original error references an absolute path inside the isolated Wine copy. The retained observation records the independently read basename and the line's vertical ink extent. Raw captures preserve the complete original message privately.

| Original element | Measured viewport rectangle |
| --- | --- |
| Classic error frame | [171, 293, 853, 474] |
| Error title glyphs | [466, 304, 556, 314] |
| Error message glyphs | [432, 351, 587, 363] |
| Error OK | [181, 440, 841, 460] |

Rectangles are half-open at 1024×768. The record also measures both title states and the Load rows, icons, filename field and buttons. It establishes refusal of this one genuine Alien Crossfire first-city save. The separate [Classic-to-Alien Crossfire result](classic-to-crossfire-load.md) documents a successful load in the other direction. Other builds, save states and expansion content remain open. Raw saves, digests and screenshots stay private.

## Reproduce

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` and use the pinned original executables, Wine and Tesseract.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-to-classic-load.json \
  --command 'python3 tools/behavior-tests/ui/crossfire_to_classic_load_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-crossfire-to-classic-load-raw' \
  --output /tmp/smac-gog-classic-crossfire-to-classic-load.json --timeout 550 --repeat 2 --jobs 1

PYTHONPATH=tools/behavior-tests python3 -m unittest test_crossfire_to_classic_load
```
