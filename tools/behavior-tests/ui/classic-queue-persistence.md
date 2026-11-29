# Classic production queue templates in saved games

Two fresh original classic `terran.exe` runs under Wine 11.20 match
all 45 checkpoints. Each saves the stock Gaia’s Landing at MY2101 to
`TRCQT.SAV` with Formers in production and an empty waiting queue.
The player then adds Scout Patrol and Colony Pod and names slot 1
**Twin Queue**. The original **Delete All Items** command clears that
city’s waiting orders. A second native save, `TRCQZ.SAV`, records the
city with the waiting queue empty again.
[Queue template controls](classic-queue-template.md),
[declared input](cases/classic-queue-persistence.json),
[original observations](observations/smac-gog-classic-queue-persistence.json).

Loading `TRCQT.SAV` in the same original game process restores the
empty city queue, the active Governor, and the stock **Template 1**
slot. The player then confirms Quit, waits for that process to exit,
and launches the pinned original executable in the same private
profile. The main-menu Load Game picker opens `TRCQZ.SAV`. Gaia’s
Landing still has an empty waiting queue, and slot 1 now reads
**Twin Queue**. Selecting it restores Scout Patrol followed by Colony
Pod. The current project remains Formers, and the year remains MY2101.

The later native save contains the typed name `Twin Queue`. The
earlier file lacks that name. Both files are written by the original
Save Game control, and the recorder checks each file’s original hash
through both loads and restart. A new process ID confirms the relaunch.
The save files stay in the isolated game runtime. The private capture
retains their hashes, process details and raw frames. The public
package contains the measured UI and verified persistence checks.
[Classic original landing](classic-landing-locations.md).

| Original element | Measured viewport bounds |
| --- | --- |
| In-game filename field / OK | [362, 476, 662, 496] / [364, 502, 510, 522] |
| Earlier selected file in in-game Load | [359, 230, 664, 246] |
| Delete All Items confirmation No / Yes | [182, 377, 839, 397] / [182, 399, 839, 419] |
| Stock / named template list | [183, 606, 280, 766] / [183, 606, 284, 766] |
| Quit Yes / OK | [183, 442, 838, 462] / [183, 472, 838, 492] |
| Main-menu Load Game | [684, 494, 971, 528] |
| Later selected file in main-menu Load | [368, 261, 673, 277] |
| In-game load summary OK / post-restart summary OK | [206, 459, 508, 479] / [206, 468, 508, 488] |

The view uses 1024×768 viewport pixels with half-open bounds and a
top-left origin. The trace covers one local city and a single named
slot. Other slots’ stored contents, later turns and other original
editions remain open.
[Original recorder](classic_queue_persistence_original.py),
[evidence tests](../test_classic_queue_persistence.py).

## Repeat the capture

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and
use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-queue-persistence.json \
  --command 'python3 tools/behavior-tests/ui/classic_queue_persistence_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-queue-persistence-raw' \
  --output /tmp/smac-gog-classic-queue-persistence.json --timeout 600 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_queue_persistence.py
```
