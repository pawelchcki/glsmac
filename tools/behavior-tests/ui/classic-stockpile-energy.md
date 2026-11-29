# Classic Stockpile Energy from a matched city save

Two fresh original Classic `terran.exe` runs under Wine 11.20
matched all 37 checkpoints.

The original starts at Gaia’s Landing in MY2101 with Formers active,
12 of 20 minerals accumulated, and the Governor off. The city has one
resident, one stationed Scout, Headquarters, an empty waiting queue,
and two mineral intake. The recorder makes one original save, advances
one ordinary year with Formers, and loads the same save through the
original selector before choosing Stockpile Energy. It checks the
unchanged file, starting treasury, selected tile and base caption in
each original process. [Opening fixture](classic-city-governor-turn.md),
[declared case](cases/classic-stockpile-energy.json),
[original observations](observations/smac-gog-classic-stockpile-energy.json).

Both branches advance normally to MY2102. The Formers branch keeps
building Formers and reaches 14/20. The Stockpile Energy card displays
**1 Energy per turn** and **Minerals to Energy**. Stockpile Energy stays
active after the turn. Its Economy line’s marked bonus goes from
zero to one, and treasury increases by exactly one credit more than
in the Formers branch. The recorder compares the treasury shown in
the city, the campaign HUD, and Base Operations. Both branches’ local
nutrient, mineral and energy intake match their own starting values.

Base Operations displays **0/0** for Stockpile Energy before and after
the turn. After both ordinary turns, the original editor’s **Set Minerals
Accumulated** field reads **12** with Stockpile Energy still selected.
The recorder uses **Cancel** on that readback. The Formers branch’s two
new minerals and Stockpile’s additional treasury credit are verified
for this two-mineral city over one year.

| Original element | Measured bounds |
| --- | --- |
| Save and Load filename field | [362, 476, 662, 496] |
| Stockpile Energy picker card | [581, 69, 713, 174] |
| Energy rate / conversion glyphs | [607, 153, 686, 162] / [605, 161, 692, 172] |
| City Stockpile project icon | [53, 599, 91, 635] |
| City Energy label and post-turn bonus | [183, 474, 222, 485] / [607, 447, 618, 456] |
| Base Operations Energy Reserves label | [491, 606, 594, 613] |
| Base Operations Stockpile `0/0` | [744, 74, 767, 85] |
| Original mineral field `12` | [253, 374, 267, 386] |
| Stockpile Energy map label | [-9, 14, 88, 25] |

Bounds are half-open 1024×768 viewport pixels from the top left. The
map project is measured relative to the base caption. The private save,
raw frames and absolute per-run reserves and map coordinates stay with
each capture. The test covers one city, one mineral-intake rate and one
ordinary turn. Other mineral rates, rounding, queued transitions and
longer accumulation remain unobserved.
[Recorder](classic_stockpile_energy_original.py),
[evidence tests](../test_classic_stockpile_energy.py).

## Repeat the capture

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` and use the
[original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-stockpile-energy.json \
  --command 'python3 tools/behavior-tests/ui/classic_stockpile_energy_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-stockpile-energy-raw' \
  --output /tmp/smac-gog-classic-stockpile-energy.json --timeout 550 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_stockpile_energy.py
```
