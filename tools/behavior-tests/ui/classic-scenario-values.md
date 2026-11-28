# Classic Scenario Editor reserves and mission year

The original classic Scenario Editor opens a faction chooser for Set Energy
Reserves. The chooser measures all seven faction rows and the selected
state. The input dialog displays every leader's current treasury, selects
its current numeric value, and exposes OK and Cancel. The recorder measures
the label, field, selection highlight, value glyphs, leader readback, footer
and campaign HUD in 1024×768 viewport pixels.

In the stock Gaian opening, a draft of 42 does not change the current
reserve. Cancel preserves the starting reserve and its next readback. OK
updates both the original Gaian campaign HUD and the treasury overview to
42. Selecting the Hive and confirming 31 changes Yang's entry from 10 to
31, with the other six values unchanged. The original Set Mission Year
form keeps 2101 after Cancel and updates to 2117 after OK. Reopening the
form reads 2117 while the Gaian treasury stays at 42.

The route includes 35 matched checkpoints from two fresh original
`terran.exe` processes. The generated starting site can change the Gaian
reserve. Each run independently reads and verifies its original start,
retains absolute observations in its private capture directory, and records
stable origins and glyph heights for the varying numeric fields. The trace
covers these exposed UI values. It does not measure the internal editor
writes or effects on research schedules, game duration, and opponents'
future policies.

[Original case](cases/classic-scenario-values.json) · [Original evidence](observations/smac-gog-classic-scenario-values.json) · [Scenario Editor contract](classic-scenario-editor.md)

Run from the repository root in the original capture environment.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-scenario-values.json \
  --command 'python3 tools/behavior-tests/ui/classic_scenario_values_original.py --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/smac-original-classic-scenario-values' \
  --output /tmp/smac-gog-classic-scenario-values.json \
  --timeout 425 --repeat 2 --jobs 2
```

From `tools/behavior-tests`, run `python3 -m unittest test_classic_scenario_values`
for the asset-free recording checks.
