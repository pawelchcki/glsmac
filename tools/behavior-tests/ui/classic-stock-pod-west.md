# Classic Explore & Expand west movement and founding refusal

The recorder independently repeats the original
[Colony Pod guide route](classic-stock-pod-guide.md) before this case.
The Pod is ready at `(22,26)` with one move. The original west command
moves it to `(20,26)` and switches active selection to the Rover at
`(24,24)`. The new map view reveals a nutrient resource icon.

Clicking the moved Pod brings it back into focus and shifts the view.
The original nutrient guide points to the newly visible symbol. It
paints three lines, a highlighted Nutrient label, an illustration and a
single Close button. Closing shows the spent Pod on Flat & Rainy terrain
at 502m. **Build Base** then produces the original already-moved refusal.
The Pod and city marker stay in place. Mission Year remains 2114 and the
campaign continues to show 122 energy.

The trace measures the original Pod sprite, nutrient symbol and guide
illustration, the diagonal guide line, highlighted text, Close button, spent
status and refusal. Coordinates are half-open 1024×768 viewport pixels.
The guide prose and screenshots stay in the capture environment. The
verified route uses the opening without the independent Mind Worms
tutorial. One fresh probe stopped on that tutorial before reaching the
Pod move, with its original frames kept privately.

[Declared case](cases/classic-stock-pod-west.json) ·
[Original observations](observations/smac-gog-classic-stock-pod-west.json) ·
[Recorder](classic_stock_pod_west_original.py) ·
[Evidence tests](../test_classic_stock_pod_west.py)

## Repeat the capture

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and use
the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-stock-pod-west.json \
  --command 'python3 tools/behavior-tests/ui/classic_stock_pod_west_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-pod-west-raw' \
  --output /tmp/smac-gog-classic-stock-pod-west.json --timeout 550 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_stock_pod_west.py
```
