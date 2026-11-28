# Original University research completion in MY2106

This case repeats the [seeded Gaians/Citizen opening](ai-opening-contract.md)
through the settled MY2107 human phase. The seven yearly checkpoints retain all
factions, units, bases, projects, and research. The first seven checkpoints of
the independent [later opening trace](ai-later-opening-contract.md) provide the
matching world states. This case records the call that completes the University
target shown at those year boundaries.

## Observed completion

University Base at (12, 8) calls `tech_research` with three labs in native turn 6.
Its faction has nine accumulated labs and Planetary Networks (32) selected. The
original compares twelve accumulated labs with the runtime requirement of ten.
One lab was needed when the call began.

The passing comparison leads to `tech_advance`. It clears the active target and
calls `tech_achieved` with Planetary Networks. The verified ownership store sets
the University's bit for that technology while the accumulated value is twelve.
The award returns, and `tech_advance` returns Planetary Networks. Later in the
same `tech_research` call, the game resets accumulated labs to zero. The two labs
above the requirement are gone in the observed call. `tech_selection` then
returns Biogenetics (0) and sets the research target. `tech_research` returns with
that target active and zero labs, matching the settled MY2107 checkpoint.

## Observation

The observer reuses the [pinned original technology debugger](ai-technology-contract.md)
and arms after Hold at the MY2106 Turn Complete checkpoint. It checks loaded
call targets and return stacks, validates the base's native slot, pointer, owner
and location, and reads the comparison's actual threshold operand. At acquisition
it checks the technology argument and compares all 89 ownership bytes across
the verified store. Only the University's bit for Planetary Networks changes.
Technology names come from the loaded definitions. The eleven events and
measured contribution, requirement and remaining labs appear under
`university_research_completion` at `year-2107`.

Other factions' within-turn completions, alternate threshold inputs, target
scores and eligibility, random draws, and elapsed time remain open.

Select `cases/ai-research-completion.json` with the [opening capture dependencies](ai-opening-contract.md#capture)
and use `-m state_trace.ai_research_completion_original` for the reference
command. Keep diagnostics and fresh runtime artifacts outside the checkout.
The reference runner requires two matching independent executions.
