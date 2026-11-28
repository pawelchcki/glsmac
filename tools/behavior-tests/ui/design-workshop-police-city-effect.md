# Original Workshop Non-Lethal Methods and city policing

This Alien Crossfire case uses the repeated
[Police Infantry availability fixture](design-workshop-police-chassis-eligibility.md).
The original Workshop applies Non-Lethal Methods to Infantry and commits
the same prototyped slot-65 Police Infantry with an 8-mineral production
quote. The copied faction
file retains Centauri Ecology and adds Doctrine: Air Power and Intellectual
Integrity. The game remains at Citizen difficulty in MY2101.

To give the two units something to police, the original Scenario Editor
raises Gaia's Landing to eight inhabitants. Eight actual resource-map
clicks put all eight to work. The editor's Create Unit list places one
Police Infantry on the adjacent tile (21, 67). The editor is then switched
off. From this point, only ordinary movement and city controls change the
garrison. The original keeps the editor-use mark as part of the fixture.

| Garrison at Gaia's Landing | Unmodified drone portraits | Police row | Final drone portraits |
| --- | ---: | --- | ---: |
| Original Scout Patrol alone | 2 | 7 workers and 1 drone | 1 |
| Empty after Scout Patrol moves west | 2 | Absent | 2 |
| Police Infantry alone after moving west into the city | 2 | 8 workers and 0 drones | 0 |

Native movement places the Scout at (17, 67) and the Police Infantry at
(19, 67) by the last comparison. The Scout starts with an independent home
ID and affects the city while stationed there. The Police Infantry keeps
Gaia's Landing as its assigned home while physically outside, where the
empty-garrison view shows two drones. The Gaian Police rating stays at −1.
The city population, worked tiles, reserves, projects, all other observed
units, and all seven factions' policies and treasuries stay fixed during
the comparison.

The [case](cases/design-workshop-police-city-effect.json) and
[evidence](observations/smacx-gog-2.0-design-workshop-police-city-effect.json)
contain 19 checkpoints and 197 element rectangles from two matching original
runs, plus 33 measured elements at the Workshop commit. The trace measures
the rendered Psych tab, Unmodified and Police labels, each visible portrait,
the separate Inhabitants strip, actual placement controls, and worked-tile
markers. Citizen roles come from the original portrait-frame colors, and
garrison membership comes from original native unit coordinates.
Coordinates use a top-left 1024 × 768 viewport with exclusive right and
bottom edges. The recorded comparison is for one city, one unit at a time,
and one paused year at the stated Police rating.

## Re-record

Use the original assets, Wine and Windows Python helper from the
[stock case](design-workshop-trace.md).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-police-city-effect.json \
  --command 'python3 tools/behavior-tests/ui/workshop_police_city_effect_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-workshop-police-city-effect-raw' \
  --output /tmp/smac-workshop-police-city-effect-observations.json --timeout 590 --repeat 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_police_city_effect.py'
```
