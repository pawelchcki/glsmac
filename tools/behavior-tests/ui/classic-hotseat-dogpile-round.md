# Classic Dogpile objectives and first local round

The original capture first repeats all 21 checkpoints of the
[Dogpile setup](classic-hotseat-dogpile.md). The original equals key opens
the objective review for the active seat. It shows deadline MY2300 and
eleven controlled objective bases for the Hive. The same review shows zero
for the Spartans. The title, objective, count and OK control each have
measured locations.

The Hive's Turn Complete control opens an Operations Director warning
while units can still move. Clicking OK with Cancel selected keeps the
original MY2251 map, 449 energy, Probe Team and measured base captions.
On reopening the warning, selecting Yes and clicking OK covers the map
and passes control to Santiago. The handoff paints Mission Year 0.
Opening it reveals the actual Spartan MY2251 map with 486 energy and the
Speeder guide. Opening the objective review also dismisses the guide.

The original Spartan view selects a Trained Chaos Speeder, home
Assassin's Redoubt, at (8, 48). The Spartan Turn Complete warning also
defaults to Cancel. Confirming Yes then opens the next covered Hive
handoff, now displaying MY2252. Opening it shows the original incoming
Believer call with a displayed channel number. The original Hive map beneath the modal has
449 energy and selects ECM Plasma Garrison at (3, 39), with Hold showing.
The case ends with the call still open.

The record uses half-open top-left viewport pixels at 1024×768 and
separate original staggered map tiles read from the selected unit panel.
It measures the warning rows and focus changes, covered password panes,
visible controls, selected unit fields, the Speeder tutorial, and all
three incoming choices. Early original captures displayed channels 2, 7
and 10. On channel 10 the last word wrapped, making the message frame 20
pixels taller. Each replay reads the displayed channel and measures the
full message layout in its private trace. The repeatable public trace
measures the fixed part of the invitation and top border. Native positions and state for actors outside
the observed classic viewport, and the outcome of responding to the
incoming call, remain unobserved in this case.

[Declared case](cases/classic-hotseat-dogpile-round.json) ·
[Original observations](observations/smac-gog-classic-hotseat-dogpile-round.json) ·
[Recorder](classic_hotseat_dogpile_round_original.py) ·
[Evidence tests](../test_classic_hotseat_dogpile_round.py)

## Repeat the capture

Use the original dependencies from the [setup case](classic-hotseat-dogpile.md).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-hotseat-dogpile-round.json \
  --command 'python3 tools/behavior-tests/ui/classic_hotseat_dogpile_round_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-dogpile-round-raw' \
  --output /tmp/smac-gog-classic-hotseat-dogpile-round.json --timeout 600 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_hotseat_dogpile_round.py
```
