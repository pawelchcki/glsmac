# Classic autosave rotation and fresh slot recovery

Two sequential fresh original Classic runs trace autosave rotation over two ordinary turns of the shipped Explore & Expand scenario. Each run matches 17 frozen launcher checkpoints and the first seven points of the [earlier autosave case](classic-autosave.md). The retained rotation trace has 26 checkpoints, including 19 new ones. As in the earlier case, both original random seeds are set to 1 immediately before each ordinary turn confirmation, with readbacks and an unchanged world guard before the turn.

[Declared inputs](cases/classic-autosave-slots.json) · [Original recorder](classic_autosave_slots_original.py) · [Repeat-verified observations](observations/smac-gog-classic-autosave-slots.json) · [Asset-free tests](../test_classic_autosave_slots.py)

## Observed rotation

1. The original advances from MY2112 to MY2113 with Autosave Each Turn checked. It writes `saves/auto/Alpha Centauri Autosave 1.SAV` in an initially empty save directory. Sparta Command has two population and 25 minerals. The world contains two cities and four units.
2. The preference stays checked after reopening and closing Basic Preferences. The second ordinary turn enters MY2114 and creates a Colony Pod at its home city, Sparta Command. Slot 1 now contains the newer bytes. The exact previous slot 1 bytes appear in slot 2, `Alpha Centauri Autosave 2.SAV`. The new live world has five units. Sparta Command has one population and one mineral. The original Mind Worm tutorial appears beside the live production notice.
3. The first confirmed quit and fresh original title Load open `saves`, and double-clicking `auto` selects slot 1 automatically. Load restores MY2114, 122 credits and every observed native field from the second saved boundary. It displays the Mind Worm tutorial again. The production notice area is empty and the map pointer's unit end is 96 pixels lower than in the live tutorial. Close returns to the loaded map without changing the observed world.
4. A second confirmed quit and another fresh title Load again select slot 1 by default. Clicking the slot 2 row updates the filename field and moves the highlight. Confirming Load restores MY2113, 121 credits and all observed fields of the earlier world. Both native Mind Worms are restored in each slot at their own saved positions. Both files retain the checked bytes throughout both Loads.

| Original element | Measured viewport rectangle |
| --- | --- |
| Title Load selector frame | [361, 160, 681, 541] |
| Slot 1 highlighted row | [368, 217, 673, 233] |
| Slot 2 highlighted row | [368, 239, 673, 255] |
| Selected filename area | [375, 488, 548, 501] |
| Load OK | [373, 511, 519, 531] |
| Mind Worm tutorial Close | [24, 725, 684, 745] |

Viewport rectangles are half-open at 1024×768. The trace records Preferences, both turn and quit decisions, directory and filename selection, live and recovered tutorial geometry and date, plus native actors for seven faction slots and two independent Mind Worms. The evidence establishes the first two occupied slot positions and older-byte retention. Maximum rotation capacity, expiry and further turns are open. Original save bytes, their digests, screenshots and process IDs stay private.

## Reproduce

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` and use the pinned original Classic executable, Wine and Tesseract.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-autosave-slots.json \
  --command 'python3 tools/behavior-tests/ui/classic_autosave_slots_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-autosave-slots-raw' \
  --output /tmp/smac-gog-classic-autosave-slots.json --timeout 550 --repeat 2 --jobs 1

PYTHONPATH=tools/behavior-tests python3 -m unittest test_classic_autosave_slots
```
