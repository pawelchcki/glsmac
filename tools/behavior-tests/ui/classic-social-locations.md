# Classic Social Engineering allocation and save restoration

The fingerprinted classic `terran.exe` route starts from the
[original Gaian landing](classic-landing-locations.md). Pressing E first
opens a Social Engineering introduction with Tour and Continue. Clicking
Continue reveals the allocation controls. Each of two fresh classic
GOG runs under Wine 11.20 matches the frozen landing prefix plus 28 new
checkpoints.
[Case](cases/classic-social-locations.json),
[original evidence](observations/smac-gog-classic-social-locations.json).

| Observed classic action | Economy | Psych | Labs | Labs lock |
| --- | ---: | ---: | ---: | --- |
| Continue into Social Engineering | 50% | 0% | 50% | Off |
| Lock Labs and click Psych increase | 40% | 10% | 50% | On |
| Reset | 50% | 0% | 50% | On |
| Click Psych increase after Reset | 30% | 20% | 50% | On |
| Cancel and reopen | 50% | 0% | 50% | On |
| Click Psych increase, confirm OK and reopen | 40% | 10% | 50% | On |
| Unlock Labs, decrease Labs, confirm and reopen | 50% | 10% | 40% | Off |
| Save, then decrease Psych, confirm and reopen | 50% | 0% | 50% | Off |
| Load that save and reopen | 50% | 10% | 40% | Off |

The first original post-Reset click reaches 20% Psych in this sequence.
The observed warning displays `-4% LABS, -8% ECON`. Its cause remains
open. The save round trip uses one private `TRACE.SAV` and a different
committed allocation between saving and loading. The original Load
Summary identifies the same Gaian leader, Citizen difficulty and MY2101.

The trace measures the introduction text bands and pointer, both buttons,
all 16 model cells and modifier frames, the four selected models, ten
Society rating buttons with their values and icons, five faction-effect
icons, the three footer controls, all allocation arrows and locks,
bar tracks and fills, the lower panes and the Social Effects text
lines. It measures the exercised Save and Load selectors and Load Summary.
All bounds are half-open 1024×768 viewport pixels from the top left.

The world is the original standard random-map opening. Forecast labels are
recorded while the generated world's income and research forecasts stay
outside the comparison. Values are read from classic original paint and
confirmed through the reopened dialog and saved game. The checked range
covers one faction at MY2101. Opponent and hidden native state, actual
turn effects, other models and lock combinations, and playback timing
remain open. Images and the save stay private.
[Recorder](classic_social_locations_original.py), [evidence tests](../test_classic_social_locations.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and load
the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-social-locations.json \
  --command 'python3 tools/behavior-tests/ui/classic_social_locations_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-social-raw' \
  --output /tmp/smac-classic-social-locations.json --timeout 410 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_social_locations.py
```
