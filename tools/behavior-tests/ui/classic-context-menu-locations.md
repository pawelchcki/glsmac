# Classic original capital right-click menus

The stock GOG classic `terran.exe` reproduces the previous landing before
opening the capital context menu. A real right-click uses the measured
initial city-name origin. The dialog tracks the placement of its entire
menu and each visible row, separator, label and shortcut.
[Cases](cases/classic-context-menu-locations.json) · [Landing contract](classic-landing-locations.md)

The simple context menu has 21 rows. Enabling Detailed Right-click Menus
through Advanced Preferences and reopening confirms the check. The original
then displays 24 rows, including Set Delivery Route and Name Landmark.
The simple menu starts two pixels below the pointer. The detailed menu
starts at viewport y=1. Choosing the measured Zoom to Base row opens Gaia's
Landing and its first-use guide. Closing the guide and city returns to the
original HUD. Turning the option off restores the original simple menu.

The two fresh matching original runs contain 16 checkpoints. All rectangles
are half-open. Fixed controls and windows use 1024×768 viewport pixels. The
context rows use their measured menu origin because the starting capital's
absolute label height varies across the generated maps. Every private run
retains the actual pointer and absolute rectangles in its capture folder.
Other tile and unit contexts, individual command effects, and native classic
state remain open. [Original recorded evidence](observations/smac-gog-classic-context-menu-locations.json)

Run from the repository root. [Original capture environment](../README.md#capture-or-compare-with-the-original)

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-context-menu-locations.json \
  --command 'python3 tools/behavior-tests/ui/classic_context_menu_locations_original.py --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/smac-original-classic-context' \
  --output /tmp/smac-gog-classic-context-menu-locations.json \
  --timeout 425 --repeat 2 --jobs 2
```

From `tools/behavior-tests`, use `python3 -m unittest test_classic_context_menu_locations`
to verify the recorded evidence without original assets.
