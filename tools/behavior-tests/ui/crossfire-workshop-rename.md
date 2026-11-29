# Original Alien Crossfire Workshop rename at 800×600

The pinned original starts on a physical 800×600 display in the seeded
seven-player Gaian opening. Two independent runs repeat twelve checkpoints.
The original Rename control opens the same name editor twice. Typing
replaces its selected Scout Infantry value with Trace Scout. The first
Cancel leaves the native draft name empty. The later OK stores Trace
Scout in the draft and keeps the original quote at 8 minerals. Canceling
Workshop and reopening restores the default draft. The original world
and installed prototype records are observed throughout.
[Declared case](cases/crossfire-workshop-rename.json) ·
[Original observations](observations/smacx-gog-2.0-crossfire-workshop-rename.json)

| Element | Original viewport bounds |
| --- | --- |
| Name dialog | `[167,249,633,353]` |
| Name field | `[177,286,621,315]` |
| Selected default | `[226,290,309,307]` |
| Typed name glyphs | `[226,293,297,304]` |
| Visible insertion caret | `[298,290,299,307]` |
| OK | `[179,323,397,343]` |
| Cancel | `[401,323,619,343]` |

The recorder waits for the visible caret in the two edited checkpoints
and reports its location in the unscaled original viewport. The field
selection is separately measured. Creation of a permanent renamed design,
caret blink timing and persistent saves remain open.
[Original compact Workshop layout](crossfire-workshop-viewport.md)

## Re-record

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture),
including `SMAC_UI_WINDOWS_PYTHON_ROOT`.

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/crossfire-workshop-rename.json \
  --command 'python3 -m ui.crossfire_workshop_rename_original --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-compact-rename' \
  --output /tmp/smac-compact-rename.json --timeout 600 --repeat 2 --jobs 1
python3 -m unittest discover -s tools/behavior-tests -p 'test_crossfire_workshop_rename.py'
```
