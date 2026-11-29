# Original Scout movement SFX volume

The original Alien Crossfire Scout moves southeast from (19, 67) to
(20, 68) in four independent branches of the same seed-one fixture.
Each branch applies Music Off and Voice Off while keeping the SFX switch
on, then reopens Preferences to isolate the volume change.
The comparison keeps the stock SFX slider at 95, or drags it down to
23 and closes with OK or Cancel, or drags it to zero and closes with OK.

The observer measures the original slider's native range from 0 to 127
and its native and painted thumb rectangles. Reopening Preferences reads
the same SFX value after either closing button. At value 23 the measured
Scout effect is 20–29 percent of the stock value's peak during the same
input. At zero the monitor is silent even with the SFX switch on. This
range describes the recorded effect amplitudes and leaves the relationship
between other slider values and individual sounds open.

Each branch uses a private isolated virtual sound monitor at 44.1 kHz
and verifies the movement, all players' original actors, the original map
matrix fingerprint before and after the move, and the other sliders'
unchanged locations and values. The same [original movement scenario](individual-audio.md)
supplies the world and tile readings used as a baseline. Raw audio stays
private. The recording reports a ten-percentage-point peak band to
preserve minor variation in the virtual output across independent launches.

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture)
and `compare.py record --repeat 2` with `dbus-run-session -- python3 -m
ui.sfx_gain_original`. PipeWire, PipeWire Pulse, WirePlumber, `pactl`,
`pacat` and `xdotool` must be present.

[Declared inputs](cases/sfx-gain.json) ·
[Original observations](observations/smacx-gog-2.0-sfx-gain.json)
