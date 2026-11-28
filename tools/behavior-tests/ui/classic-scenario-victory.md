# Classic original Scenario Victory Conditions and Parameters

The pinned classic original exposes 13 Scenario Victory Conditions and seven
Scenario Parameters. The trace measures every named checkbox, plate, value
field and footer in the two original dialogs. The coordinates are half-open
1024×768 viewport pixels. The narrow signed Sunspot field keeps measured
paint and selection bounds because its small glyph is ambiguous in OCR.

Cancel discards temporary technology and highest-score flags. A separate OK
retains the Secret Projects and technology flags after reopening. Clearing the
two flags and confirming restores the original unchecked state. In Scenario
Parameters, typing into the initial focus changes the victory objective count
from 9,999 to 123. Cancel restores 9,999. Confirming a draft of 234 and
reopening reads 234, and restoring 9,999 reproduces the original parameter
screen. Other measured parameters and the original MY2101 readout stay fixed.

The evidence contains 38 matching checkpoints from two fresh original classic
processes. It covers original editor state and visible controls during the same
session. Actual scenario victory evaluation and save persistence remain open.
All screenshots stay inside the private capture directory.

[Original case](cases/classic-scenario-victory.json) · [Original evidence](observations/smac-gog-classic-scenario-victory.json) · [Scenario Editor contract](classic-scenario-editor.md)

Run from the repository root in the original capture environment.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-scenario-victory.json \
  --command 'python3 tools/behavior-tests/ui/classic_scenario_victory_original.py --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/smac-original-classic-victory' \
  --output /tmp/smac-gog-classic-scenario-victory.json \
  --timeout 450 --repeat 2 --jobs 2
```

From `tools/behavior-tests`, run `python3 -m unittest test_classic_scenario_victory`
for asset-free recording checks.
