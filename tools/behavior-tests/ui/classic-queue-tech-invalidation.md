# Classic waiting facility after loss of its prerequisite

Two fresh original Classic `terran.exe` runs under Wine 11.20
matched all 52 checkpoints.

The case forks the original Recycling Tanks completion route after
35 matching checkpoints. Gaia’s Landing is producing Scout Patrol
at 11/10 minerals with **Recycling Tanks** in waiting row 1 and
**Formers** in row 2. The Governor is off. The fixture uses the
original editor to stage the Scout mineral threshold and discover
Biogenetics. [Eligible route](classic-queued-facility.md),
[declared case](cases/classic-queue-tech-invalidation.json),
[original observations](observations/smac-gog-classic-queue-tech-invalidation.json).

In the new route, **Toggle** changes Gaian Biogenetics from
**Discovered** to **Available**. Done and reopening Edit Technologies
preserve Available. The Scenario Editor is deactivated before
returning to the city. The original Queue picker then offers Scout
Patrol, Colony Pod, Formers, Stockpile Energy and The Weather
Paradigm. It omits Recycling Tanks and The Human Genome Project.
Both old waiting items remain visible during this preview. **Cancel**
returns to the same waiting rows and Scout project. Base Operations
still reads 11/10.

On the normal turn into MY2102, the original reports **Gaia’s Landing
builds Scout Patrol. 1 item left in production queue.** With
Biogenetics retained, the eligible route reported two items and
started Recycling Tanks at 2/40. After revocation, the map and city
show **Formers** active and the city’s eight waiting slots are empty.
The city grid and Base Operations independently read 2/20 minerals.
Headquarters remains the only facility. Population stays at one, and
the visible roster shows the completed Scout for a total of two
stationed and one supported. Nutrient, mineral, and energy intake
match their original pre-turn values in each run.

| Original element | Measured bounds |
| --- | --- |
| Selected Biogenetics row | [126, 422, 876, 438] |
| Toggle / Done | [386, 510, 638, 530] / [644, 510, 896, 530] |
| Waiting Recycling Tanks / Formers glyphs | [149, 602, 232, 611] / [149, 615, 207, 624] |
| Queue picker Cancel | [718, 505, 818, 525] |
| End Turn Yes / OK | [272, 362, 749, 382] / [272, 392, 749, 412] |
| Scout completion notice | [294, 589, 655, 599] |
| Map Formers glyph, relative to the base caption | [15, 14, 68, 25] |
| Base Operations `2/20` | [737, 74, 767, 85] |

Other bounds use half-open 1024×768 viewport pixels from the top
left. The recorder checks the selected map tile, painted base
anchor, pre-turn treasury and matching city and report forecasts.
Raw frames, absolute map coordinates and per-run intake values stay
private. This case locates the skip between the last observed queue
before End Turn and the completed Scout notice. It covers one city,
one prerequisite, and one normal turn. The internal validation
phase, other projects and other cities remain unobserved.
[Recorder](classic_queue_tech_invalidation_original.py),
[evidence tests](../test_classic_queue_tech_invalidation.py).

## Repeat the capture

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` and use the
[original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-queue-tech-invalidation.json \
  --command 'python3 tools/behavior-tests/ui/classic_queue_tech_invalidation_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-queue-invalidation-raw' \
  --output /tmp/smac-gog-classic-queue-tech-invalidation.json --timeout 570 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_queue_tech_invalidation.py
```
