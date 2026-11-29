# Alien Crossfire ability-slot filtering and order

Two fresh original GOG Alien Crossfire runs use the same seeded Gaian
Infantry draft as the [Neural Grafting trace](design-workshop-neural-abilities.md).
The copied faction source retains Ecology and adds only `Neural` and
`Integ`. The original reports native technology IDs `[6, 37, 52]` in
MY2101.

| Original operation | Observed response |
| --- | --- |
| Select High Morale in Ability 1 and open Ability 2 | The second picker shows No Special Ability and Non-Lethal Methods. High Morale has no row. Pressing Down again at Non-Lethal Methods keeps the highlight there. Cancel preserves the draft. |
| Confirm Non-Lethal Methods in Ability 2 and open Ability 1 | The first picker shows No Special Ability and High Morale. Non-Lethal Methods has no row here either. Down at High Morale keeps the highlight there. |
| Confirm No Special Ability in Ability 1 | Ability 1 becomes None. Non-Lethal Methods stays visibly in Ability 2. The native mask is `4194304` and the quote drops to 8 minerals. Ability 2 again offers both named abilities, including its current Non-Lethal Methods row. |
| Replace Ability 2 with High Morale | Ability 1 stays None. Ability 2 displays High Morale and the mask changes to `16384`. The first picker now omits High Morale and offers Non-Lethal Methods. |
| Select Non-Lethal Methods in Ability 1 | The draft displays Non-Lethal Methods first and High Morale second. It has the same `4210688` mask and 16-mineral quote as the earlier draft with the opposite card order. |
| Apply and reopen the committed design | The original commits prototyped Trained Infantry in slot 64. It immediately displays High Morale first and Non-Lethal Methods second, with the same mask and 16-mineral quote preserved. Closing and reselecting the roster card gives the same committed display. |

The two-row picker outline measures `[199, 325, 825, 445]`. With three
rows it measures `[199, 315, 825, 454]`. The trace includes both card
locations, each option label and cost, selection and button locations,
the mineral quote, and the native draft and committed prototype. Bounds
are half-open viewport pixels at 1024 × 768.

Both runs verify the all-player world and preexisting active prototype
rows throughout. The case covers the two unlocked abilities in the
declared Infantry draft. Raw screenshots and the copied faction source
stay private.

Run the asset-free tests with
`python -m unittest discover -s tools/behavior-tests -p test_workshop_second_ability_eligibility.py`.

[Declared case](cases/design-workshop-second-ability-eligibility.json) ·
[Original observation](observations/smacx-gog-2.0-design-workshop-second-ability-eligibility.json)
