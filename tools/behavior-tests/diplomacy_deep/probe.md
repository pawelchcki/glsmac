# Unit subversion offers, base action menus and research-data theft

Each case starts the original four-argument SMAX probe controller at its function entry in an independently restored synthetic single-player world. Faction slots 1 through 7 are available. The actor is the local human player. Both the probe and its target occupy land, the probe has morale 4, and the two factions have no treaty. The only diplomatic flag varied is an existing infiltrator on base-menu cases.

## Field-unit offers

Vehicle slot 0 targets slot 1 on an adjacent land square outside a base. The actor uses a synthetic probe-team design. The target has a combat, colony or terraforming plan. Its prototype cost uses the stored unit-cost byte. The fixture varies both treasuries in energy credits, the target's social PROBE rating and faction mind-control immunity, the actor's PROBECOST percentage and Nethack Terminus, the target's Polymorphic Encryption, and the actor's Air Superiority and Algorithmic Enhancement. Other gates cover a second vehicle in the target stack, an air chassis, a native weapon, the stock Spore Launcher slot and a target-owned Hunter-Seeker Algorithm.

The target has a home base with an optional Punishment Sphere. Its headquarters can be absent or at supplied doubled-grid coordinates on a 64 by 32 map. The target vehicle is at (4, 2). Flat and wrapping maps exercise the horizontal seam.

At the first modal input wait the trace records the ordered popup section tags, the quote and available credits published by the original, and both formatted mission-rate strings. A notification reached before the wait yields its script tag. Teardown without a modal or notification yields `closed_before_offer`. The latter records an observed boundary shared by several paths. For example, with the same 28-credit quote the original opens only `SUBVERT` at 27 credits and also opens `SUBVERTMENU` at 28. No choice is delivered.

## Base action menus

The synthetic target is base 0 at (4, 2). The caller requests the local selection dialog. The ordered `action_ids` come directly from the controller's insert-item calls before its first modal wait.

| ID | Action |
| ---: | --- |
| 0 | Infiltrate datalinks |
| 1 | Procure research data |
| 2 | Activate sabotage virus |
| 3 | Drain energy reserves |
| 4 | Incite drone riots |
| 5 | Assassinate prominent researchers |
| 6 | Engage mind control probe |
| 7 | Introduce genetic plague |
| 8 | Free captured faction leader |

The matrix crosses headquarters status, existing infiltration, the steal-tech rule, expansion mode, presence of a captive in the target's seven-entry record, and attacker/target ownership of a gene-warfare technology. Technology rows specify their ID, ownership bitmask, both prerequisite slots and gene-warfare flag. Omitted technologies have zero flags, prerequisites and owners. Capture entries use slot indices 0 through 6, with −1 meaning none. Menu insertion is observed before action-specific execution or risk checks.

## Preliminary theft candidate

The stored vehicle action selects research-data theft at base 0, with the interactive selection flag cleared. The base has no earlier theft. The original MSVC random generator starts from a supplied unsigned 32-bit seed in synthetic thread-local storage. The trace stops immediately after the original ownership scan, before mission-rate formatting, directed selection or acquisition. It reads the raw candidate ID, the number of rejected attempts and the resulting unsigned RNG state. A scan that exhausts its 89 attempts can produce the original sentinel 9999.

Cases include empty ownership, knowledge by one or both participants, disabled technology rows, IDs 0, 87 and 88, mixed candidate sets, and all 42 ordered pairs of distinct non-native faction slots. For seed 1, an enabled target-only technology at slot 41 is selected on the first attempt. Changing its first prerequisite to −2 produces 89 rejections with the same resulting RNG state.

## Execution boundaries

The shared PE runner verifies the Alien Crossfire executable fingerprint before loading its optional dependencies. The adapter supplies a guarded Windows exception-chain head, a pointer to synthetic CRT thread data and headless UI services for popup construction, optional icon lookup, successful menu-text opening, text retrieval and item insertion. The unavailable icon takes the original controller's no-icon branch. The item hook captures the original action ID. The original handles ability and facility checks, stack counting, quote computation, rate formatting, eligibility, RNG advancement and candidate selection.

The contract ends at the published offer, notification, popup teardown, populated action menu or completed preliminary candidate scan. It leaves AI spending decisions, mission execution, success/detection rolls, energy debits, unit transfers, subsequent technology acquisition, and rendered or localized UI outside its coverage.
