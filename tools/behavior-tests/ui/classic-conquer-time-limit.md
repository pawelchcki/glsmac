# Classic Conquer deadline, defeat and Replay

The pinned Classic original evaluates the Conquer scenario's time limit after an ordinary turn advances from MY2169 to MY2170. One case adds 18 checkpoints past the [frozen eight-checkpoint launch](classic-conquer-capture.md), including 17 complete native actor snapshots. It follows the original defeat score and Replay back into the same scenario.

[Declared inputs](cases/classic-conquer-time-limit.json) · [Original recorder](classic_conquer_time_limit_original.py) · [Paired observations](observations/smac-gog-classic-conquer-time-limit.json) · [Asset-free tests](../test_classic_conquer_time_limit.py)

## Original fixture and result

The original Scenario Editor shows an initial final year of 2500, both objective thresholds of 3, 100 points per objective and 100 victory bonus points. Typing 2170 into Final Year of Scenario, confirming and reopening verifies the new year and the other measured parameters. Original Editor deactivation precedes all gameplay inputs. The case uses the stock actors, unchanged rendering preferences and ordinary original turn controls.

1. Review Objectives paints **1** even though both original target cities are still Gaian. Turn Complete opens the original warning, which is confirmed with Yes and OK.
2. The original **End of Scenario** dialog displays MY2170. Its acknowledgment opens **Spartan Alpha Centauri Score**, showing one objective worth +100, total 100, **Defeat!**, and the original editor-use marker **Cheated!**.
3. Closing the score opens the real Replay. The recorder waits for its terminal visible MY2169 frame, measures its three painted map layers and Close, and records the runtime's 48 × 48 dimensions, base count 13 and unit count 9 while Replay is open. The live six-city actor projection is omitted during Replay and resumes when the original gameplay world returns.
4. Closing Replay opens **Game Over, Man!**. The original message says further score will not be entered. The default Done choice is visible. Selecting Continue and pressing OK restores the original gameplay HUD and the same measured actor world at MY2170. Review Objectives again shows **1**.

Every original unit keeps its observed position and home through the paired time-limit route. Gaia's High Garden (28,12, population 2) and Virgin Soil (23,13, population 1) retain their Gaian owner. The observed U.N. Health Authority project changes from Scout Patrol to Colony Pod between the confirmation and End of Scenario. Other city fields, roster membership and the 91-credit HUD remain conserved at the observed boundary.

The route measures the time-limit field, confirmation controls, terminal Replay paint and immediate continuation. Playback timing, the Done branch, Datalinks during score, further play and an unmodified final-year endpoint are outside this case. Original frames and pilot diagnostics stay private.

## Reproduce

Use the pinned Classic original, Wine, Tesseract, and the configured Windows Python environment inherited by the Classic driver imports.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-conquer-time-limit.json \
  --command 'python3 tools/behavior-tests/ui/classic_conquer_time_limit_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-conquer-time-limit-raw' \
  --output /tmp/smac-gog-classic-conquer-time-limit.json --timeout 420 --repeat 2 --jobs 2

PYTHONPATH=tools/behavior-tests python3 -m unittest test_classic_conquer_time_limit
```
