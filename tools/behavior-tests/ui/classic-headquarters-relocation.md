# Classic Headquarters relocation through production

Two fresh original Classic `terran.exe` runs under Wine 11.20
matched all 44 checkpoints.

The original starts with the verified two-city Gaian fixture. A Colony
Pod placed through the Scenario Editor has founded Test Grove through
the ordinary Build command. The two cities stay at population one.
Gaia’s Landing has the only Headquarters, and Test Grove’s Facilities
list is empty. [Two-city fixture](classic-governor-base-scope.md),
[declared case](cases/classic-headquarters-relocation.json),
[original observations](observations/smac-gog-classic-headquarters-relocation.json).

The tested route turns off Gaia’s Landing’s Governor and opens
**Change** at Test Grove. The fourth card reads **(Relocate)
Headquarters** and describes **Efficiency**. OK starts Headquarters and
leaves both Governors off. Base Operations reads **12/20** for Gaia’s
Landing’s Formers and **10/50** for Test Grove’s Headquarters.

The original Edit Minerals field changes Test Grove’s stock to **51**.
The recorder reopens the field, reads 51 and leaves it unchanged.
Closing Base Operations returns to the map. The Scenario Editor is
visibly deactivated. Base Operations still shows **51/50**, ready in
zero turns, and Gaia’s Landing is still at **12/20**.

The ordinary End Turn enters MY2102 and the Operations Director says
**Test Grove builds Headquarters.** The default **Zoom to Base
Control** opens the first-facility Archives detail. Back and Close show
Test Grove with Headquarters installed during upkeep. Escape returns
to the normal map, which carries the same completion notice.

In the cities and reopened Base Operations report, the two Governors
stay off and both waiting queues stay empty. Test Grove keeps its new
Headquarters and switches to Stockpile Energy, reported at **0/0**.
Gaia’s Landing’s Facilities list becomes empty, and its Formers advance
to **14/20** with its original Scout still stationed there. Neither
city has a supported unit. The Base Operations city icon changes from
the wider to narrower rendering for Gaia’s Landing and from narrower
to wider for Test Grove. Both map caption origins remain fixed within
each run.

| Original element | Measured bounds |
| --- | --- |
| Relocate Headquarters card / focus | [581, 69, 713, 174] / [582, 70, 712, 173] |
| Change Production OK | [512, 505, 612, 525] |
| Mineral field / OK | [178, 366, 843, 398] / [181, 410, 508, 430] |
| Base Operations rows, Gaia’s Landing / Test Grove | [193, 59, 831, 99] / [193, 101, 831, 141] |
| Completion notice | [389, 293, 612, 308] |
| Completion Zoom / Proceed | [183, 420, 838, 440] / [183, 442, 838, 462] |
| Archives Back / Close | [824, 748, 1024, 767] |
| Test Grove installed Headquarters | [720, 126, 794, 137] |
| Test Grove Stockpile Energy map glyph | [-20, 14, 77, 25] |

Bounds are half-open. The map project glyphs use pixels relative to
that city’s caption. The other listed bounds use 1024×768 viewport
pixels from the top left. Both city names and project labels are
measured on the original map. Absolute positions, founding plots and
raw frames stay private. In the paired private Resource readbacks for
this case, energy intake drops by one at Gaia’s Landing and rises by
one at Test Grove. Both cities retain their pre-turn nutrient and
mineral intake. The public repeat comparison covers the painted
Resource labels. Supplemental runs on other generated landscapes
included a 40-turn pre-edit forecast and an active Colony Pod whose
Build input left the map open. This trace covers one
relocation through actual production. It leaves the general efficiency
calculation, sprite silhouettes, rival city changes and later upkeep
unobserved. [Recorder](classic_headquarters_relocation_original.py),
[evidence tests](../test_classic_headquarters_relocation.py).

## Repeat the capture

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` and use the
[original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-headquarters-relocation.json \
  --command 'python3 tools/behavior-tests/ui/classic_headquarters_relocation_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-hq-raw' \
  --output /tmp/smac-gog-classic-headquarters-relocation.json --timeout 565 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_headquarters_relocation.py
```
