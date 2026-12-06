# Adjacent movement cost

`world.movement_step_cost.v1` returns the movement subunits quoted by the GOG SMAX 2.0 `hex_cost` helper at `0x00593510`. A full movement point has `road_rate` subunits. With the standard rate of 3, a return of 1 costs one third of a point. Zero-cost steps are preserved.

| Input | Meaning |
| --- | --- |
| `source`, `destination` | Each has native altitude band 0..7, rockiness 0..2 (flat, rolling, rocky), and a list of distinct tile items chosen from base, road, tube, fungus, river and forest. Bands 0..2 are water, with 2 denoting shelf. Synthetic combinations are allowed. |
| `step` | An adjacent pair on an 8 × 4 cylindrical map in doubled-x coordinates. East goes from (2,2) to (4,2), diagonal to (3,3), north to (2,0), and seam from (0,2) to (7,3). |
| `chassis`, `chassis_speed` | Chassis slots 0..8 use land, sea, and air triads in stock chassis order. The selected chassis's synthetic base speed is 1..8 whole movement points. |
| `unit_slot`, `offense`, `plan` | Basic design slot 0..63, signed weapon offense −1..127 and native plan 0..12. This permits testing slot-specific treatment independently of synthetic components. Weapon mode is zero, weapon and armor slots zero, and reactor one. |
| `faction`, `planet` | Moving faction 0..7, including native life. Its current PLANET rating is −4..4. |
| `xeno_owner`, `antigrav` | Xenoempathy Dome owner −1 (absent) or faction 0..7. The selected design's Antigrav Struts bit is the sole variable ability. |
| `toggle`, `road_rate` | Boolean seventh argument of the step cost query and the rules multiplier in 1..12 subunits per whole point. |

The corpus contains 648 paired infrastructure cases, 324 chassis/surface cases, 270 land fungus cases, 237 coastal cases and 120 faction/rate/offense cases. Disabling toggle, having antigrav and choosing a hovertank are independent inputs. The suite includes overlapping effects and both ends of a road, tube, fungus or river transition. For the matched pair of river tiles in the faction-7 fixture, stepping diagonally across the map seam returned 1 and stepping horizontally returned 3.

Each case uses a fresh guarded emulator and original `hex_cost`, with original `has_abil`, `proto_speed` and absolute-value dependencies when reached. Only declared fixture records can be read. The call has no permitted world writes. Output `movement_subunits` is a signed integer. The scope excludes order legality, pathfinding, actual vehicle movement, remaining moves, visibility and combat. An observed quote on a synthetic crossing establishes no ability to enter that tile.

Run from the checkout root to generate inputs and capture a separate record.

```sh
python3 tools/behavior-tests/generate_world_movement.py
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --repeat 2 --timeout 180 --cases tools/behavior-tests/cases/world-movement.json \
  --command 'tools/behavior-tests/.venv/bin/python -m world_rules.world_movement_original --exe /path/to/terranx.exe' \
  --output /tmp/smacx-world-movement.json
```
