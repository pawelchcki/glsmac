# Original Alien Crossfire city Rename at 800×600

Two independent originals agree at twelve checkpoints. Both open the
seeded Gaian city and dismiss the first-city tutorial. The original
Rename control opens the Chief Librarian dialog with Gaia's Landing
selected. Typing Trace Port changes the field and caret. Clicking
Cancel leaves the original city name. Reopening selects the same
default. A second typing sequence and original OK change the native
base name to Trace Port.
[Declared case](cases/crossfire-city-rename.json) ·
[Original observations](observations/smacx-gog-2.0-crossfire-city-rename.json)

The city title changes, and the map paints Trace Port at
`[404,235,460,244]`. The production caption retains its original
bounds and Formers text. Reopening and closing the city preserve the
name. The original active Formers project, nine stored minerals,
queues, native positions and all seven players' observed fields
stay fixed through the route.

| Original editor element | Measured viewport bounds |
| --- | --- |
| Chief Librarian dialog | `[167,240,633,361]` |
| Heading | `[339,253,457,263]` |
| Selected old name | `[226,302,314,319]` |
| Typed insertion caret | `[289,302,290,319]` |
| OK | `[179,331,397,351]` |
| Cancel | `[401,331,619,351]` |

The edited snapshots wait for the actual visible insertion caret.
Measurements use unscaled top-left pixels and exclusive right and
bottom edges. Other name validity, saving and caret timing remain open.
[Original compact city baseline](crossfire-city-viewport.md)

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture)
and private audio dependencies from the
[compact Audio/Visual trace](crossfire-audio-visual-viewport.md).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-city-rename.json \
  --command 'python3 -m ui.crossfire_city_rename_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-compact-city-rename' \
  --output /tmp/smac-compact-city-rename.json --timeout 600 --repeat 2 --jobs 1
python3 -m unittest discover -s tools/behavior-tests -p 'test_crossfire_city_rename.py'
```
