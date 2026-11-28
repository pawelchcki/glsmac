# Original rival expansion census through MY2132

This trace follows the same stock Gaians/Citizen opening and synthetic
40×80 flat-arid map as the [MY2109 AI trace](ai-later-opening-contract.md).
The original setup applies CRT and game seed 1 before leader confirmation.
The recorder holds ready human units and uses Turn Complete through MY2132.
The original first-breakthrough window, both Monuments screens, and the
University Secrets of the Human Brain notice receive their observed
Escape, Back, Close or OK actions. The driver uses the existing original
research and communications controls for its other known prompts.

Two fresh GOG Alien Crossfire 2.0 runs under Wine 11.20 agree at 17
exported checkpoints. At every settled boundary the recorder reads
all seven faction records and all occupied vehicle and base slots. It
exports each selected checkpoint's native map locations, base projects
and mineral and nutrient stores, and the research target, lab progress
and owned technologies of all factions. Vehicle IDs identify native
record slots. A slot can contain a different observed record after
compaction. The export preserves both the raw home slot and the base
record currently at that index, including a cross-owner entry.

## Production and vehicle inventory

| First observed | New vehicle location and native home | Home project and mineral stock before | Home project and stock after |
| --- | --- | --- | --- |
| MY2115 | Peacekeeper Formers at (14, 58), home slot 6 at (14, 60) | Formers, 19 | Colony Pod, 0 |
| MY2119 | Spartan Scout Rover at (32, 20), home slot 4 at that tile | Scout Rover, 21 | Colony Pod, 0 |
| MY2122 | Hive Formers at (1, 1), home slot 1 at (1, 3) | Formers, 25 | Colony Pod, 8 |
| MY2130 | Morgan Synthmetal Sentinels at (37, 53), home slot 3 at that tile | Synthmetal Sentinels, 19 | Recycling Tanks (−3), 0 |
| MY2132 | Gaian Colony Pod at (19, 67), home slot 0 at that tile | Colony Pod, 23 | Recycling Tanks (−3), 0 |

The native vehicle inventory changes from 12 to 8 to 7 at MY2126,
MY2127 and MY2128. Four starting Scout Patrol records, owned by the Hive,
University, Morgan and Peacekeepers, disappear at the first of those
transitions. The Believer starting Scout Patrol disappears at the
second. The remaining vehicles account for the full resulting inventory
by owner, prototype and raw home slot. The Peacekeeper Formers record
at (16, 60), with raw home slot 1, appears in vehicle slots 9, 5 and 4
across those same snapshots. The first Peacekeeper Formers record had
raw home slot 6 at MY2115, then slot 3 at MY2116. These are original
native values. The trace covers endpoint inventories and slot changes.
The reasons for the losses and the interpretation of cross-owner home
values remain open.

## Bound on settlement

The seven starting base identities and positions persist through MY2132,
and each exported base has population 1. Stored nutrients are zero in
the exported states through MY2128. The Hive reaches stored nutrients
1 in MY2129 and 4 in MY2132. The Peacekeepers reach 1 in MY2130 and 3
in MY2132. Both are still population 1 in these snapshots.

Rival Colony Pod count is zero at all sampled boundaries. The University
and Believers retain Colony Pod as their project with 36 stored minerals
at MY2132. The only Colony Pod observed is the Gaian unit at the final
boundary, before any human founding input. These observations cover the
arid fixture through its declared end year. Rival founding, population
prerequisites, terrain effects on founding, and intermediate decisions
remain open. Raw screenshots and full per-round diagnostics stay private.

[Cases](cases/ai-rival-expansion-stock.json) ·
[Original observations](observations/smacx-gog-2.0-ai-rival-expansion-stock.json)

## Re-record

Use the original installation, Wine/Xvfb, Pillow, English Tesseract data
and Windows Python helper from the [opening profile](reference-profile-contract.md).
Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory.

```sh
python3 tools/behavior-tests/state_trace/run.py record \
  --cases tools/behavior-tests/state_trace/cases/ai-rival-expansion-stock.json \
  --reference-command 'python3 tools/behavior-tests/state_trace/ai_rival_expansion_stock_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-ai-rival-expansion-raw' \
  --output /tmp/smac-ai-rival-expansion-stock.json --timeout 480
python3 -m unittest discover -s tools/behavior-tests -p test_ai_rival_expansion_stock_reference.py
```
