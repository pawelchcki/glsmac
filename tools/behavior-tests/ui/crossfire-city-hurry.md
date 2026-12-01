# Original Alien Crossfire city Hurry at 800×600

Two independent original Alien Crossfire runs on private physical
800×600 displays match at 16 checkpoints. The seeded stock Gaian
opening reaches Gaia's Landing in MY2101 with Formers active,
nine stored minerals and 11 energy credits. The original city
and tutorial use the earlier compact setup. This fixture uses
ordinary game controls and requires no added energy or minerals.
[Compact city](crossfire-city-viewport.md) ·
[Declared case](cases/crossfire-city-hurry.json) ·
[Original observations](observations/smacx-gog-2.0-crossfire-city-hurry.json)

## Quote, cancellation and confirmed payment

The Operations Director quotes 32 credits for full payment.
With 11 credits available the visible choices are **Never mind**
and **Make partial payment**. OK with Never mind focused closes
the quote at the unchanged city. Reopening restores the same focus.
Down selects Make partial payment and OK opens the amount dialog.
The original displays a range of 0–11 and selects the default 11.

Typing 10 replaces the selected default. The painted Cancel button
returns to the city with 11 credits, nine minerals and seven turns
displayed. Reopening the quote and choosing partial payment again
selects 11 in the amount field. This time, typing 10 and clicking OK
debits 10 credits and increases the mineral stock from nine to 11.
The original city displays one remaining credit and five turns.
The Gaian Formers project and the observed state of every other
faction stay fixed, including all six rival treasuries. All seven
city waiting queues stay empty. Returning to the map preserves
the new stock and treasury in MY2101.

## Measured locations

| Original element | Viewport bounds |
| --- | --- |
| Hurry button face | `[139,568,237,588]` |
| Operations Director dialog | `[181,214,618,385]` |
| Quote OK | `[200,350,597,370]` |
| Payment amount dialog | `[180,242,620,358]` |
| Amount field panel | `[196,286,602,315]` |
| Payment OK | `[199,323,397,343]` |
| Payment Cancel | `[401,323,599,343]` |

The record measures both dialog shells against the same original
city paint. Both modal titles, quote lines, reserve and cost glyphs,
choice rows, painted focus, amount field range and values, selected
default, and confirm and cancel buttons have their own entries.
The city projection measures the Energy and Turns glyphs, the
production pane, mineral box colors, and the relevant controls.
All bounds use viewport pixels with a top-left origin and exclusive
right and bottom edges. The viewport location index contains 169
rectangles. The stock 1024×768 route independently establishes the
same economic change through OK. This compact case also observes a
draft payment canceled from its own dialog.
[Stock 1024×768 partial payment](first-city-hurry.md) ·
[1024×768 full payment](first-city-hurry-full.md)

The case ends on return to the same map turn. Production completion,
later turn effects, other amounts, full payment at 800×600 and
the blinking text caret's timing remain outside the recorded scope.
Original game files and raw captures remain private.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture)
with the pinned Wine 11.20, `SMAC_UI_WINDOWS_PYTHON_ROOT`, and the private audio
dependencies from the [compact Audio/Visual trace](crossfire-audio-visual-viewport.md).

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-city-hurry.json \
  --command 'python3 tools/behavior-tests/ui/crossfire_city_hurry_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-city-hurry-800' \
  --output /tmp/smac-city-hurry-800.json --timeout 420 --jobs 1 --repeat 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_crossfire_city_hurry.py'
```
