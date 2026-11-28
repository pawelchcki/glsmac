# Classic Laser Squad production, milestone and unit selection

Two independent runs of the pinned GOG classic `terran.exe` replay the
[Applied Physics Laser Squad creation and availability route](classic-workshop-laser.md).
This case uses a randomly generated start whose city reports two net minerals a
turn. The recorder checks that rate from the original city panel before any
production selection or turn advance. Each worker uses up to four fresh starts
to find that precondition. The map uses original generation and the city keeps
its natural production stock, rules, and treasury.

| Step | Observed original response |
| --- | --- |
| Change production | Highlighting Laser Squad leaves Colony Pod as the city project. OK changes the project to Laser Squad. The city reports two turns remaining and eight empty queue rows. |
| Advance to MY2102 | The Operations Director's default warning selection is Cancel. Yes and OK advance the turn. Opening Gaia's Landing again shows Laser Squad with one turn remaining, two net minerals, and an empty queue. |
| Advance to MY2103 | Yes and OK on the second warning advance production to the first-vehicle-prototype milestone. Back returns to the milestone gallery, and Close exposes the map. |
| Select the completed unit | Gaia's Landing's build message names Laser Squad. Its 2-1-1 occupant appears beside the original Scout. Clicking the new occupant brings up the first-unit guide. Close reveals the selected Laser Squad, Green morale, Gaia's Landing as home, one move, and no orders. |
| Inspect the design | Reopening the Workshop retains `1. Laser`. Selecting it shows a 20-mineral cost, `PROTOTYPE COMPLETE`, 1 active, and 1 in production. |

The observer measures the production picker grid and controls, city project
and queue, warning text and choices, milestone caption and controls, selected
media ink, build notification, occupant cards, first-unit guide, selected
unit and Workshop fields. The guide records the visible origin of its pointer
at the overlay. Bounds are half-open 1024 × 768 viewport pixels from the
top-left. The inherited creation trace separately covers the unchanged
Workshop draft layout.

The case observes classic rendered state. Native unit and design fields,
other terrain and rates, unit movement, exact world positions, rotating art,
and the milestone soundtrack remain outside this capture. Screenshots stay
private.

[Declared input](cases/classic-workshop-laser-production.json) ·
[Original observations](observations/smac-gog-classic-workshop-laser-production.json)
