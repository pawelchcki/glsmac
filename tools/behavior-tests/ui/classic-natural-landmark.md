# Classic New Sargasso placement and removal

The original Classic Scenario Editor places and removes its named New Sargasso natural landmark in the shipped Conquer scenario. Two independent runs replay eight frozen [Classic Conquer launch checkpoints](classic-conquer-capture.md) and capture 24 new checkpoints. Each checkpoint reads 1,152 native map tiles and verifies observed actor state across all seven player slots.

[Declared inputs](cases/classic-natural-landmark.json) · [Original recorder](classic_natural_landmark_original.py) · [Paired evidence](observations/smac-gog-classic-natural-landmark.json) · [Focused tests](../test_classic_natural_landmark.py)

## Original edit and neighborhood

- The original map cursor selects empty open ocean at (12,8). Edit Map opens the genuine Place Natural Landmark chooser. It has two columns and 14 named choices. The default is Garland Crater. Clicking New Sargasso highlights it before the original OK applies placement.
- Placement creates the New Sargasso label and sets the original landmark flag on 81 cells spanning x4–20 and y0–16. Every cell in that footprint changes from deep ocean to shelf, and 66 gain sea fungus in both seeded runs. The evidence records the actual contours, rainfall, region, flags and new sea fungus cell by cell, plus the selected target and eight immediate neighbors. The original bases and units retain their observed fields.
- The removal chooser opens on Garland Crater. Selecting New Sargasso and choosing Cancel preserves the map name, its footprint and the selected HUD. Reopening, selecting New Sargasso and confirming removes the name, all 81 landmark flags and the added sea fungus. The original leaves the new shelf contours in place.
- The map caption changes before the current tile's HUD refreshes. Actual east, north and return movements reread the original selected coordinates, ocean class, depth, thumbnail and any sea fungus. The scope includes menu, picker, map caption and HUD positions with half-open 1024 × 768 viewport bounds.

The seeded target and sampled neighbors each start at 1,990 m depth. After placement their displayed shelf depths are 908 m at the target, 282 m east and 892 m north. Removal preserves those three depths and clears the displayed sea fungus. The painted New Sargasso caption occupies [440,259,519,270] while present.

The fixture uses the pinned original CRT and game seeds of 1 before the two confirmed edits. Both seed writes have readback receipts and preserve guarded terrain and actors before the original UI actions. An exploratory coastal placement reached occupied terrain. The unseeded open-ocean pilot marked the same 81 coordinates and produced a different set of 69 sea-fungus cells. The paired route uses only the separately declared open-ocean target. Save persistence, additional landmarks, other seeds, and effects outside the measured fields remain separate. All raw captures stay private.

## Reproduce

Use the pinned original installation, Wine, Tesseract and the Windows Python runtime supplied via `SMAC_UI_WINDOWS_PYTHON_ROOT`. The two fresh prefixes run sequentially.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-natural-landmark.json \
  --command 'python3 tools/behavior-tests/ui/classic_natural_landmark_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-natural-landmark-raw' \
  --output /tmp/smac-gog-classic-natural-landmark.json --timeout 480 --repeat 2 --jobs 1

PYTHONPATH=tools/behavior-tests python3 -m unittest test_classic_natural_landmark
```
