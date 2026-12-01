# Original Alien Crossfire Apply on an intrinsic Scout design at 800×600

Two fresh original Alien Crossfire sessions agree across nine checkpoints
on a physical 800×600 display. The route opens the original Workshop
and enters Trace Scout for the default draft. Its component recipe
still matches the intrinsic Scout Patrol. Clicking the original Apply
opens a measured Operations Director warning that intrinsic units such
as Scout Patrol cannot be renamed.

Clicking the original OK dismisses the warning. The native draft
changes from slot 64 with the entered name to intrinsic Scout Patrol
slot 2, with the same components and an empty custom name. The preview
shows Scout Patrol at 8 minerals. The recorder verifies the same installed
prototype table and original world at each checkpoint. Done returns to
the map.
[Defined case](cases/crossfire-workshop-duplicate-apply.json) ·
[Original observations](observations/smacx-gog-2.0-crossfire-workshop-duplicate-apply.json)

The original warning occupies `[140,202,660,399]`. Its portrait paints
at `[149,236,347,356]` and OK at `[152,369,646,389]`. The trace also
measures the title, body, name editor, typed caret and selected Scout
preview. These are unscaled viewport pixels with top-left origin and
exclusive right and bottom edges.
[Original compact rename and rollback](crossfire-workshop-rename.md)

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture),
including `SMAC_UI_WINDOWS_PYTHON_ROOT`.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-workshop-duplicate-apply.json \
  --command 'python3 -m ui.crossfire_workshop_duplicate_apply_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-compact-apply' \
  --output /tmp/smac-compact-apply.json --timeout 600 --repeat 2 --jobs 1
python3 -m unittest discover -s tools/behavior-tests -p 'test_crossfire_workshop_duplicate_apply.py'
```
