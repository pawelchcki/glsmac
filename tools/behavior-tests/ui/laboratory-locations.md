# Original Laboratory Summary locations

The original starts the seeded Gaian/Citizen [opening fixture](../state_trace/ai-opening-contract.md).
The trace opens Laboratory Summary through Menu and Headquarters, selects
Bases, restores Technology, then clicks Close. Two independent original
Alien Crossfire 2.0 runs under Wine 11.20 agree at all five checkpoints.
The recorder measures 43 painted rectangles in each of the three open
views. Each checkpoint guards the observed state of all seven factions,
their bases and their units.

The measured controls include the current research card and two linked
technology buttons, Datalinks, Close, and both lower tabs. The observer
also measures the breakthrough schedule, progress track and marker, three
lower panes, and all four colored technology category bands. It captures
lit pixels from the original figure, connector, and text. Rectangles use
the top-left origin of the unscaled 1024 × 768 viewport and exclude the
right and bottom edges.

| Element | Painted bounds |
| --- | --- |
| Breakthrough progress track and marker | `[193,52,831,73]` and `[193,52,263,73]` |
| Biogenetics card and icon | `[414,208,610,369]` and `[493,261,536,304]` |
| Branch connectors | `[610,255,636,323]` |
| Datalinks and Close | `[265,510,511,530]` and `[513,510,759,530]` |
| Technology and Bases tabs | `[13,576,123,596]` and `[125,576,236,596]` |
| Explore progress track and marker | `[788,599,1011,614]` and `[788,599,798,614]` |

Technology displays the Centauri Ecology row, whose name occupies
`[15,609,107,619]`. Bases displays Gaia's Landing in `[15,609,96,619]`.
Its per-base value extends farther left than the technology category
value. Only those row areas and the tab selection change. Switching back
restores the complete Technology view. The laboratory shows 9 tech cost,
0 accumulated, and 1 per turn. The displayed accumulation agrees with
the independently read Gaian native counter.

This capture covers one report layout and one turn. Datalinks activation,
clicking linked technologies, alternate research paths, additional base
rows, hidden hitboxes, and layout at different viewport sizes remain open.
Private frame captures remain outside the repository.

[Cases](cases/laboratory-locations.json) ·
[Original observations](observations/smacx-gog-2.0-laboratory-locations.json)

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).
Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory.

```sh
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/laboratory-locations.json \
  --command 'python3 tools/behavior-tests/ui/laboratory_locations_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-laboratory-raw' \
  --output /tmp/smac-laboratory-locations.json --timeout 235 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_laboratory_locations.py
```
