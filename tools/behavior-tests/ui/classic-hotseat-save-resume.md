# Classic protected Hotseat save and resume

Two fresh Wine 11.20 runs of classic `terran.exe` match the 19-checkpoint
setup prefix through Deirdre's first handoff and 27 new checkpoints.
The local game uses the original randomly generated Standard Planet,
Citizen difficulty, and the Gaians and Hive as human players.
[First-round reference](classic-hotseat-first-round.md),
[case](cases/classic-hotseat-save-resume.json),
[original evidence](observations/smac-gog-classic-hotseat-save-resume.json).

Deirdre enters a disposable password and confirms it in the game's
**Please Verify New Password** dialog. Both turns at MY2101 put their
Scout Patrols in Hold. Deirdre's next handoff at MY2102 asks for the
password and offers **Save and Exit**. The original Save selector
starts with a filename identifying Deirdre and MY2102. Cancel closes
the selector and restores the covered handoff without creating a save.
Reopening it and confirming **LOCAL.SAV** writes the file and exits the
original game process.

A fresh process uses **Multiplayer → Hotseat/Play-by-Email → Load
Multiplayer Game**. The original file picker highlights **LOCAL.SAV**.
The original load summary shows Deirdre, Citizen difficulty, and MY2102.
Confirming the summary restores the password prompt with the map and
campaign values hidden. Submitting a wrong password selects its masked
entry and leaves the covered handoff open. Replacing it with the correct
password reveals the Gaian turn. Enter then opens the covered Hive
handoff at MY2102, and OK reveals the Hive turn.

The recipient form restores at the same location after relaunch. The
visible central HUD frame beneath it changes from [266, 581, 759, 679]
before saving to [269, 584, 724, 676] after loading.

| Original element | Measured viewport bounds |
| --- | --- |
| New-password confirmation entry | [261, 321, 841, 340] |
| Protected recipient entry | [302, 441, 841, 460] |
| In-line selection after wrong password | [302, 440, 349, 460] |
| Handoff Save and Exit / OK | [181, 474, 508, 494] / [514, 474, 841, 494] |
| Save selector frame / filename | [354, 154, 670, 546] / [362, 476, 662, 496] |
| Load selector frame / selected file | [361, 160, 681, 541] / [368, 239, 673, 255] |
| Load summary frame | [195, 264, 828, 503] |

Both resumed Scouts still show Hold at MY2102. The recorder matches
each seat's visible tile labels from MY2101 to the resumed MY2102 map
within each run, and checks exact treasury and tile panel paint across
each initial Hold input. It keeps the map-dependent values, viewport
geometry, and save bytes and digest in private run artifacts. Public
evidence contains masked glyph geometry and a file-presence receipt
for the synthetic filename. The disposable password stays in the
private capture process.

Coordinates are unscaled 1024×768 viewport pixels with a top-left
origin and exclusive right and bottom edges. The trace exercises the
local protected save path and observes rendered state. Hidden faction
state, additional saves, email, and network sessions remain outside
this case.
[Recorder](classic_hotseat_save_resume_original.py),
[evidence tests](../test_classic_hotseat_save_resume.py).

## Re-record

Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the Windows helper directory and use
the [original capture dependencies](../state_trace/ai-opening-contract.md#capture).

```sh
PYTHONPATH=tools/behavior-tests python3 tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/ui/cases/classic-hotseat-save-resume.json \
  --command 'python3 tools/behavior-tests/ui/classic_hotseat_save_resume_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-classic-hotseat-resume-raw' \
  --output /tmp/smac-classic-hotseat-save-resume.json --timeout 570 --repeat 2 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_classic_hotseat_save_resume.py
```
