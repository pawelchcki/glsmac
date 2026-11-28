# Classic original Scenario Editor

The pinned GOG classic `terran.exe` opens the Scenario Editor through the
actual original menu. Declining the first warning leaves its commands dark.
Selecting Yes and pressing OK shows the activation message, reveals the map
and enables the Scenario and Edit Map commands. Deactivation restores the
covered map and disabled commands. The original Scout and Mission Year 2101
remain visible after the menu closes.

The original brush dialog has ten rows from Single Square through Radius 8.
Selecting Radius 3 under the original mouse control changes the draft. OK
changes the current brush from 0 to 3. Reopening restores the focus on
Radius 3. Selecting Cross and pressing Cancel preserves the previous brush.

Toggle Round/Flat Map displays `Map set to FLAT.` on the first activation
and `Map set to ROUND.` on its next activation. The lower editor status
continues to paint `Map Size: 40x80 Round` throughout these samples. The
notices and status are observed independently. Native topology, map edge
movement and map file round trips remain open.

The trace measures 28 checkpoints in two independent fresh original runs.
It records the activation warning and focus, both editor menu cascades,
25 tool cells, six brush swatch cells, status and side buttons, the complete
brush dialog, and the two map shape notices. The half-open rectangles use
1024×768 viewport pixels. Terrain images and the minimap interior vary with
the original generated map and stay in the private captures. The affirmative
warning choice and two short editor status fields have location-only evidence
because the bitmap fonts were ambiguous when read in isolation.

[Original case](cases/classic-scenario-editor.json) · [Original evidence](observations/smac-gog-classic-scenario-editor.json) · [Landing contract](classic-landing-locations.md)

Run from the repository root with the original asset and Wine paths. The
comparator requires a match across the two fresh runs.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-scenario-editor.json \
  --command 'python3 tools/behavior-tests/ui/classic_scenario_editor_original.py --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/smac-original-classic-editor' \
  --output /tmp/smac-gog-classic-scenario-editor.json \
  --timeout 425 --repeat 2 --jobs 2
```

From `tools/behavior-tests`, run `python3 -m unittest test_classic_scenario_editor`
for the asset-free recording checks.
