# Orbital intake and specialist decisions

Classic and Alien Crossfire produce identical complete outputs for 1,004 orbital fixtures and 2,036 specialist fixtures. Both record the same synthetic rules and citizen table. The remaining 672 Alien Crossfire orbital inputs place Cloudbase Academy at the selected base, another base of its owner or a rival base. That project has no Classic host slot. [Orbital inputs and units](../base_lifecycle/satellites.md) · [Citizen definitions and fixtures](../base_lifecycle/specialists.md)

## Orbital intake

Ten bases occupy a flat 32 × 16 map without vehicles. The selected owner, base slot, population, four orbital inventories, Aerospace Complex and Space Elevator host vary independently across the suite. A second faction has a distinguishable inventory. Each restored fixture starts the four intake rows at different negative values. The probe enters Classic base yield at `0x4fd650`, including its map scan, and reads those rows at `0x4fd7bd`, before tile production. Units are whole nutrients, minerals, energy and the fourth intake counter.

At population seven with inventories 5/7/9, a Space Elevator in another base of the same faction gives 5/7/7. Moving it to a rival gives 3/4/5. Building an Aerospace Complex at the selected base restores 5/7/7. All seven owners reproduce this sequence. A defense-only inventory leaves every intake row at zero. Construction, launch and interception fall outside this interval.

## Specialist decisions

A human faction owns a single HQ. Initial income, convoys and commerce are zero. The seven synthetic profession definitions use the same prerequisites, retirement technologies and economy/psych/labs points as the expansion contract. Fixtures vary known technology, city size, minimum size, difficulty, social TALENT, selected job and the number of specialists, including up to 48 beyond the 16 packed slots.

The probe calls Classic's default-role selector at `0x4f98e0` and enters the chooser gate at `0x40e858` once for each role. The return from the selector and the seven actual branch destinations supply the default and offered roles. The full energy call at `0x500880` updates saved assignments and invokes mood accounting. A read-only hook samples income at `0x500e51`. The probe reads all five mood rows, final talent/drone/superdrone counts and the subsequent Golden Age decision at `0x50ac50`. Income uses whole points and mood uses citizen counts.

With Fusion Power at population five, a new assignment offers Doctor and Engineer. Editing a saved Technician also offers Technician. The energy update converts the saved Technician to Engineer and posts three economy and two labs. In `packed.64.31`, 64 specialists produce 133 economy, 118 psych and 246 labs. These cases stop before rendering the chooser or issuing Golden Age notifications. [Classic adapter](orbital.py) · [Asset-free tests](../test_classic_smac_ub_orbital_original.py)
