# Classic Dogpile local multiplayer scenario

The capture repeats the original [Hotseat opening](classic-hotseat-first-round.md)
through its transport and main menu. **Multiplayer Scenario** opens the
original Load picker. The installed stock `MP--2 PlayerA/Dogpile.sc` opens
the original difficulty menu. Selecting Citizen exposes Human Hive,
Spartan Federation and The Lord’s Believers in the scenario chooser.

**Other** opens seven original customization fields. Drafting `TRACE`
changes the name field. The trace measures the fixed name glyphs and both
paint phases of the insertion caret. **Restore Defaults** restores Santiago and hides
the faction profile. Cancel returns to the roster and its original profile.
The case accepts Santiago before Yang. The original participant list
ultimately displays Yang before Santiago.

After the Dogpile briefing, the covered Hive handoff displays **Mission
Year 0**. **OK** opens the original game in **Mission Year 2251** with 449
energy. The Spartan Vendetta notice and the Probe Team tutorial appear at
the same time. Acknowledging the notice keeps the tutorial visible. Its
Close button reveals the Probe Team, its Discipline Tubes home, two
moves and tile `(20,42)`.

The trace measures the scenario file selector and its selected filename,
the original participant and identity controls, both overlays, the
tutorial pointer, and nine legible visible map labels. Rectangles are
half-open 1024×768 viewport pixels. The shipped scenario, briefing prose
and screenshots stay in the capture environment. The case ends during the
first Hive turn.

[Declared case](cases/classic-hotseat-dogpile.json) ·
[Original observations](observations/smac-gog-classic-hotseat-dogpile.json) ·
[Recorder](classic_hotseat_dogpile_original.py) ·
[Evidence tests](../test_classic_hotseat_dogpile.py)

## Repeat the capture

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and use
the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-hotseat-dogpile.json \
  --command 'python3 tools/behavior-tests/ui/classic_hotseat_dogpile_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-dogpile-raw' \
  --output /tmp/smac-gog-classic-hotseat-dogpile.json --timeout 560 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_hotseat_dogpile.py
```
