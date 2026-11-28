# Original Main audio control and virtual mixer output

Two fresh Alien Crossfire sessions run the original stock seeded Gaian
opening with a private PipeWire sound server. The observer registers one
virtual sink and monitor, verifies a separate test tone, then removes that
stream before launching the game. When enabled, the original is the sole playback stream. Turning Main off
disconnects it. The monitor still captures complete silent audio frames. The observer records actual 44.1 kHz stereo PCM from
the monitor. It classifies each sample only after receiving complete audio
frames for at least one second. Raw levels and audio stay private.

| Original action | Visible audio controls | Actual virtual output |
| --- | --- | --- |
| Original map | Preferences closed | Signal |
| Open Audio/Visual Preferences | Main, Voice, SFX and Music On | Signal |
| Click Main | All four Off | Silence |
| Click OK | Preferences closed | Silence |
| Reopen | All four Off | Silence |
| Click Main again | All four On | Signal |
| Click OK | Preferences closed | Signal |

The record stores the native and painted rectangle of each toggle and OK.
The Main control takes effect at the monitor before confirmation for both
changes. The same observed all-player game state holds throughout. The
run uses isolated audio services with hardware monitoring disabled. It
measures the virtual monitor's output and leaves physical audio devices,
individual source requests, mixer contributions, latency and other audio
controls for separate observation.

The repeated capture used PipeWire 1.4.10, WirePlumber 0.5.12,
PulseAudio client 17.0, and D-Bus 1.16.0. Game, Wine and OCR identities
appear in the observation metadata.

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture)
and `compare.py record`. The reference command starts with
`dbus-run-session -- python3 -m ui.original_main_audio` and uses a new
private `--artifacts` directory. PipeWire, PipeWire Pulse, WirePlumber,
`pactl` and `pacat` must be present. Two independent runs must agree.

[Declared input](cases/original-main-audio.json) ·
[Original observations](observations/smacx-gog-2.0-original-main-audio.json) ·
[Audio/Visual coordinates](audio-visual-locations.md)
