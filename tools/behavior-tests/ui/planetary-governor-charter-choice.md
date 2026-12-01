# Original Governor Charter Yea and Veto

Each branch replays the entire [frozen original human-Governor route](planetary-governor-cooldown.md). The recorder compares its complete output before clicking the Charter ballot. The common MY2111 native ballot has Deirdre as Governor 1, proposal 8, no human vote or outcome yet, and votes [0,-1,-3,-2,-1,-1,-2]. The original displays Yea 3 / Nay 2 with Zakharov abstaining.

Clicking the measured Yea at [269,656,429,676] gives Deirdre a Yea marker and native vote -1. The original displays Yea 4 / Nay 2 and Measure Passes, with native outcome 1. Clicking the measured Veto at [432,656,592,676] gives Deirdre a Nay marker and native vote -2. The original displays Yea 3 / Nay 3 and Measure Fails, with native outcome -1. This Veto observation reaches a tied failure. An executive veto against a tally that still passes after the human vote remains untested.

In both branches, the actual result OK at [269,656,756,676] returns to the original Commlink in MY2111. The native outcome stays readable and the map HUD shows 21 energy. Reopening the same original Council control reveals a different third agenda row after each decision. Yea changes it to Reinstate U.N. Charter with Atrocity Prohibitions Return. Veto leaves Repeal U.N. Charter with Atrocity Prohibitions Lifted. The row retains [183,458,838,478] in both branches. The recorder stops on this reopened agenda.

The seven-faction world, directed relationships, actors, research, treasuries and 1,600-tile projection agree with the measured pre-vote state apart from the modal field. The separately verified setup rules word remains 6670. The agenda supplies the observed policy readback. The active policy bit and the consequences of specific gameplay actions remain outside this trace.

The record measures all seven seats and vote marks, resolution glyphs and acknowledgment, the returned map and Commlink controls, and the original reopened agenda. Rectangles are half-open viewport pixels at 1024×768.

## Repeat the original capture

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture) and `compare.py record` with `ui/cases/planetary-governor-charter-choice.json`. The reference command uses `-m ui.planetary_governor_charter_choice_original` with a fresh private artifact directory. The branch captures run sequentially and each branch must agree across two fresh original runs.
