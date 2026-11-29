# Original Scout combat and virtual SFX output

Two branches begin the same original Alien Crossfire Gaian opening
with the [accepted Scout battle fixture](observations/smacx-gog-2.0-live-scout-combat.json).
It declares the opposing Scout at (20, 68) and seeds the original
encounter. Each fresh game disables Music and Voice through the
original Preferences. One keeps SFX on and the other disables it.

The original idle map produces silence in both branches. Declining the
first attack opens the original incoming call. The monitor captures
signal in that combined window with SFX enabled. Closing the call is
silent. The original reopens the odds, and the player chooses Proceed.
With SFX enabled, the monitor receives signal during confirmation and
the resulting combat and promotion window. All matching SFX-off
windows are silent. The samples characterize whole action intervals.
The original signals within an interval can include several effects.

The original measured states match the earlier game trace at each
combat checkpoint. The paired recording locates the spotting footer,
odds, choices, incoming call, promotion and first-battle milestone. The
defender stays in the native roster with damage 10 at the promotion.
The milestone is the first measured phase with it removed. The monitor
uses isolated 44.1 kHz stereo PCM and verifies one
original playback stream. Raw audio and screenshots stay private.

Use `compare.py record --repeat 2` with `dbus-run-session -- python3 -m
ui.scout_combat_audio_original`, a private artifacts directory, and the
[original capture dependencies](../state_trace/ai-opening-contract.md#capture).
PipeWire, PipeWire Pulse, WirePlumber, `pactl` and `pacat` must be present.

[Declared input](cases/scout-combat-audio.json) ·
[Original observations](observations/smacx-gog-2.0-scout-combat-audio.json)
