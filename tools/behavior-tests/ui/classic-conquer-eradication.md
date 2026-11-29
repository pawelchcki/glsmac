# Classic Conquer eradication and scenario victory

This original-only route independently replays all 27 checkpoints of the [defended High Garden capture](classic-conquer-capture.md). It then records 33 additional checkpoints through the second defended capture, original Gaian eradication and **Victory**. Each suffix checkpoint includes a native world readback for all seven player slots at the measured 1024 × 768 original viewport.

[Declared inputs](cases/classic-conquer-eradication.json) · [Original recorder](classic_conquer_eradication_original.py) · [Paired observations](observations/smac-gog-classic-conquer-eradication.json) · [Asset-free tests](../test_classic_conquer_eradication.py)

## Fixture and presentation controls

- The shipped Conquer scenario and its text file are fingerprinted. On the completed first-capture map, the original Review Objectives dialogue shows **2** while Virgin Soil is still Gaian. The counter is reported as painted by the original scenario.
- The original Audio/Visual panel initially shows Secret Project Movies and Interludes checked. Both are unchecked through the original UI, committed with OK, and checked again by reopening Preferences. With defaults enabled, a private diagnostic run hit a Wine-hosted original error after acknowledging the eradication notice. The paired route uses the two demonstrated unchecked settings and reaches the original result through ordinary controls. It does not isolate the contribution of either individual setting.
- The original Scenario Editor surveys the water approach at (24,14) and the adjacent 416 m land at (24,12). It stages one further independent Elite Spartan Unity Rover at (24,12). After the editor is deactivated, the original map shows a Green Gaian Scout at Virgin Soil. The pinned RNG helper sets and reads back the two original seeds to 1 before the ordinary battle. No ownership, objective counters, or ending values are written by the recorder.

## Observed outcome

| Original phase | Virgin Soil at (23,13) | Gaian actor state | Staged Rover |
| --- | --- | --- | --- |
| Before attack | Gaian, population 1, Formers, 0 minerals | Scout in the city and Rover at (26,14), both supported by Virgin Soil | Independent at (24,12), damage 0 |
| After first southwest input | Gaian, population 1, Scout Patrol, 0 minerals | Scout destroyed. The outlying Rover remains. | Stays at (24,12), damage 3, original battle power 7 |
| After second southwest input | Spartan, population 1, Scout Patrol, 0 minerals | No Gaian bases or units. Outlying Rover removed. | Independent at (23,13), damage 0 |
| After original End Turn | Spartan, population 1, Scout Patrol, 0 minerals | Gaian roster remains empty. | Still at (23,13) |

The captured-city Security Chief notice awards 0 diverted credits and the original HUD remains at 178. A separate Security Chief announcement says the Gaians are eradicated and Lady Deirdre was captured. Acknowledging it opens Virgin Soil's city view. Both the Resource and Support tabs show one citizen, zero stored minerals, an empty production queue and support roster, a Scout Patrol project, and a separately stationed independent Rover. The city displays 2 mineral intake and 0 consumed.

Review Objectives then shows **3**, one higher than the prior readback. Both cities originally identified as Gaian now belong to the Spartans. Ordinary Turn Complete, Yes and OK advance the HUD from MY2169 to MY2170 and display the original **Victory** dialog naming Colonel Santiago and the eradication of the Gaian faction. The native world still has six cities and eight units, with all six surviving pre-staged Spartan units and both added Rovers at their recorded locations. The surviving U.N. Health Authority remains owned by slot 7, with its project slot changing from 2 to 0 at the Victory boundary.

The evidence ends on the original Victory dialogue. It covers one declared seeded combat path in a shipped Classic scenario. Other seeds/preferences, default eradication presentation, victory acknowledgment and post-victory consequences are outside this paired route. Raw images and private diagnostic runs stay outside the repository.

## Reproduce

Use the pinned Classic original installation, Wine, Tesseract, and the isolated Windows Python runtime referenced by `SMAC_UI_WINDOWS_PYTHON_ROOT`.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-conquer-eradication.json \
  --command 'python3 tools/behavior-tests/ui/classic_conquer_eradication_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-conquer-eradication-raw' \
  --output /tmp/smac-gog-classic-conquer-eradication.json --timeout 500 --repeat 2 --jobs 2

PYTHONPATH=tools/behavior-tests python3 -m unittest test_classic_conquer_eradication
```
