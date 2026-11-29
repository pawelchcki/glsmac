# Original Alien Crossfire Workshop component panels at 800×600

The original starts the seeded seven-player Gaian opening on a physical
800×600 display. Two independent sessions match at fourteen checkpoints.
The route opens Workshop, dismisses its first tour, opens five original
component views, and closes each with Escape. Done returns to the map.
The recorder verifies the same installed prototypes, draft components,
actors and player state through the route.
[Declared case](cases/crossfire-workshop-components.json) ·
[Original observations](observations/smacx-gog-2.0-crossfire-workshop-components.json)

| Original view | Visible original result |
| --- | --- |
| Chassis | Nine painted cards, Infantry selected, Land 1 |
| Shielding | Fourteen painted cards, No Armor selected, Shielding 1 |
| Reactor | Four painted cards, Fission Plant selected, Power 1 |
| Special Ability 1 | No Special Ability selected, OK and Cancel |
| Special Ability 2 | Chief Engineer warning about the Neural Grafting prerequisite, with OK |

The first ability dialog measures `[187,252,613,349]`. The second
ability warning measures `[140,202,660,399]` and includes the original
illustration, prerequisite text and OK button. Both modal phases read
native Workshop state 2, and Escape returns it to 1. Installed design
slot 64 retains an ability word of zero throughout this route. The
original active design view and its component display are also sampled
at every return.

The index includes each measured card, available glyphs, unavailable
silhouette positions, footer regions, overlay geometry and separate
registered local and client bounds. The index contains 1,052 viewport,
241 native client and 241 local rectangles, plus fourteen actor points.
Viewport rectangles use an
unscaled top-left origin with exclusive right and bottom edges. Other
technologies and selection effects are outside this observed route.
[Compact Weapon picker](crossfire-workshop-viewport.md) ·
[1024×768 Reactor and abilities](design-workshop-special-locations.md)

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture),
including `SMAC_UI_WINDOWS_PYTHON_ROOT`.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-workshop-components.json \
  --command 'python3 -m ui.crossfire_workshop_components_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-compact-components' \
  --output /tmp/smac-compact-components.json --timeout 600 --repeat 2 --jobs 1
python3 -m unittest discover -s tools/behavior-tests -p 'test_crossfire_workshop_components.py'
```
