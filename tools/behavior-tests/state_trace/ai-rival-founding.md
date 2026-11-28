# Original Hive Colony Pod founding

The original Hive AI founds Proletarian Knot at `(8, 68)` during its turn from
MY 2103 to MY 2104. The previous human-phase checkpoint has a Hive Colony Pod
standing at that tile. At the next checkpoint, the new Hive base occupies the
tile, the Pod is gone, and every other starting vehicle and base is accounted
for. [Case](cases/ai-rival-founding.json),
[original observations](observations/smacx-gog-2.0-ai-rival-founding.json).

## Declared startup

The private original GOG Alien Crossfire 2.0 game uses Gaian/Citizen, seed 1,
and a synthetic 40×80 coastal ridge file loaded through Start Game. The map
retains the earlier flat fixture's farm and resource inputs on land and adds
ocean-shelf margins and a varying inland ridge. During startup, original
terrain processing produces 240 shelf tiles, 1,360 land tiles, 461 moist tiles,
and 191 rainy tiles. Original native readback accounts for all 1,600 tiles.
The five remaining mineral-resource flags and the 1,355 nutrient-resource
flags sit on land. [Earlier flat farm and resource case](ai-rival-pods.md).

The private Hive faction text adds the supported `UNIT, 0` starting bonus.
The original game places one extra vehicle, a Hive Colony Pod, at the Hive
first base `(4, 68)`. Its native home index is `−1`. The other seven vehicles
and seven starting bases appear with their native owners. Only Gaia is human.
The driver holds the Gaian unit, then uses Turn Complete for each round.
The AI moves the Pod and chooses when and where to found the base.

## Observed phases

| Mission year | Hive Pod | Order code | Native bases | Native vehicles |
| --- | --- | --- | --- | --- |
| 2101 | (4, 68), at The Hive | 0 | 7 | 8 |
| 2102 | (6, 68) | 24 | 7 | 8 |
| 2103 | (8, 68), at the future site | 0 | 7 | 8 |
| 2104 | Consumed at founding | — | 8 | 7 |

The future site is in Hive territory on land, with no base flag in MY 2103.
It sits four staggered-map X coordinates from The Hive with the same Y value.
The final native tile flags show the new base. Proletarian Knot appears at
native base slot 7 with population 1, one worker, 10 minerals, zero nutrients
and Scout Patrol as its current project. The original Hive capital continues
its own Colony Pod project and has 8 minerals and 21 nutrients at the final
checkpoint. Vehicle slot 2 becomes a University Scout Patrol after the Pod is
removed and native slots compact. Each vehicle is tracked by its unique
owner and design in this fixture. Native slot numbers are recorded separately.

The final round also records original hardware execution breakpoints for the
AI turn, colony action, base initialization and vehicle removal. On the Hive
turn, the original enters the colony action with Pod slot 2, initializes the
eighth base, then removes that Pod. By the University turn entry, the game
reports eight bases and seven vehicles. The 10 events include each remaining
rival turn and the native-life turn in MY 2104. The hardware events and native
readbacks come from the ordinary original game under Wine 11.20. The private faction
input and synthetic map are fingerprinted. Two fresh runs agree at four
all-player checkpoints and in the founding-round event sequence. Original
screenshots, map inputs, and runtime files stay private.
[Recorder](ai_rival_founding_original.py),
[guest observer](ai_rival_founding_win.py),
[evidence tests](../test_ai_rival_founding_reference.py).

This case covers an input-granted Hive Pod tracing one approach and one
founding. The earlier flat map covers produced rival Pods. Site scoring,
founding by a produced Pod, settlement for the other factions, and further
colony growth remain open.

## Re-record

Use the original capture dependencies and set `SMAC_UI_WINDOWS_PYTHON_ROOT`
to the Windows helper directory. [Capture dependencies](ai-opening-contract.md#capture).

```sh
python3 tools/behavior-tests/state_trace/run.py record \
  --cases tools/behavior-tests/state_trace/cases/ai-rival-founding.json \
  --reference-command 'python3 tools/behavior-tests/state_trace/ai_rival_founding_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-ai-rival-founding-raw' \
  --output /tmp/smac-ai-rival-founding.json --timeout 270
python3 -m unittest discover -s tools/behavior-tests -p test_ai_rival_founding_reference.py
```
