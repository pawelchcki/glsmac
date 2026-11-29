# Original movement sound and individual audio controls

The original Alien Crossfire runs the seed-one Gaian opening on the declared
arid map. Both branches use the same Scout Patrol and the original southeast
input, from native tile (19,67) to (20,68). Both first disable Music and Voice
through Audio/Visual Preferences. One moves with SFX on, then disables it.
The other disables SFX before moving. Both then enable Music alone while the
panel is still open.

The stationary map is silent in both branches. The same Scout move yields a
short signal with SFX enabled and silence with SFX disabled. After the last
individual setting is switched off, the already opened panel still paints
Main On. Applying and reopening paints Main Off. Switching Music on alone
paints Main On and produces sustained output with the panel open. That output
continues after OK.

Every open checkpoint records the native Preferences window, tab and button
bounds, painted controls and checkbox rows, and native and painted slider
geometry. The two native world states include all seven factions, bases and
units, along with the map tile coordinate and record for every changed tile.
The observer reads all 1,600 native tiles and records both full coordinate
matrix digests. World state is checked across Preferences interactions.

Each independent session uses one isolated PipeWire sink and its monitor,
with hardware discovery disabled. A separate preflight verifies the monitor
and removes its test tone stream before launching the original. The capture
binds the sole remaining playback stream to the original and samples 44.1 kHz
16-bit stereo output. The Scout input occurs within the monitored window.
Silence requires complete zero-valued frames. A short signal requires at least
1,024 samples above the monitor's noise floor, fewer than one fifth of the
capture, and peak amplitude at least 128. A sustained signal requires a
qualifying peak and at least half of the captured samples above that floor.
These classes describe this monitor capture. PCM and session logs stay
private. Voice playback, latency, and physical output are unmeasured.

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture)
and `compare.py record` with `--repeat 2`. The command starts with
`dbus-run-session -- python3 -m ui.individual_audio_original` and writes to a
private `--artifacts` directory. PipeWire, PipeWire Pulse, WirePlumber,
`pactl` and `pacat` must be present.

[Declared inputs](cases/individual-audio.json) ·
[Original observations](observations/smacx-gog-2.0-individual-audio.json) ·
[Main audio output](original-main-audio.md) ·
[Audio/Visual coordinates](audio-visual-locations.md)
