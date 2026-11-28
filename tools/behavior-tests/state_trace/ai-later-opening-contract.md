# Original AI opening through MY2109

This case follows the stock seven-faction Gaians/Citizen start on the
synthetic 40×80 flat-arid map through eight original rounds.
It uses the same original setup and CRT/game seed 1 as the
[earlier AI opening](ai-opening-contract.md). Before each advance the
recorder sends Hold to every ready human unit, then uses the original
Turn Complete control. The observer uses the opening driver's existing
research and communications prompt handling. Two independent GOG
Alien Crossfire 2.0 runs under Wine 11.20 agree at nine checkpoints,
from the first city in MY2101 through MY2109.

The recorder observes all seven factions, every unit and every base at the
stable human-phase boundary each year. Units retain native staggered x/y,
order, movement spent in thirds of a movement point, damage and the
independently read home base. Bases retain the original project ID and
name, stored minerals, population, citizen counts and worked-tile mask.
Each faction retains its research target, accumulated lab points and
owned technology IDs. The shared fields at the first three year
endpoints agree with the earlier opening capture.

## Movement and research

Every original computer starting unit changes tile at each year
boundary. The held Gaian Scout stays at (19, 67). The later sequence
includes the Spartan Scout Rover crossing the horizontal seam from
(39, 19) to (1, 19) in MY2105. It reaches (9, 19) in MY2109.
The University starting Scout reaches (21, 7) and the Morgan starting
Scout reaches (6, 52) at that boundary. The seven base identities
and positions stay fixed.

The University begins accumulating toward technology 32 at MY2103.
Its accumulated lab points progress through 2, 4, 7 and 9. At MY2107
its owned technologies include 32, accumulated labs are 0 and the next
target is 0. Morgan accumulates toward technology 45 through 1, 3, 5,
7 and 9 lab points. At MY2108 Morgan owns 45, accumulated labs are 0 and
the next target is 0. The table records the native values at the
observed year boundaries.

| Faction | Checkpoint before acquisition | First checkpoint with the technology |
| --- | --- | --- |
| University | MY2106, target 32, 9 labs, owns 2 and 3 | MY2107, target 0, 0 labs, owns 2, 3 and 32 |
| Morgan | MY2107, target 45, 9 labs, owns 1 | MY2108, target 0, 0 labs, owns 1 and 45 |

## Natural unit production

The initial seven units keep their tracked identities. The original adds
one new unit record at each of the last two checkpoints. For each added
unit the recorder independently reads the native unit's home base and
checks that its owner, the preceding home-base project ID and the drop
in home mineral stock agree with the production transition.

| First observed | Unit and home | Preceding home project and stock | Following home project and stock |
| --- | --- | --- | --- |
| MY2108 | Gaian Formers at (19, 67), home Gaia's Landing | Formers, 15 minerals | Colony Pod, 0 minerals |
| MY2109 | Morgan Synthmetal Sentinels at (37, 53), home the original Morgan base at that tile | Synthmetal Sentinels, 19 minerals | Colony Pod, 0 minerals |

The Formers starts its first observed human phase on order code 0. The
normal Hold input before the next advance changes its observed code to 2.
The Morgan unit first appears on order code 2 with 3 movement thirds spent.
The identity tracker covers additive unit production through MY2109.
Production timing, AI decision calls, intervening moves, unit removal,
colonization, alternate rosters and maps, and later rounds remain open.

[Cases](cases/ai-later-opening-turns.json) ·
[Original observations](observations/smacx-gog-2.0-ai-later-opening-turns.json)

## Re-record

Use the original installation, Wine/Xvfb, Pillow, English Tesseract data
and Windows Python helper from the [opening profile](reference-profile-contract.md).
Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory.

```sh
python3 tools/behavior-tests/state_trace/run.py record \
  --cases tools/behavior-tests/state_trace/cases/ai-later-opening-turns.json \
  --reference-command 'python3 tools/behavior-tests/state_trace/ai_later_opening_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-ai-later-opening-raw' \
  --output /tmp/smac-ai-later-opening.json --timeout 300
python3 -m unittest discover -s tools/behavior-tests -p test_ai_later_opening_reference.py
```
