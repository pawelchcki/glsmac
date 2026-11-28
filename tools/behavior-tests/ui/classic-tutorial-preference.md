# Classic original Tutorial Messages setting

Two routes use fresh runs of the supported GOG classic `terran.exe`. Both
match the independent classic landing route before opening Preferences.
Both measure the eight original Basic rows, checkbox paint, tabs and footer.
[Cases](cases/classic-tutorial-preference.json) · [Landing contract](classic-landing-locations.md)

- Cancel after unchecking Tutorial Messages preserves the setting. The first
  City window opens its Tour and Close overlay. The first Workshop window opens
  its Tour and Continue overlay. The recorder measures both guides and verifies
  their original positions and contents. [City guide](classic-city-production-locations.md) · [Workshop guide](classic-workshop-locations.md)
- OK after unchecking Tutorial Messages keeps it unchecked when reopened. The
  first City and Workshop opens reach the same complete original windows that
  the first route sees after dismissing the guides. The City still displays
  Formers, and the Workshop still displays Scout Infantry at 10 minerals.

The original cases contain 11 and nine checkpoints, respectively. All captures
use 1024×768 and half-open viewport rectangles. Exit restores the recorded
MY2101 map HUD each time. Guide timing, disk persistence, other guides, and
native classic state remain open. [Original recordings](observations/smac-gog-classic-tutorial-preference.json)

Run the command from the repository root. [Original capture environment](../README.md#capture-or-compare-with-the-original)

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-tutorial-preference.json \
  --command 'python3 tools/behavior-tests/ui/classic_tutorial_preference_original.py --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/smac-original-classic-tutorial' \
  --output /tmp/smac-gog-classic-tutorial-preference.json \
  --timeout 450 --repeat 2 --jobs 2
```

Use `python3 -m unittest test_classic_tutorial_preference` in
`tools/behavior-tests` for the asset-free trace checks.
