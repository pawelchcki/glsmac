# Alien Crossfire Non-Lethal Methods on Infantry and Needlejet

The original GOG Alien Crossfire executable uses the
[seeded Needlejet fixture](design-workshop-needlejet.md). The copied faction
file retains Centauri Ecology and adds Doctrine: Air Power and Intellectual
Integrity. Native tech IDs are `[6, 37, 39]`, and the game stays in MY2101.
Both repeated runs start with the same seven-faction world and existing
prototype table as the independent Needlejet recording.

| Original controls | Observed result |
| --- | --- |
| Open Special Ability 1 on the Needlejet draft | The picker shows No Special Ability, Air Superiority and High Morale. Pressing Down at the final row leaves High Morale highlighted. Escape keeps Air Superiority in the draft. |
| Choose Infantry and reopen Special Ability 1 | The same draft slot now has four rows. Non-Lethal Methods appears fourth with x2 Police powers and Cost 1. The extra row grows the picker frame from `[199, 315, 825, 454]` to `[199, 306, 825, 464]`. |
| Hover and then select Non-Lethal Methods | Hover lightens the row glyphs while No Special Ability stays selected. A click moves selection to row four. Enter sets flags `4194304` in draft slot 65. The Infantry preview quotes 8 minerals. |
| Choose Needlejet with Non-Lethal Methods set | The chassis change succeeds and clears the ability flags to zero in the same draft slot. The Workshop displays None and a 16-mineral Gun Needlejet preview. The reopened Ability 1 picker has three rows again. |
| Return to Infantry and reselect Non-Lethal Methods | The draft initially stays clear and the fourth ability row is available again. Reselecting the row and pressing Apply commits prototyped Police Infantry in slot 65. Closing and reselecting the roster card preserves its recipe and 8-mineral quote. |

The control comparison measures the complete Chassis and Ability 1 picker
cells, row labels, costs, hover glyphs, selection, and buttons, along with
the Workshop controls and resulting draft cards. Each sampled ability row
hover captures eight frames starting at least 200 ms after the pointer move,
with at least 250 ms between captures. Neither sampled row showed a separate
tooltip frame during those observations. Rectangles are half-open
1024 × 768 viewport pixels from the top left.

The original all-player world and earlier active prototype rows stay fixed
throughout. Scope covers this one ability on the tested Infantry and
Needlejet drafts. Original screenshots and the copied faction file stay
private.

Run the asset-free tests with
`python -m unittest discover -s tools/behavior-tests -p test_workshop_police_chassis_eligibility.py`.

[Declared case](cases/design-workshop-police-chassis-eligibility.json) ·
[Original observation](observations/smacx-gog-2.0-design-workshop-police-chassis-eligibility.json)
