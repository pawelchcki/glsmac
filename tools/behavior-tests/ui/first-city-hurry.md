# Original first-city Hurry purchase

The original GOG Alien Crossfire 2.0 game uses the seeded Gaian/Citizen
opening on the flat arid 40 × 80 map. Gaia's Landing is producing Formers
in MY2101, with 9 minerals and 11 energy credits. The case uses the
original stock energy and mineral inputs.

| Control | Observed response |
| --- | --- |
| Open Hurry | The Operations Director quotes 32 credits for full completion and shows 11 in reserve. The visible rows are Never mind and Make partial payment. Never mind is highlighted. |
| Enter, reopen Hurry | Enter accepts Never mind and returns to the base. The native stock, project, and seven energy balances match their starting values. Reopening reproduces the quote and highlight. |
| Down, Enter | The highlight moves to Make partial payment. The payment dialog shows a range of 0–11, with 11 selected in the field. |
| Type 10, then click OK | The edited value appears while the project, stock, and energy balances stay at their previous values. OK debits 10 credits, raises the stock from 9 to 11 minerals, and keeps Formers as project 1. The base displays 1 credit and 5 turns, down from 7. |
| Return to the map | The paid balance and mineral stock persist in the native first-city state. |

The [recording](observations/smacx-gog-2.0-first-city-hurry.json) contains
ten checkpoints and 78 measured elements in each of two independently
matching runs. The reader checks all seven native energy balances and the
whole observed first-city world. The six rival balances stay the same.
The Gaian mineral stock is the only changed field in the world projection.

Rendered bounds use the unscaled 1024 × 768 viewport, top-left origin,
and exclusive right and bottom edges. The trace measures the quote outline
`[200,300,823,469]`, title, body lines, both choice rows and labels, the
highlight, and OK. The payment outline `[199,329,825,440]` includes a field
panel, its caption, the selected-default fill, the numeric glyphs, and both
buttons. The typed screenshot shows the value glyphs in the field panel.
Raw screenshots remain private.

Full-price purchases, other payment amounts and projects, the payment
dialog's Cancel action, and production completion in a later turn remain
outside this case.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests \
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/first-city-hurry.json \
  --command 'python3 -m ui.first_city_hurry_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-first-city-hurry-raw' \
  --output /tmp/smac-first-city-hurry-observations.json --timeout 320 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_first_city_hurry.py'
```
