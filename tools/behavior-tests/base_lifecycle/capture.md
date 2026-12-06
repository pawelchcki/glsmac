# Base capture, plunder, facilities and technology

`base_lifecycle.capture.v1` measures 1,661 synthetic single-player captures in the pinned GOG Alien Crossfire 2.0 executable. Each case calls the original `steal_energy` helper at `0x50C4B0` for the pre-capture quote, then enters `capture_base` at `0x50C510` with target slot 0, captor faction 1 and the supplied probe flag. Cash, population, ownership, facility lists and project locations are read from game memory.

## Fixture and units

| Input | Meaning |
| --- | --- |
| `population`, `other_base_pops` | Population units at the target and at zero to two other defender bases. The defender's cached population total is their sum. |
| `defender_credits`, `captor_credits` | Initial energy-credit balances. Inputs include a defender debt of one credit, zero, rounding boundaries and the 999/1,000/1,001 HQ transfer boundary. |
| `market_reserve`, `market_deadline` | Defender's corner-market escrow in energy credits and absolute completion turn. The current turn is 50. |
| `facilities`, `rng_seed` | Sorted installed facility IDs 1–41 and initial unsigned 32-bit CRT seed. The image's RNG and facility mutators execute. |
| `visible`, `probe`, `recapture` | Target visible to the human observer, probe capture, or captor recorded as former owner. These settings are independent. |
| `objective`, `host_project`, `protected_home` | Objective configuration (ordinary, marked event, all bases or project bases), Human Genome Project present at the target, and the Assistant worm killer home-base state flag. |
| `shared_techs`, `defender_only_techs` | Counts of synthetic owned technologies. Shared IDs start at 0. Defender-only IDs follow the shared group on decision cases. Acquisition cases use either zero eligible technologies or one at ID 77. All defined technologies have two unconditional prerequisites. The captor's initial ranking is twice the shared count. |
| `spoils_of_war`, `faction_techsteal`, `follow_acquisition` | Game-rule and captor faction switches for capture technology theft, plus the choice of observation endpoint. |

The target starts at doubled map coordinates (6, 4), owned by faction 2. Its assimilation and nerve-staple counters start at 9 and 3 turns. The other defender locations are (2, 2) and (10, 4). An eight-population captor base at (12, 2) holds its own HQ and the Merchant Exchange. All bases have a Stockpile Energy queue item. The flat map measures 16 by 8 in doubled coordinates with empty unit rosters. Base tiles use synthetic region 1. Faction 3 is the single human observer. Stock terrain generation, faction free-facility bonuses and buildable facility definitions are outside this fixture.

## Observable boundaries

| Observable | What the record contains |
| --- | --- |
| Energy | Separate pre-capture quote, both resulting credit balances, defender escrow and deadline. HQ relocation and market cancellation can change the balances independently of the quote. |
| Population and facilities | Every remaining base in native slot order with location, owner, former owner, population, assimilation and nerve-staple turns, and installed facility IDs. Both faction base counts are read independently. |
| Projects | Human Genome and Merchant Exchange host slots. An unbuilt project starts at −1. A recorded −2 identifies a destroyed project. Slots of surviving bases can move when the base array compacts. |
| Research | Captor accumulated research in lab points, starting at 13. Ordinary research-credit cases stop at `0x50DA86`, immediately after the capture technology block. |
| Picker request | In the decision matrix, theft cases stop at the entrance to `tech_selection` (`0x5BEB70`) and record its actual captor, mode and source arguments. An absent request is JSON null. |
| Acquisition | A further 72 cases execute the original AI selector and `tech_achieved` (`0x5BB000`). They record the selected integer passed to that function and read the owner mask and source byte of technology 77. Positive cases stop at `0x5BB47C`, just after the ownership write. No-eligible cases reach the capture continuation at `0x50DA86`. |

For example, the visible population-one military case removes the target from the roster, changes its Human Genome Project slot to −2 and moves the distant Merchant Exchange from slot 3 to 2. Toggling visibility leaves a captured base of population one at the target and keeps the distant project at slot 3. At a last HQ with 1,000 credits, reserve 7 and completion turn 51, the recorded quote is 800 and the captor ends at 826 from an initial 23. With completion due this turn, the captor ends at 823. These observations refer to `population-1-none-11000`, `population-1-none-10000`, `hq-1000-last-7-51` and `hq-1000-last-7-50`.

With one eligible technology, the acquisition record shows ID 77, its owner mask changing from 4 to 6, and source faction 2. With no eligible technology, the game passes sentinel 9999 to the acquisition routine and the owner mask remains zero. For these cases the trace includes actual ownership filtering, choice and award dispatch. Choice among competing technologies, human dialog interaction, a second Universal Translator selection, later technology side effects, faction elimination or restart, and manual obliteration orders remain open.

## Runtime environment

The fixture supplies CRT thread storage and a Windows exception chain for the original temporary dialog objects. It uses an empty synthetic language table. Headless boundaries suppress only presentation and timer work: map and tile redraws, the base-window removal notification, text notifications, popup startup, insertion of a display row and UI timer flushing. The technology chooser and acquisition routine execute in the original image, as do the original capture economics, visibility and objective checks, facility mutation, random draws, base deletion, project slot updates and territory maintenance. Every case restores a fresh CPU and writable-memory snapshot, including the extended temporary stack.

The case generator and recording command are listed in the [suite index](README.md). The [asset-free tests](../test_base_lifecycle_capture_original.py) check provenance, input validation, roster identities, named boundary witnesses and measured technology decisions.
