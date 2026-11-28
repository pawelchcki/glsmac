# Classic original Warning and Map Preferences

The [case](cases/classic-map-preferences.json) uses the supported stock
GOG classic `terran.exe`. It independently matches the recorded
[classic landing prefix](classic-landing-locations.md) in each fresh run.

Ctrl+W opens the Warning Preferences tab. Its first page has 13 rows and a
More control. More exposes four further warnings and a Back control. Back
restores the first page. The 17 warning labels and their checkbox states
are measured from the original screen.

Switching to Map Preferences exposes eight options. Clicking Show Base Names
and choosing Cancel preserves the checked option and the existing Gaia's
Landing label. Clicking the option and choosing OK removes the label from
the map and preserves the unchecked state when reopened. Checking it again
and choosing OK restores the label to its original viewport position in each run.

The [record](observations/smac-gog-classic-map-preferences.json) stores 13
checkpoints across two fresh matching runs. It measures the original tabs,
footer controls, More and Back, both warning pages, all eight Map Preferences
rows, checkbox paint, and the corresponding original map label. Viewport
rectangles are half-open at 1024×768. The initial label’s absolute Y differed
across generated maps. Its published rectangle uses the initial glyph origin in
each run, and the private `absolute-base-labels.json` preserves the measured
viewport rectangles. The route stays on MY2101. Other preference
effects, disk persistence, and native classic state remain open.

Run from the repository root with the [original capture environment](../README.md#capture-or-compare-with-the-original).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-map-preferences.json \
  --command 'python3 tools/behavior-tests/ui/classic_map_preferences_original.py --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/smac-original-classic-preferences' \
  --output /tmp/smac-gog-classic-map-preferences.json \
  --timeout 395 --repeat 2 --jobs 2
```

From `tools/behavior-tests`, use `python3 -m unittest test_classic_map_preferences`
to check the evidence without original assets.
