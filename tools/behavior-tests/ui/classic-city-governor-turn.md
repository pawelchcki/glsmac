# Classic Conquer Governor after a normal turn

Two fresh original classic `terran.exe` runs per branch under Wine
11.20 match 72 checkpoints across the pair. Each matches eight prior
original Gaian landing and city checkpoints, then uses the actual
**Conquer** control to select Scout Patrol. The branches use independently
generated stock maps and match the visible starting city, project, queue,
mineral stock and roster.
[Original Governor choices](classic-city-governor.md),
[declared inputs](cases/classic-city-governor-turn.json),
[original observations](observations/smac-gog-classic-city-governor-turn.json).

The ready stock in a randomized opening can differ. The fixture uses
the original **Edit Minerals** control to set Scout production to 11
minerals in both branches. It confirms the field reread and deactivates
the editor before the turn. One branch leaves **Conquer** on. The other
clicks the central **Governor** control to turn automation off. Both
have Scout Patrol in production, eight empty queue slots and one
stationed unit. Base Operations reads `(11/10)` minerals and a
zero-turn estimate before the advance, with the appropriate **Conquer**
or **Governor Off** status.

The normal **Turn Complete** opens the unmoved-units warning with Cancel
selected. Choosing Yes and clicking OK advances MY2101 to MY2102.
Both paths produce one Scout Patrol. The map gains a second unit slot,
and the reopened city shows two stationed units and one supported unit.

| Original outcome | Conquer on | Governor off |
| --- | --- | --- |
| Completion line | Governor of Gaia's Landing builds Scout Patrol | Gaia's Landing builds Scout Patrol |
| Next project | Colony Pod | Scout Patrol |
| Next project cost shown by Base Operations | 30 | 10 |
| Production queue | Eight empty slots | Eight empty slots |

The city Resource and Support panels and the independent Production report
agree on the next project. The report verifies nonzero mineral stock
below each new project's cost and a positive turn estimate. The exact
after-turn stock, estimate and resource values remain per-run readbacks.
All accepted runs read two minerals in the next project. The Conquer
runs show 14 turns for Colony Pod, and the off runs show four for
Scout Patrol.

| Original element | Measured viewport bounds |
| --- | --- |
| Governor / Conquer | [430, 73, 594, 91] / [734, 73, 844, 91] |
| Fixture Minerals field / OK | [178, 366, 843, 398] / [181, 410, 508, 430] |
| Turn Complete / warning OK | [783, 572, 1016, 595] / [272, 392, 749, 412] |
| Conquer on / Governor off completion line | [294, 589, 550, 599] / [294, 589, 484, 599] |
| Two map Scout flags | [216, 713, 232, 736] / [282, 713, 298, 736] |
| Two stationed city Scout flags | [252, 711, 268, 734] / [313, 711, 329, 734] |
| Sampled Forces Supported Scout | [890, 658, 905, 685] |
| Ready report mineral stock | [730, 74, 767, 85] |
| Colony Pod / Scout Patrol project captions | [32, 643, 108, 652] / [25, 643, 115, 652] |

Bounds use half-open 1024×768 viewport pixels with a top-left origin.
The map badge uses the base caption as its origin. Each run checks
the unchanged treasury at 30 pre-turn checkpoints and the selected
tile and base anchor at ten exposed map checkpoints. Raw frames,
world coordinates, sampled support sprite
bounds, and varying numeric forecasts and map subtitle paint stay in
private artifacts. Hidden factions, later Governor choices, and other
priorities after completion remain unverified.
[Recorder](classic_city_governor_turn_original.py),
[evidence tests](../test_classic_city_governor_turn.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and use the
[original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-city-governor-turn.json \
  --command 'python3 tools/behavior-tests/ui/classic_city_governor_turn_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-governor-turn-raw' \
  --output /tmp/smac-gog-classic-city-governor-turn.json --timeout 590 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_city_governor_turn.py
```
