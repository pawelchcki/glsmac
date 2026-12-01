# Original Nerve Gas Pods attack choice and forecast

The cases use pinned GOG Alien Crossfire 2.0 at its original 1024×768 viewport. Each starts a fresh Citizen Gaian game with seed 1 on a declared 40×80 flat arid map. A private Gaian text adds the original High Energy Chemistry technology (`Chemist`). The original ability rules remain installed. The adapter records the map, original faction text, and updated faction text hashes.

The Workshop opens a plain Scout Infantry draft with chassis, weapon, armor, and reactor `(0,0,0,1)`. Its Special Ability picker offers No Special Ability and Nerve Gas Pods. The latter paints `NERVE GAS PODS: CAN +50% OFFENSE (ATROCITY)`. The original Apply commits `X Scout Infantry` in faction slot 65 with ability bit 1048576. The plain draft and both the selected preview and committed design paint an eight-mineral quote. The same original authoring steps run in all cases.

The map fixture places the existing Hive Scout slot 1 at the visible vacant tile `(20,68)`, adjacent to the Gaian slot 0 at Gaia's Landing `(19,67)`. The fixture changes the matching tile occupancy records and ORs the declared relationship mask 24 in both directions. It also binds the already committed design to the opening Gaian unit in the two ability branches. The adapter guards the native recipe, exact writes and readbacks, and whole-world equality across all other sampled fields during setup. Native morale remains at its original opening value for both units.

The original Confirm Odds Before Attacking preference is enabled. The first southeast attack input spots the Hive Scout. After that notice clears, the second attempts the encounter. The stock Scout opens the Security Chief forecast directly. The X Scout opens the Operations Director choice before movement or damage changes. Its default selection is Negative, Conventional Attack Only. The other branch moves focus with Down, then uses the original OK handling with Return.

| Original input | Painted attacker strength | Painted defender strength | Painted odds |
| --- | --- | --- | --- |
| Stock Scout Patrol | 1.50 | 0.87 | 12:7 |
| X Scout Infantry with conventional choice | 1.50 | 0.87 | 12:7 |
| X Scout Infantry with armed choice | 2.25 with `NERVE GAS +50%` | 0.87 | 18:7 |

The forecast spends three native movement units and keeps both actors at their original tiles and damage levels. All three branches accept the default **No. Call off the attack.** The resulting original Communications Officer prompt identifies Chairman Yang and offers switch to viewscreen, close channel, and leader profile. Both units retain their original positions, zero damage, and zero movement spent. The trace includes complete native players, units and bases, both tiles, faction relationship words, morale for the participants, selection, camera, treasuries, and mineral fields. Relationship words are recorded as raw game state. The scenario ends at the contact prompt and covers the attack forecast and call-off. Resolved combat, city casualties, sanctions, and later diplomacy are outside the observed scope.

Painted location records cover the Workshop and its ability picker, the odds preference, the map spotting cue and nearby HUD, each measured Operations Director choice and focus, the Security Chief choice controls and battle panels, and the contact prompt. Bounds are top-left viewport pixels with exclusive right and bottom edges. Reproduce with `compare.py record`, `state_trace/cases/design-workshop-nerve-gas.json`, the `state_trace/workshop_nerve_gas_original.py` adapter, and `--repeat 2 --jobs 1 --timeout 600`. Original game files, screenshots and logs remain in private artifacts. The repeat-verified observations are `state_trace/observations/smacx-gog-2.0-design-workshop-nerve-gas.json`.
