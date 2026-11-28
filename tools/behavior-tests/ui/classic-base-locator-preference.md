# Classic original Base Locator and the Zoom-to-base setting

This route uses the separately pinned GOG classic `terran.exe` and reproduces
the earlier landing. It turns off Tutorial Messages to reach the City window
directly. Before panning, the recorder measures the name glyphs at Gaia's
Landing and the visible terrain patch on the minimap. The patch's position
chooses one of two declared targets. The same target is used for both panning
inputs in that run. [Cases](cases/classic-base-locator-preference.json) · [Landing contract](classic-landing-locations.md)

The original shows Gaia's Landing outside the viewport after the pan by
removing its visible name label. Ctrl+B opens the Base Locator. Its six
buttons and single selected row are measured from the original pixels.
Zoom opens the city window, and Escape returns to a map with the capital's
label restored at its initial position. The recorder then checks the original
unchecked advanced preference `Zoom-to-base doesn't recenter map`, enables
it, confirms it and verifies it remains enabled after reopening. Repeating
the pan, Base Locator and city steps has the same visible camera outcome.

The comparison covers this particular Base Locator route and supplies no
conclusion about notifications, other reports or native classic camera fields.
The output uses half-open 1024×768 positions for fixed controls and a relative
glyph origin for the map label, whose absolute height varies across generated
starts. Each private capture retains its measured absolute positions and
chosen minimap target. [Original repeat recordings](observations/smac-gog-classic-base-locator-preference.json)

Run from the repository root. [Original capture environment](../README.md#capture-or-compare-with-the-original)

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-base-locator-preference.json \
  --command 'python3 tools/behavior-tests/ui/classic_base_locator_preference_original.py --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/smac-original-classic-locator' \
  --output /tmp/smac-gog-classic-base-locator-preference.json \
  --timeout 450 --repeat 2 --jobs 2
```

Use `python3 -m unittest test_classic_base_locator_preference` from
`tools/behavior-tests` to verify the recording without original assets.
