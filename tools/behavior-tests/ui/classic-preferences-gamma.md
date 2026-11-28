# Classic original preferences and Gamma preview

The [case](cases/classic-preferences-gamma.json) uses the supported stock
GOG classic `terran.exe` and independently matches the original
[classic landing route](classic-landing-locations.md).

The route measures the eight Basic, twelve Advanced, fourteen Automation and
eight Audio/Visual checkboxes, as well as their labels and selection paint.
The side controls stay in their original positions. Audio/Visual also exposes
the four enabled volume toggle faces and each slider's arrows, thumb and track.

The classic Gamma control opens its grayscale screen. It displays `1.000000`.
Clicking the measured right arrow shows `1.010000` and changes five of the six
sampled grayscale values. The recorded thumb rectangle stays fixed at this
increment. Cancel returns to Audio/Visual. Reopening restores `1.000000` and
its sampled preview. Canceling both dialogs restores the original map HUD.

The [record](observations/smac-gog-classic-preferences-gamma.json) contains ten
checkpoints from two independent fresh runs. Rectangles use half-open
1024×768 viewport pixels. This case observes the on-screen preview and slider
geometry. Physical display calibration, sound playback, committing Gamma and
native classic fields remain open.

Run from the repository root with the [original capture environment](../README.md#capture-or-compare-with-the-original).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-preferences-gamma.json \
  --command 'python3 tools/behavior-tests/ui/classic_preferences_gamma_original.py --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/smac-original-classic-gamma' \
  --output /tmp/smac-gog-classic-preferences-gamma.json \
  --timeout 410 --repeat 2 --jobs 2
```

Use `python3 -m unittest test_classic_preferences_gamma` from
`tools/behavior-tests` to check the immutable evidence without original assets.
