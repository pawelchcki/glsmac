# Classic Explore & Expand Colony Pod guide

The original [Colony Pod production trace](classic-stock-scenario-turn.md)
is replayed before this case. Closing Sparta Command's original city window
leaves the Rover selected. The original Wait command advances selection to
the new Colony Pod at `(22,26)` and opens the guide automatically.

The guide paints three lines, a highlighted Colony Pod label and two
buttons. A diagonal annotation joins the guide to the unit. Its measured
viewport rectangle is `[324, 311, 529, 630]`. The original Close button
dismisses the guide and reveals the Pod's name, home, one move and No
Orders. Cycling to the Rover and back reopens the same guide. **Don't Show
Again** dismisses it and keeps it hidden on the next reselection. The case
records the original Pod coordinates, Mission Year 2114 and 122 energy
through the visible transitions.

The geometry uses half-open 1024×768 viewport rectangles. The original
guide prose, screenshots and time-varying unit poses stay private. The
case exercises the setting through unit reselection in the same scenario
session.

[Declared case](cases/classic-stock-pod-guide.json) ·
[Original observations](observations/smac-gog-classic-stock-pod-guide.json) ·
[Recorder](classic_stock_pod_guide_original.py) ·
[Evidence tests](../test_classic_stock_pod_guide.py)

## Repeat the capture

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and use
the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-stock-pod-guide.json \
  --command 'python3 tools/behavior-tests/ui/classic_stock_pod_guide_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-pod-guide-raw' \
  --output /tmp/smac-gog-classic-stock-pod-guide.json --timeout 550 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_stock_pod_guide.py
```
