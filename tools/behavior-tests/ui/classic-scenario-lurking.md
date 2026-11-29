# Classic Scenario Editor Lurker countdown and expiry

Two pinned original classic `terran.exe` cases under Wine 11.20 observe
59 checkpoints, with two fresh runs per case. Each case starts from a
stock Gaian landing and matches the previous original editor activation.
[Prior Edit Unit trace](classic-scenario-edit-unit.md),
[declared inputs](cases/classic-scenario-lurking.json),
[original observations](observations/smac-gog-classic-scenario-lurking.json).

The selected Scout Patrol initially has the Lurker flag clear and
**Year to End Lurking** at `0`. Checking the flag and pressing Cancel
leaves it clear on reopen. Checking it again and pressing OK leaves it
checked on reopen.

- In the countdown case, **Edit Unit → Data** visibly accepts `2102` in
  the draft. After OK, the field displays `54` on reopen. With the
  editor deactivated, one ordinary **Turn Complete** advances MY2101 to
  MY2102. When the editor is reenabled, the field displays `53` and the
  flag is still checked. Confirming `0` and separately clearing the
  flag restore both fields on reopen.
- In the expiry case, Data rereads `1` after confirming it while the flag
  is checked. One ordinary turn with the editor deactivated advances
  MY2101 to MY2102. Reopening the editor exposes `0` and an unchecked
  Lurker flag without a manual clear.

In both cases the original warning about unmoved units defaults to Cancel.
Choosing Yes and pressing OK advances the turn. The independent Scout
remains selected on the same tile with Gaia's Landing, one move, and no
orders before and after the turn. The base caption and marker retain
their measured locations.

| Original element | Measured viewport bounds |
| --- | --- |
| Edit Unit title / options frames | [146, 259, 877, 283] / [149, 290, 872, 450] |
| Lurker checkbox / row / text | [155, 382, 173, 400] / [176, 382, 869, 401] / [180, 386, 526, 398] |
| Edit Unit Data / OK / Cancel | [275, 462, 389, 482] / [635, 462, 749, 482] / [755, 462, 869, 482] |
| Data title / fields frames | [205, 259, 819, 283] / [208, 290, 814, 368] |
| Year to End Lurking label / drafted 2102 | [214, 344, 350, 359] / [431, 344, 462, 356] |
| Field selection with 54 or 53 / with 1 or 0 | [431, 340, 447, 360] / [431, 340, 439, 360] |
| Data OK / Cancel | [211, 380, 508, 400] / [514, 380, 811, 400] |
| Turn Complete / warning frame | [783, 572, 1016, 595] / [266, 259, 757, 386] |
| Warning Cancel / Yes / OK | [272, 340, 749, 360] / [272, 362, 749, 382] / [272, 392, 749, 412] |
| Scout HUD / selected stack row | [8, 571, 136, 759] / [209, 707, 274, 755] |

The observations measure all seven Edit Unit flags and six buttons, all
three Data fields and two buttons, the turn warning and its controls,
and the static Scout HUD and stack. Coordinates use half-open 1024×768
viewport pixels with a top-left origin. Each run guards the treasury at
21 pre-turn checkpoints. It checks the selected tile at 25 countdown or
18 expiry checkpoints, and the base caption and marker on nine countdown
or seven expiry maps. After the turn the original Edit Unit title has a
variable parenthetical suffix. The trace retains the fixed heading and
frame. The full title and its glyph bounds, exact world coordinates,
raw frames, and sampled animated portrait bounds remain private. The
trace establishes the observed numeric transitions and automatic clear
for this Scout.
Adjacency-triggered activation, AI movement while marked, accepted
numeric limits, and save persistence remain unverified.
[Recorder](classic_scenario_lurking_original.py),
[evidence tests](../test_classic_scenario_lurking.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and use the
[original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-scenario-lurking.json \
  --command 'python3 tools/behavior-tests/ui/classic_scenario_lurking_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-lurking-raw' \
  --output /tmp/smac-gog-classic-scenario-lurking.json --timeout 590 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_scenario_lurking.py
```
