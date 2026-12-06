# Planet Buster interception, blast, crater and atrocity

The contract has 3,460 two-run observations from GOG Alien Crossfire 2.0. Each input names a stage. The first stage calls a complete function. The others enter explicit stages of `planet_busting`. These boundaries allow each case to control the tested state without initializing the Windows renderer.

| Stage | Cases | Entry and observed result |
| --- | ---: | --- |
| Interception | 2,304 | Full `shoot` call at `0x00500560`. Return value, ordered defense attempts, original random remainder at each roll, final CRT seed, total pods and pods used. |
| Blast | 844 | `planet_busting` reads the vehicle design and the original range table. Its post-impact loop supplies the ordered coordinates queried, victim slots and the first dispatched removal, or reaches the end of the sweep. |
| Crater | 167 | Original impact loop and terrain routines through the return of the final altitude-lowering call, with all tile changes. [Terrain fixture and checkpoints](crater-contract.md) |
| Atrocity | 145 | Original victim-selection and dispatch blocks yield the argument pair passed to `major_atrocity`. For an identified victim, a second original call records the two-party diplomacy consequences. |

## Interception

Faction 1 attacks, faction 2 supplies the orbital defense check and faction 7 is the uninvolved local player. The fixture uses computer control for both combatants. The defender always has a distant base for the original report formatter. The optional second base holds Flechette Defense and can belong to the attacker, defender or a third faction. Coordinates range from the target to a distant tile and across the horizontal seam of a 16×16 staggered map. Paired flat and cylindrical cases share physical base locations. All other bases and defenses are absent. One initialized thread supplies Win32 TLS and last-error services to the original CRT. Each case starts with its declared seed.

In `interception-0327`, one available pod and a defender-owned Flechette system at the target led to three ordered events. The orbital roll had remainder 41, the Flechette roll had remainder 67, and the computer sacrificed its pod. The original returned 1 and both pod counters finished at zero. Human sacrifice prompts, network responses and rendered notifications are outside this fixture.

## Blast and attribution

The launch-side design and the populated impact tile are independent frame fixtures. The scan starts after the missile has been consumed and the explosion has been presented. It receives the range selected by the original instructions from plan and reactor. Level 1–4 busters and conventional-plan control cases use the original neighborhood tables. The map contains either no occupant or one base or unit. The displacement wraps on placement, so an opposite-edge object stays there in both the flat and the cylindrical case. The **search position count** is the number read from the range table. The **visited coordinates** are the in-bounds positions the original reached before the declared stop, in execution order. At (8,8), the original requests 9, 25, 49 and 81 positions across the four reactors. At reactor 4 it visits 79 distinct tiles. On the cylinder it visits (0,8) twice, for 80 visits. A populated run stops before executing the first dispatched `base_kill` or `stack_kill`. It captures the victim already written by the caller. It does not measure city removal or later fallout in that run.

The atrocity family supplies the caller's two retained victim slots separately. The game selects the recipient and prepares the call. With a recorded base-owner slot of 2 and a unit-owner slot of 3 the recipient is 2. With both slots empty the dispatch is [1, −1] and the trace ends there. Other pairs enter the existing two-party major-atrocity reference with the dispatched actor and victim, zero initial sanctions, zero gifts and blemishes, the selected prior major count, difficulty and repeal setting. This uses the same bounded alien-actor diplomacy fixture as the [two-party atrocity contract](../diplomacy_probe/README.md).

The crater, blast, interception and diplomacy families are independent experiments. A single continuous missile launch through every animation, every populated tile's deletion, climate regeneration and the end of the turn remains outside this recording.
