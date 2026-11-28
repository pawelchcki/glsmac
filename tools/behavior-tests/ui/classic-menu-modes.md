# Classic original detailed gameplay menus

Two scenarios run the separately pinned GOG classic `terran.exe`. Both
independently reproduce the earlier original landing. The first visits all
nine gameplay cascades in the detailed opening Scout context, measures each
row, separator, visible label and shortcut, and returns through Escape and
Menu to the original MY2101 map HUD. [Cases](cases/classic-menu-modes.json) · [Landing contract](classic-landing-locations.md)

The second opens the original Game menu and selects its Switch to Simple Menus
row. The original paints the Simple Menus announcement naming Map, Action and
Terraform. The recorder measures the message, frame, acknowledgment and root
menu beneath it.

The two repeat-verified routes contribute 12 and three checkpoints with
half-open 1024×768 viewport rectangles. Longer attempts sometimes retained the
original announcement after the follow-up input, so this evidence ends at
that announcement and leaves the full simplified game-menu sweep open. The
separate context-menu route observes the right-click option independently.
[Original recordings](observations/smac-gog-classic-menu-modes.json)

Run from the repository root. [Original capture environment](../README.md#capture-or-compare-with-the-original)

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-menu-modes.json \
  --command 'python3 tools/behavior-tests/ui/classic_menu_modes_original.py --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/smac-original-classic-menu-modes' \
  --output /tmp/smac-gog-classic-menu-modes.json \
  --timeout 520 --repeat 2 --jobs 2
```

From `tools/behavior-tests`, use `python3 -m unittest test_classic_menu_modes`
to verify the reference evidence without original assets.
