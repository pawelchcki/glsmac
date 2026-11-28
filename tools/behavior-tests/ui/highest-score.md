# Original Highest Score and Replay after retirement

Closing the Planetary Archives opens Highest Score after the seeded
Gaian retirement at MY2101. The Gaians occupy the first of five ranking
cells, with Lady Deirdre, 0% and MY2101 printed there. Score Analysis reports
score 2, one technology, population one and 11 energy. The other four
ranking cells are empty. The original map inset contains a white viewport
outline, a terrain patch and a green marker.
[Case](cases/highest-score.json),
[original observations](observations/smacx-gog-2.0-highest-score.json).

Each run executes and matches the seven-checkpoint affirmative prefix of
the frozen two-route [resignation recording](resign-locations.md) before
measuring Highest Score. Two fresh GOG Alien Crossfire 2.0 runs under Wine
11.20 match at 17 additional checkpoints.

| Surface | Measured viewport bounds |
| --- | --- |
| Highest Score title glyphs | [439, 96, 598, 113] |
| First ranking cell | [147, 348, 412, 409] |
| World Map frame and viewport outline | [418, 348, 664, 471] and [469, 429, 607, 466] |
| Score Analysis frame | [667, 348, 885, 627] |
| Highest Score Close | [667, 632, 885, 664] |
| Replay painted map | [260, 139, 752, 600] |
| Replay Close | [115, 661, 909, 681] |

The 1024×768 viewport coordinates start at the top left and exclude the
right and bottom edges. The trace measures all five score cells, all score
analysis lines and value glyphs, both icon rows, pane headings, inset map
elements, illustration paint and the footer control.

All six category icons show their own tooltip. Fastest Conquest and
Fastest Transcendence also brighten their icons. Each category sample
checks the remaining board against the original unhovered frame.
Selecting each of the six rival faction icons highlights that icon
and leaves the ranking cells, analysis and inset map empty for this
fixture. Clicking Gaians restores the populated score board. The trace
measures the seven faction tooltips and the icon paint in each filter state.

## Replay and the active world

Highest Score Close opens **Replay: 2100**. It paints a map, title,
frame and Close control. The trace measures the seven visible nonblack
color layers, their bounds and pixel counts. The opening and later sample
have the same recorded layout. The current game still reads MY2101.
Those samples establish the displayed state for this opening fixture.
Playback cadence, longer histories and the meaning of each map layer
remain outside the observation.

Replay Close returns to the main menu with Start Game selected. The
original active world has turn zero, only the native alive bit and zero
bases and vehicles. Through Replay Close, the trace accounts for all seven
players, their units and bases. Images and runtime files stay private.
[Recorder](highest_score_original.py), [evidence tests](../test_highest_score.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and
load the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/highest-score.json \
  --command 'python3 tools/behavior-tests/ui/highest_score_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-highest-score-raw' \
  --output /tmp/smac-highest-score.json --timeout 380 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_highest_score.py
```
