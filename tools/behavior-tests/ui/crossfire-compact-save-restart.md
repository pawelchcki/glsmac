# Original Alien Crossfire save and cold load at 800×600

Two independent original runs agree across seventeen checkpoints.
They start the same seven-player Gaian game, apply Show Base Names off,
and type a private filename in the original Save selector. The original
creates `saves/COLDTRACE.SAV`. The recorder guards the saved bytes
through the subsequent Load. Game files and screenshots stay private.
[Declared case](cases/crossfire-compact-save-restart.json) ·
[Original observations](observations/smacx-gog-2.0-crossfire-compact-save-restart.json)

The original Quit confirmation exits the game process. The recorder
starts the pinned executable again from the same private installation.
The cold title still reports Show Base Names off. Choosing Load Game
opens the original file selector with the newly written save selected.
The next original screen shows Citizen, Lady Deirdre of the Gaians and
MY2101. Confirming it restores the saved actors, bases and treasuries.

Show Base Names stays off on the loaded map. Both Gaia's Landing
captions remain hidden and the reopened original Map Preferences
checkbox is unchecked. In the separate restart case, a fresh Start Game
restores the setting. The recordings distinguish those two original
entry paths. Other save contents and restart preferences remain open.
[Original restart and fresh Start Game](crossfire-preferences-restart.md)

| Measured original element | Unscaled viewport bounds |
| --- | --- |
| Save filename field | `[250,294,550,314]` |
| Typed Save name | `[255,300,353,309]` |
| Cold title Load Game | `[557,339,665,351]` |
| Load selector frame | `[249,199,569,580]` |
| Selected Load row | `[256,278,561,294]` |
| Load filename field | `[259,524,559,544]` |
| Load summary difficulty | `[302,192,490,202]` |
| Load summary portrait | `[168,213,299,370]` |
| Load summary OK | `[174,383,397,403]` |

The Save selector title is clipped above its visible list. The trace
measures the visible rows and original OK and Cancel faces. Bounds
start at the viewport's top left and exclude the right and bottom edges. The
index records 252 viewport rectangles, sixty native logical rectangles and
fourteen actor points.

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture)
and private audio dependencies from the
[compact Audio/Visual trace](crossfire-audio-visual-viewport.md).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-compact-save-restart.json \
  --command 'python3 -m ui.crossfire_compact_save_restart_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-compact-cold-load' \
  --output /tmp/smac-compact-cold-load.json --timeout 600 --repeat 2 --jobs 1
python3 -m unittest discover -s tools/behavior-tests -p 'test_crossfire_compact_save_restart.py'
```
