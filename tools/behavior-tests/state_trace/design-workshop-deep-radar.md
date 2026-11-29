# Original Deep Radar and discovery after moving

The two branches use the original GOG Alien Crossfire executable and separate seed-1 arid games. The private copied Gaian faction source starts with Advanced Military Algorithms. Both branches open the original Workshop, select Deep Radar from the original Special Ability list and apply the resulting Scout Infantry at slot 64. The roster and native component fields are checked after returning to the map.

The control keeps the opening Scout Patrol. The Radar branch changes the same actor's two-byte design pointer to the authored Scout Infantry, with readback and an all-player world comparison. Both actors use the original southeast input from (19,67) to (20,68). The probe reads all seven factions' discovered tiles before and after the move and checks that the other factions and their world state are unchanged.

Native map coordinates and original viewport pixels are separate fields. The fixed native camera and tile pitch identify each newly discovered tile's interior. The recorder measures the actual arid-colored pixels in that interior after the move and verifies that no matching terrain pixels were painted in the same interior before it. Those bounds cover the measured interior terrain, using exclusive lower-right coordinates. HUD and Workshop locations are measured separately in the original 1024×768 viewport. The comparison is scoped to this same-turn move on the declared flat terrain.


Both original moves spent three movement thirds. The plain Scout keeps
21 visible tiles and Deep Radar reaches 28. The seven newly discovered
locations are (19, 71), (20, 72), (21, 71), (22, 70), (23, 67), (23, 69),
and (24, 68). Each measured interior has 1,775 matching arid pixels out
of 1,807 sampled pixels after the move. The plain Scout's private frames
show zero matching terrain pixels at those interiors. The other six
factions' visible tiles and the original camera remain fixed.

The original ability picker shows the author's choices and cost. The
applied design uses native ability bit 2 and shows an eight-mineral
cost. Two fresh repeats match in each branch. The record contains
16 checkpoints and 575 measured viewport locations.
[Cases](cases/design-workshop-deep-radar.json) ·
[Original observations](observations/smacx-gog-2.0-design-workshop-deep-radar.json) ·
[Evidence tests](../test_workshop_deep_radar.py)

## Repeat the capture

Use the original installation, Wine and Windows Python helper from the
[original AI capture setup](ai-opening-contract.md#capture).

~~~sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/state_trace/cases/design-workshop-deep-radar.json \
  --command 'python3 tools/behavior-tests/state_trace/workshop_deep_radar_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-radar-raw' \
  --output /tmp/smacx-gog-2.0-design-workshop-deep-radar.json --timeout 600 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_workshop_deep_radar.py
~~~
