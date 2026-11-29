# Classic queued Recycling Tanks completion

Two fresh original Classic `terran.exe` runs under Wine 11.20
matched all 62 checkpoints.

The original follows the Scout threshold fixture through its first
22 checkpoints. The Scenario Editor has set Scout Patrol’s stored
minerals to 11. In the original technology inventory, the Gaians
discover **Biogenetics**. Its breakthrough screen lists Recycling
Tanks among the newly available projects. The editor is deactivated
before the player queues Recycling Tanks followed by Formers.
[Scout threshold fixture](classic-city-governor-turn.md),
[declared input](cases/classic-queued-facility.json),
[original observations](observations/smac-gog-classic-queued-facility.json).

The first normal turn completes Scout Patrol in MY2102. Its completion
line reports two items left. Recycling Tanks becomes the active
project at `(2/40)` minerals, Formers moves to waiting row 1, and the
facility list still shows only Headquarters. The original **Edit
Minerals** control raises the active Tanks project’s stock to 41.
The value is read back and the editor is deactivated. Base Operations
then verifies `(41/40)` before the second ordinary turn.

After the second turn, the original Operations Director reports
**Gaia’s Landing builds Recycling Tanks. 1 item left in production
queue.** It offers **Zoom to Base Control**, **Proceed**, and
**Don’t Show As Popup**. Acknowledging the default Zoom option opens
the original first-facility Archives entry. Back and Close return
to Gaia’s Landing in MY2103.

The Resource and Support panels agree on the new city state.
Recycling Tanks now appears below Headquarters. Formers is active
with two of its 20 mineral cells filled, and all eight waiting slots
are empty. The Governor stays off, and the population remains one.
The city keeps two stationed Scouts and one supported Scout.
Nutrient, mineral, and energy intake each rise by one compared with
the MY2102 ready city. Base Operations independently reads `(2/20)`
for Formers.

| Original element | Measured viewport bounds |
| --- | --- |
| Biogenetics selected row / Toggle | [126, 422, 876, 438] / [386, 510, 638, 530] |
| Recycling Tanks breakthrough entry | [256, 372, 355, 386] |
| Clipped Recycling Tanks waiting label | [149, 602, 232, 611] |
| Ready Tanks mineral readout | [730, 74, 767, 85] |
| Completion popup Zoom / Proceed | [183, 420, 838, 440] / [183, 442, 838, 462] |
| Completion popup OK | [514, 472, 838, 492] |
| Archives Back / Close | [824, 748, 1024, 767] |
| Installed Recycling Tanks row | [720, 140, 808, 151] |
| Formers mineral readout | [737, 74, 767, 85] |

The case measures the picker cards, visible waiting rows, both turn
warnings, completion notice, Archives controls and city and report
readbacks. Bounds use half-open 1024×768 viewport pixels from the
top left. The Editor HUD uses the same glyph geometry in its observed
green and gold paint phases. The recorder checks the original base
anchor, selected tile, visible treasury before the first turn, and
city and report forecasts. Absolute coordinates, forecasts, intake
values and raw frames stay private. The trace covers this one city,
the threshold fixture, and one facility completion. Other facilities,
thresholds, eligibility changes and later turns remain open.
[Original recorder](classic_queued_facility_original.py),
[evidence tests](../test_classic_queued_facility.py).

## Repeat the capture

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and
use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-queued-facility.json \
  --command 'python3 tools/behavior-tests/ui/classic_queued_facility_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-queued-facility-raw' \
  --output /tmp/smac-gog-classic-queued-facility.json --timeout 600 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_queued_facility.py
```
