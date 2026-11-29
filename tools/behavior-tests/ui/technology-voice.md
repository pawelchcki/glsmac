# Original Applied Physics breakthrough Voice output

Two branches use the original GOG Alien Crossfire directed-research
opening from the [Workshop research trace](design-workshop-research-auto-design.md).
The declared original Gaian faction data adds twelve research points per
base to reach the breakthrough in MY2105. The game performs the research,
grant, selected next goal, and Monuments transition through original turn
and dialog actions.

Both branches disable Music and SFX through original Audio/Visual
Preferences before starting research. One keeps Voice on and the other
disables it. The private virtual monitor is silent on the ready map in both
branches. The Voice-on branch measures signal during the Applied Physics
breakthrough and the transition to the next-goal dialog. At the measured
Monument and gallery windows it is silent. The Voice-off branch stays silent
throughout. Those windows establish Voice-gated output and its persistence
into the next-goal observation. They leave the exact start, finish,
playback request count, and physical audio output open.

The trace compares the original all-player world and painted elements
with the accepted research trace at each comparable action. It locates
the Audio/Visual tabs and sliders, the breakthrough headline and
controls, the next-goal picker, and the two Monument windows. The world
snapshots include all factions and native base and unit coordinates.

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture)
and `compare.py record --repeat 2` with `dbus-run-session -- python3 -m
ui.technology_voice_original`. PipeWire, PipeWire Pulse, WirePlumber, `pactl`
and `pacat` must be present. Each case calibrates an independent virtual
monitor before launching the original. It captures 44.1 kHz 16-bit stereo
PCM and verifies that the original is the only playback stream. Audio,
screenshots, and logs stay in the private artifacts directory.

[Declared input](cases/technology-voice.json) ·
[Original observations](observations/smacx-gog-2.0-technology-voice.json) ·
[Original individual audio controls](individual-audio.md)
