# Original first-city and citizen locations

The original starts the seeded Gaian/Citizen
[opening fixture](../state_trace/ai-opening-contract.md). Enter opens the
first city. Clicking its citizen portrait opens the job chooser with
Doctor selected. Up focuses Worker. Cancel returns to the city, and
Escape returns to the map. Two independent Alien Crossfire 2.0 runs under
Wine 11.20 agree at all six checkpoints. The recorder checks the original
parsed state of all seven factions, bases and units after each action.

The recorder measures 51 elements in each city view and 15 elements in
each chooser view. City measurements include the governor controls, the
nutrient grid, painted map tiles, resource and allocation panes, production,
eight queue rows, inhabitants, and supported forces. The title text agrees
with the separately read native city's name. Chooser measurements include
the two inset text panels and their glyphs, both rows, the Doctor effect,
and the OK and Cancel controls. Top-left viewport rectangles exclude their
right and bottom edges. Selection comes from the actual painted highlight.

| Element | Measured bounds |
| --- | --- |
| City name | [401, 590, 623, 614] |
| Citizen portrait paint | [269, 628, 307, 676] |
| Nutrient grid | [185, 126, 303, 216] |
| Base tile paint | [322, 103, 704, 294] |
| Resources and allocation | [315, 325, 848, 414] and [315, 417, 848, 506] |
| First and eighth queue rows | [149, 601, 219, 612] and [149, 699, 219, 710] |
| Worker and Doctor | [212, 387, 809, 407] and [212, 409, 809, 429] |
| Chooser OK and Cancel | [213, 439, 508, 459] and [514, 439, 809, 459] |

The sampled viewport is 1024 × 768. Focus moves between fixed chooser rows.
Cancel restores the same measured city layout and preserves the native
Doctor specialist and Formers project. This case covers one city and one
Resource tab. The effect of accepting a new citizen job, other tabs,
alternate city layouts, the chooser's outer chrome, and hidden hitboxes
remain open. Original frame captures stay outside the repository.

[Cases](cases/first-city-locations.json) ·
[Original observations](observations/smacx-gog-2.0-first-city-locations.json)

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).
Set SMAC_UI_WINDOWS_PYTHON_ROOT to the Windows helper directory.

```sh
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/first-city-locations.json \
  --command 'python3 tools/behavior-tests/ui/first_city_locations_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-first-city-raw' \
  --output /tmp/smac-first-city-locations.json --timeout 260 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_first_city_locations.py
```
