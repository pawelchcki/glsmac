# Classic defended land-base capture

The pinned GOG Classic original opens the shipped **3Conquer / conquer.SC** scenario through the Scenario menu. At MY2169 the Spartans defeat the Gaian Scout Patrol defending **Gaia's High Garden** and capture the city with a second move. One case records 27 checkpoints, including 12 native world checkpoints, with two independent matching runs at 1024 × 768.

[Declared scenario and inputs](cases/classic-conquer-capture.json) · [Original recorder](classic_conquer_capture_original.py) · [Paired observations](observations/smac-gog-classic-conquer-capture.json) · [Asset-free evidence tests](../test_classic_conquer_capture.py)

## Setup and ordinary game inputs

- The recorder verifies the installed original `terran.exe` and shipped scenario file before opening the scenario. The original map has a native 48 × 48 staggered coordinate range, 1,152 valid cells, six cities and nine units. Original playable slots 1–7 are accounted for, including slots with no actors. The stock active Unity Rover's visible home is Bunker 118.
- The original Scenario Editor creates exactly one independent Elite Spartan Unity Rover on adjacent dry land at (28,14). A real communications prompt offers contact with Deirdre. The prompt’s speaker and controls are measured. The incidental channel number varies, so the recorded prompt bounds stop at the stable speaker text. The recorder selects No and acknowledges the following hostile response. The editor is deactivated before the two combat and movement inputs.
- The existing [pinned Classic RNG helper](classic_dogpile_seed_win.py) sets the original CRT and game seeds to 1 and verifies both readbacks. The native actor, base and focused occupancy observations agree before and immediately after seed staging. Ordinary north movement then uses two separate original numeric-keypad inputs. The fixture declares the staging and seed, so this evidence is scoped to this reproducible battle.

## Measured result

| Checkpoint | City at (28,12) | Target project and stored minerals | City support | Staged Rover |
| --- | --- | --- | --- | --- |
| Before combat | Gaian, population 2 | Formers, 0 | One Gaian Scout Patrol, also stationed here | At (28,14), damage 0, 3 displayed moves |
| After defended combat | Gaian, population 2 | Scout Patrol, 0 | Empty after defender defeat | At (28,14), native damage 3 and 30% painted, 2 displayed moves |
| After subsequent entry | Spartan, population 2 | Scout Patrol, 0 | Empty | At (28,12), native damage 0, 1 displayed move, independently stationed |

The production switch is already observed while the city is still Gaian, after the defending Scout is removed. The original Security Chief reports 87 diverted credits, matching the 91 → 178 change in mission HUD reserves and the captured city's 178 readback. Virgin Soil remains Gaian. Its project changes from Scout Patrol to Formers between the capture notice and the returned map, with zero stored minerals in both readings. Every other observed city's owner, population, project and minerals remain unchanged. The eight unrelated units retain their observed actor fields. Native slot indices compact on defender removal. They are observation slots, and the tests account for that compaction while checking units and their home-base references.

The original captured city displays two citizens, Scout Patrol, no filled mineral cells, no waiting items, and empty Forces Supported. The separate stationed strip shows the captured tile's Rover. The city's Resource and Support tabs show the stock readbacks, including 1 mineral intake and 0 consumed. The observed native home slot stays `-1` for the captor, corroborated by its painted Independent status. The observed base-population byte, selected coordinate and original city paint agree at the captured location.

## Coverage boundary

The paired observer covers the scenario selection, declared Editor controls, incoming communication and close, ordinary combat completion and damage guide, subsequent capture notification, campaign energy and year, map base label and selected tile, city tabs and both roster regions. It traces actor positions and focused cell occupancy, with owner partitioning and production/support per city. Reported rectangles are measured original viewport paint in top-left half-open coordinates. World coordinates and tile record offsets are identified separately.

This fixture is a non-final land-base capture inside a shipped scenario, with checkpoints in a single mission year. Combat animation timing, other RNG seeds and defender stacks, subsequent city upkeep, faction elimination, campaign victory conditions, communication acceptance, individual faction treasury/technology records, and the behavior of a natural unseeded campaign are outside the recorded route.

## Reproduce the original pair

Use the installed original files, Wine, Tesseract, and Windows Python configured by `SMAC_UI_WINDOWS_PYTHON_ROOT` for the pinned RNG helper. The adapter launches separate Wine prefixes and retains images and RNG receipts in the supplied private directory.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-conquer-capture.json \
  --command 'python3 tools/behavior-tests/ui/classic_conquer_capture_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-conquer-capture-raw' \
  --output /tmp/smac-gog-classic-conquer-capture.json --timeout 420 --repeat 2 --jobs 2

PYTHONPATH=tools/behavior-tests python3 -m unittest test_classic_conquer_capture

python3 tools/behavior-tests/original_locations.py --edition classic \
  --case classic-conquer-high-garden-land-capture --kind all --summary
```
