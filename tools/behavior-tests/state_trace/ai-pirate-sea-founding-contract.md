# Original Pirates Sea Escape Pod founding

The original GOG SMACX 2.0 game runs the Gaians/Citizen opening with seed 1 on the [coastal shelf and Pirates roster fixture](ai-pirate-naval-contract.md). The private scenario supplies that map and replaces the Peacekeepers with the stock Nautilus Pirates in slot 7. All starting units, technologies and resources use the original faction definitions. No unit, order or resource is written into the running game for this case. The human player holds and ends one ordinary turn.

The original starts a Sea Escape Pod in native slot 6 and a Unity Gunship in slot 7 at Safe Haven `(2,76)`. Three Pirate AI calls place the Pod at `(1,75)`, `(39,75)` and `(37,75)`, spending three, six and nine movement thirds respectively. The second step crosses the native map's horizontal seam. The observer keeps each full shelf placement together with the original coordinate stores. Negative intermediate components are transient native values while relocating the unit.

In the fourth Pirate AI call the same Pod initiates founding at `(37,75)`. The verified base-create call appends base slot 7 before the Pod is removed. The counts change from seven bases and eight units to eight bases and eight units. The removal call then reduces the unit count to seven and moves the preexisting Unity Gunship from slot 7 to slot 6. The original returns the new base index `7` from the founding call. The settled MY2102 world identifies the new size-one base as Port Svensgaard.

The two checkpoints retain the complete roster, research, bases and units. The independent native map reads identify every full route tile as shelf, altitude code `2`, contour `50`, in native region `65`. The new base flags the target tile while the consumed Pod is absent. The earlier naval capture independently records the same settled world before and after this turn. Rendered base bounds and the comparative settlement scoring remain open.

From `tools/behavior-tests`, run two fresh original games with Wine and the supported Windows Python. Keep original game files, screenshots and raw debugger streams outside the checkout.

```sh
export SMAC_UI_WINDOWS_PYTHON_ROOT=/path/to/windows-python
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-pirate-sea-founding.json \
  --command 'python -m state_trace.ai_pirate_sea_founding_original --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/original-pirate-sea-founding' \
  --repeat 2 --timeout 480 --output /tmp/ai-pirate-sea-founding-observations.json
```

[Case](cases/ai-pirate-sea-founding.json) · [Recorded original observations](observations/smacx-gog-2.0-ai-pirate-sea-founding.json)
