# Classic Secret Project Reports and Satellite Survey

The original classic `terran.exe` opens an empty **Gaian Secret Project
Reports** through **Menu → Headquarters → Secret Project Data** at MY2101.
The adjacent footer icon opens **Gaian Satellite Survey**. Two fresh
Wine 11.20 runs reproduce the accepted landing prefix and 20 new checkpoints.
[Landing](classic-landing-locations.md),
[case](cases/classic-project-orbital-reports.json),
[original evidence](observations/smac-gog-classic-project-orbital-reports.json).

**Satellite Summary** displays the unmet Orbital Spaceflight prerequisite.
**Orbital Attack View** remains accessible, showing a globe and two empty
target panes. Clicking the faction and satellite panes leaves the view
unchanged. Selecting Satellite Summary again restores the prerequisite,
which is still present after starting the project.

Gaia's Landing starts with Formers. The original city picker focuses
The Weather Paradigm and accepts it with **OK**. The city then shows the
project and its turn forecast at MY2101. Reopening Secret Project Reports
shows the Gaia's Landing row with **Under Construction**. Clicking the row
highlights it, reveals six lines describing its terraforming benefits, and
draws a red city marker in Base Locator. Visiting Satellite Survey and
returning keeps the construction row, clears its selection, and restores
the description prompt.

The description promises 50% faster terraforming except fungus removal
and lets Formers make condensers, boreholes and elevation changes ahead
of the usual technology requirements. The recorded project remains
under construction throughout the case.

| Original element | Measured viewport bounds |
| --- | --- |
| HQ Secret Project Data / Orbital and Space Status | [140, 580, 423, 600] / [140, 600, 423, 620] |
| The Weather Paradigm picker card | [716, 69, 848, 174] |
| Project row | [193, 31, 511, 85] |
| Project Description / Base Locator map | [7, 570, 242, 760] / [784, 595, 1015, 723] |
| Satellite Summary / Orbital Attack View | [193, 31, 511, 51] / [513, 31, 831, 51] |
| Orbital globe frame / globe | [224, 169, 800, 379] / [455, 217, 569, 331] |
| Faction / satellite target panes | [7, 570, 242, 760] / [782, 570, 1017, 760] |
| Report Datalinks / Close | [265, 510, 511, 530] / [513, 510, 759, 530] |

The trace measures the report panes, all report controls and icons,
the construction row and its glyphs, locator and campaign footer,
both Satellite Survey tabs and their visible contents, the city action
controls, and the classic production picker. Bounds use unscaled
1024×768 viewport pixels with a top-left origin and exclusive right
and bottom edges.

Each run preserves the exact visible energy reserves and tile panel
paint across the route. The private capture retains the random-map
locator and red marker bounds, the city's variable forecast, and the
production picker turn-count glyph bounds and paint. Each run verifies
that focusing the Weather Paradigm keeps the picker forecasts unchanged.
The selected-city marker is sampled immediately after input. Animation
timing and audio remain outside the trace. Completed projects, opponent
projects, populated target panes, satellite launches and attacks,
and Datalinks navigation remain outside this early-game case.
[Recorder](classic_project_orbital_reports_original.py),
[evidence tests](../test_classic_project_orbital_reports.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and use
the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-project-orbital-reports.json \
  --command 'python3 tools/behavior-tests/ui/classic_project_orbital_reports_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-project-orbit-raw' \
  --output /tmp/smac-classic-project-orbit.json --timeout 390 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_project_orbital_reports.py
```
