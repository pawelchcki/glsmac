# Original Needlejet with two abilities and Save/Load

The GOG Alien Crossfire 2.0 executable runs the seeded Gaian Citizen
fixture on a flat arid 40 × 80 map. The private copy of the faction file
retains Centauri Ecology and adds Doctrine: Air Power, Intellectual
Integrity and Neural Grafting through the original `DocAir`, `Integ`
and `Neural` tokens. The original reports native technology IDs
`[6,37,39,52]`. The game stays in MY2101.

| Original controls | Observed result |
| --- | --- |
| Open the Workshop and Special Ability 1 | The Needlejet draft starts with Air Superiority. The picker shows No Special Ability, Air Superiority and High Morale. The two named abilities each display Cost 1. Escape preserves the draft. |
| Open Special Ability 2 | The picker offers No Special Ability and High Morale. Down moves the highlight and Cancel preserves the Air Superiority-only draft. |
| Reopen, Down, Enter and Apply | Choosing High Morale puts both flags in the draft. Apply commits Trained Gun Tactical in slot 65, with flags `16416`, raw cost 4, a set prototyped flag and a visible quote of 32 minerals. The preview reads `<1>-1-8 SAM, Trained`. |
| Reopen, reselect, then Save | Selecting slot 65 shows the same abilities and quote. The original Save selector writes `TRACE.SAV` in the isolated save directory. |
| Reopen, select slot 65, and choose No Special Ability in the second picker | The original creates a new draft in slot 66 with Air Superiority only. The quote drops to 24 minerals. Apply adds Gun Tactical in slot 66 with flags 32 and raw cost 3. Slot 65 retains both abilities. |
| Load `TRACE.SAV`, accept the summary and reselect | By the time the Load summary appears, the original has discarded the design created after Save. The saved slot 65 retains both abilities, name and cost. Its reselected Workshop cards, controls and native draft match the pre-Save selection. |

The [recording](observations/smacx-gog-2.0-design-workshop-needlejet-dual-ability.json)
contains 31 checkpoints and 505 viewport measurements in each of two
fresh matching original runs. The original world for all seven factions
and the unrelated prototype rows match throughout. The observer verifies
that the original writes a nonempty save and that it retains its bytes
for the rest of each run.

The trace measures both ability picker outlines, every row label and
cost, highlights, OK and Cancel. It also measures both ability cards,
their headings and detail text, the chassis and its movement, the quote,
and Apply, Done and Cancel. The Workshop card and button measurements
cross-check live native rectangles. The save selector geometry includes
the visible file entries, filename field, selection and buttons, and the
load summary includes the original difficulty and mission year. Pixel
bounds use the original 1024 × 768 viewport, upper-left origin and
exclusive right and bottom edges. Saves and screenshots stay private.

This covers one unbuilt pair on the Needlejet and a same-process reload.
Other ability combinations, fresh-process loading, and production or
flight with this exact combination remain untested.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests \
GLSMAC_CONTEXT_BOOTSTRAP_LOCK=/tmp/wasmsmac-original-capture-wine.lock \
  python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/design-workshop-needlejet-dual-ability.json \
  --command 'python3 -m ui.workshop_needlejet_dual_ability_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-needlejet-dual-raw' \
  --output /tmp/smac-needlejet-dual-observations.json --timeout 465 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p 'test_workshop_needlejet_dual_ability.py'
```
