# Original Clean Reactor and city mineral support

Both branches start an independent original GOG Alien Crossfire game on the seed-1 arid map. The private Gaian faction source supplies Bio-Engineering. Both branches use the original Workshop to select Clean Reactor and commit slot 64, Clean Scout Infantry.

The original Scenario Editor Create Unit controls place three units into Gaia's Landing. The opening Scout remains independent. The first two created units are stock Scout Patrols in both branches. The original third selection is either another Scout Patrol or the Workshop-authored Clean Scout Infantry. All three placements receive the same native home base. The Scenario Editor is turned off before opening the city's Resource and Support tabs. The probe checks the full native world and faction energy, reads the settled mineral intake and surplus, and measures independently painted mineral arithmetic and the Forces Supported roster.

Locations use the 1024×768 original viewport with exclusive lower-right coordinates. The comparison covers a single city, year and SUPPORT policy, with the same physical garrison and three homed units in both branches. Units enter through the original editor instead of natural production.


| Original city readback | Three ordinary Scouts | Two Scouts and one Clean Scout |
| --- | ---: | ---: |
| Mineral intake | 1 | 1 |
| Support consumption | 1 | 0 |
| Mineral surplus | 0 | 1 |
| Forces Supported sprites | 3 | 3 |

The original paid-support mark is at [930, 687, 943, 699] with three
ordinary Scouts. The Clean design removes it. All three sprites keep
their measured locations. Both branches keep nine minerals in stock and
the same production. The actual Workshop design uses ability bit 65536
and costs sixteen minerals. The two fresh captures per branch match
across sixteen measured checkpoints each, for 1,048 viewport locations.
[Cases](cases/design-workshop-clean-support.json) ·
[Original observations](observations/smacx-gog-2.0-design-workshop-clean-support.json) ·
[Evidence tests](../test_workshop_clean_support.py)

## Repeat the capture

Use the original installation, Wine and Windows Python helper from the
[original AI capture setup](ai-opening-contract.md#capture).

~~~sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/state_trace/cases/design-workshop-clean-support.json \
  --command 'python3 tools/behavior-tests/state_trace/workshop_clean_support_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-clean-support-raw' \
  --output /tmp/smacx-gog-2.0-design-workshop-clean-support.json --timeout 600 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_workshop_clean_support.py
~~~
