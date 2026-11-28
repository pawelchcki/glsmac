# Classic original city Tour and production picker

The [case](cases/classic-city-production-locations.json) runs the supported
GOG classic `terran.exe`, using the independently recorded [classic landing
route](classic-landing-locations.md). Each fresh run matches the prior setup
and landing geometry before taking its first city action.

Enter opens Gaia's Landing and the first-use city Tour panel. The recording
locates the guide connector, message, Tour and Close buttons, and the unobscured
city controls. After choosing Close, it measures the original city controls,
pane edges, title, displayed Formers project and all eight queue-row glyphs.
The Resource tab is selected in the observed city views.

Change opens the classic production picker. It paints five choices in order:
Scout Patrol, Colony Pod, Formers, Stockpile Energy and The Weather Paradigm.
The original first highlights Formers. Clicking Stockpile Energy moves the
white outline to its card. Cancel restores the city with Formers still displayed.
City OK returns to the original map HUD. The [record](observations/smac-gog-classic-city-production-locations.json)
locates each of the 20 picker cells, the five option titles and icons, their two
detail lines, focus outlines and all four footer controls.

The six new checkpoints are verified from original viewport paint. Bounds are
half-open at 1024×768. The results cover the initial city and the cancellation
route. Classic native world fields, per-turn resource effects, changing a project
with OK and hidden paint under the tutorial panel remain open.

Run from the repository root with the [original capture environment](../README.md#capture-or-compare-with-the-original).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-city-production-locations.json \
  --command 'python3 tools/behavior-tests/ui/classic_city_production_locations_original.py --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/smac-original-classic-city' \
  --output /tmp/smac-gog-classic-city-production-locations.json \
  --timeout 385 --repeat 2 --jobs 2
```

From `tools/behavior-tests`, `python3 -m unittest test_classic_city_production_locations`
checks evidence without the original installation.
