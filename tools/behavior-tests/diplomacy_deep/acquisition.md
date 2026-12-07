# Technology acquisition, research and starting grants

`technology.acquisition_and_research.v1` measures 1,413 synthetic fixtures in the GOG Alien Crossfire 2.0 executable. The recorder ran each input twice with restored writable memory, stack, CPU and RNG state. Each input names one operation.

| Operation | Cases | Original execution | Endpoint |
| --- | ---: | --- | --- |
| `grant` | 583 | `tech_achieved` at `0x5BB000`, including recursive technology grants and `tech_effects` on applicable paths | Return to caller |
| `research` | 320 | `tech_research` at `0x5BE940`, including original cost, advance, acquisition and bonus selection calls where reached | Return to caller |
| `pick` | 414 | Four category weight accessors, then `tech_pick` at `0x5BEB70` with blind research enabled | Selected technology ID returned to caller |
| `setup` | 96 | Original `setup_player` technology-grant block at `0x5B298F`, including original acquisition calls | Immediately before `0x5B2A15` after the grants or `0x5B2AE8` when ordinary later-turn setup skips them |

## Grant

The recipient is a computer faction in slot 1–7. `tech` selects a row in 0–88 and `flags` supplies the row's native rule bits. These synthetic combinations allow the same effect to be tested on different rows. `owners` is the prior byte mask, with bit N representing faction N. The source argument ranges from the original special values −2, −1 and 0 to a positive faction slot. All seven starting research targets are the granted technology when `researching` is true, or the next row modulo 89 otherwise. The per-faction source fields start at 255 so an actual write can be distinguished from an untouched field.

`project_owner` selects the faction owning base zero with the Planetary Datalinks. Zero means the project is unbuilt. `share_owner` identifies the faction with the integer `share_threshold`. Zero disables its sharing ability. The optional expansion contact restriction on this faction ability is clear. The cases cross all 128 playable-faction ownership masks for Secrets of the Human Brain with and without the project. Separate cases vary the faction-share threshold from one through seven, both with the project and with it unbuilt. The acquisition matrix also covers turn zero and turn 20, expansion rows, positive-source transfers and Transcendent Thought.

Output includes the final owner mask and arrays for faction slots 1 through 7 in order. `sources` contains raw unsigned source bytes. `targets` contains technology IDs with −1 for no target. `achieved_counts`, `rankings`, `transcendent_counts` and `player_flags` expose the corresponding faction state after the call. `commerce` and `fungus` are integer faction bonuses, with fungus columns in nutrient, mineral, energy order. These counters and bonuses start at zero.

For example, slot 1 receiving technology 48 with slot 2 already an owner leaves the owner mask at 6. With slots 2 and 3 already owners, the same grant to slot 1 also grants the technology to the Datalinks faction in slot 7, leaving mask 142 and clearing that faction's research target. A separate case places the project in slot 5 and a four-owner sharing ability in slot 7. Both additional grants occur and the final mask is 174.

## Research

An AI faction researches row 48, Secrets of the Human Brain, with the supplied accumulated lab points and cached cost in lab points. The `secrets` switch controls the row's first-discovery flag. `credit` is the signed argument to the research call. The matrix crosses −1, zero, thresholds just below/at/above 20, and excess credit with existing labs from zero through 21. Row 31 is the sole additional enabled row and requires row 48. Other owners, when present, are encoded by the starting mask for row 48.

The fixture uses turn 20, difficulty 3, a 100% discovery rate, 100% faction research cost and a map area square-root field of 56. Network upkeep state 1 suppresses the final new-target prompt. `defer` additionally enables multiplayer, exercising its pending-advance branch without a network session.

The result includes final owner masks in row order [48, 31], the current target, cached cost, labs, faction flags, acquired count and saved advances. With an empty stock, a 20-lab cost and credit of 20, the first Secrets discovery awards both rows. An existing foreign owner leaves only row 48 acquired by the researcher. Excess credit of 100 on a 21-lab stock leaves zero labs in the immediate-discovery fixture. Deferred completion increments saved advances while preserving ownership for the later network action.

## Blind research selection

The available technology table contains an owned root row 1 and four candidates, IDs 10, 20, 30 and 40, each requiring the root. The remaining rows are disabled. `known` is a four-bit mask selecting which candidate rows the actor already owns. Candidate rows carry synthetic rule weights. Each row emphasizes one priority with weight 8 while the others have weight 1. `rotation` shifts these emphases among the rows. The four-bit faction `priorities` field uses growth, technology, wealth and power in low-to-high bit order. Inputs cover all 16 combinations. The prototype colony-pod priority override is disabled.

The original readers `tech_colonize`, `tech_tech`, `tech_infra` and `tech_mil` at `0x5BDDF0`, `0x5BDD90`, `0x5BDDC0` and `0x5BDD70` supply the four output weights for each candidate in the same order. `tech_pick(faction, 0, -1, NULL)` then executes with the blind rule set, turn 20 and a non-viewing actor. `human` selects the actor's human-control bit. The game RNG and CRT RNG both start at `seed`. Outputs retain the actual selected ID, signed −1 when none is available, and both final unsigned RNG state words. These cases cover the blind choice using the supplied priorities. The interactive preference dialog, manual directed-research menus and the stock technology tree remain outside this fixture.

## Starting technologies

The ordinary setup block receives a faction slot, definition offset, turn and an ordinary setup argument of zero. It checks expansion mode and the faction's alien trait. The definition has either zero bonuses or one configured technology bonus for row 7. Rows 7, 78 (Progenitor Psych) and 79 (Field Modulation) start with the supplied common owner mask. The endpoint records their final masks in that order, the acquired count and the endpoint reached. The turn-zero cases cover both present and pre-owned technologies. Turn one exercises the ordinary later-turn skip. Subsequent multiplayer grants, starting budgets, units and site initialization occur outside this block.

## Runtime boundaries

The shared PE loader verifies SHA-256 `01901cbf7196b0c5d0df9540a029520f5df8fd9a6b343deef8b5663872805fcf` before importing optional dependencies. The baseline uses the existing reference runner's extended stack, Win32 exception registration and CRT thread-storage fixture. Timer flushing and the first-discovery message are headless presentation boundaries with unused return values. The technology rules, random-number updates, ownership writes and recursive grants execute in the original image. The recording measures the listed gameplay state. It supplies no evidence about popup contents, audio, live multiplayer messaging or implementation agreement.
