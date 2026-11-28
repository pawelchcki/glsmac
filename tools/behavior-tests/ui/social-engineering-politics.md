# Original Social Engineering Politics controls

Two cases start the supported GOG Alien Crossfire 2.0 original from a fresh
Gaian/Citizen world with standard rules on a seeded 40×80 flat-arid map. Both
append a single `ENERGY, 100` pair to the private Gaian source copy. The
observer verifies 111 starting credits in the running game. One case retains
Centauri Ecology. The other replaces its starting-technology token with
`DocLoy` and verifies only technology ID 43 is present before observing
controls. No native state is changed after startup.

| Profile | Observed result |
| --- | --- |
| Centauri Ecology | The Politics row renders Frontier and three blank choice cells. Clicking the second cell does not change the draft. Cancel returns to the map with its initial native policy and energy state. |
| Doctrine: Loyalty | The Politics row adds Police State. Selecting it changes the window draft, with Efficiency 2→0, Support 0→2 and Police −1→1. Reset restores the Frontier draft. Cancel discards another selection, and reopening starts on Frontier. |
| Confirm and reopen | Confirm stores Police State and its draft ratings as the pending policy. The current model and ratings stay at Frontier in Mission Year 2101, and energy remains 111 with zero observed upheaval charge. Reopening shows the pending Police State draft. Cancel preserves that already-submitted pending choice. |

Two independent original runs agreed on all 15 checkpoints across both cases.
The observer reads every faction's current and pending policy, eleven ratings,
energy and paid upheaval cost. It also checks the roster, map, units, bases
and research independently of human visibility. Each open-panel checkpoint
reads the actual Politics labels and draft. Screen detection uses the game's
window visibility and two stable readbacks. The data records native integer
model IDs in Politics, Economics, Values and Future Society order and ratings
in Economy, Efficiency, Support, Talent, Morale, Police, Growth, Planet, Probe,
Industry and Research order.

The scenarios exercise availability, proposal, Reset, Cancel and Confirm.
They stop in Mission Year 2101, before any pending policy takes effect. Other
technologies, faction aversions, costs and refunds under different conditions,
policy application across turns, allocation sliders, preset maximization, audio
and timing remain open.

[Cases](cases/social-engineering-politics.json) ·
[Original observations](observations/smacx-gog-2.0-social-engineering-politics.json)

## Re-record

Supply the original installation, Wine with Xvfb, English Tesseract data,
Pillow and the Windows Python helper used to reproduce the
[seeded opening](../state_trace/reference-profile-contract.md). Set
`SMAC_UI_WINDOWS_PYTHON_ROOT` to the private Windows helper directory.

```sh
python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/social-engineering-politics.json \
  --command 'python3 tools/behavior-tests/ui/social_engineering_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-social-raw' \
  --output /tmp/smac-social-politics.json --timeout 295
python3 -m unittest discover -s tools/behavior-tests -p test_social_engineering_reference.py
```
