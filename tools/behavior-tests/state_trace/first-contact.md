# Original Gaian Scout first contact with the Hive

One legal Gaian Scout step discovers the Hive and opens an original incoming
call. Both directed contact fields stay clear while the Communications Officer
waits for a choice. Confirming Close the Channel gives both factions contact
and Truce. The first Commlink opening now lists Yang and `TRUCE`. Seven
checkpoints match across two fresh GOG Alien Crossfire 2.0 runs under Wine 11.20.
[Case](cases/first-contact.json),
[original observations](observations/smacx-gog-2.0-first-contact.json).

## Declared encounter

The case starts on the seeded Gaians/Citizen 40×80 flat-arid map in MY 2101.
The only prepared actor is the original Hive Scout. The fixture moves it from
The Hive `(1, 3)` to the initially empty, fogged land tile `(19, 71)` and
updates the linked native occupancy records. The tile and Scout visibility
bits stay clear for the Gaians until the move. Input leaves both directed
contact fields at zero. The original Gaian Scout starts ready at `(19, 67)`.
One `KP_Down` input moves it to the empty tile `(19, 69)` and spends three
movement thirds. The Hive Scout remains at `(19, 71)` during the encounter.

| Checkpoint | Gaian → Hive | Hive → Gaian | Original UI |
| --- | --- | --- | --- |
| Natural start | `0` | `0` | Map |
| Hidden Scout prepared | `0` | `0` | Map |
| Scout step | `0` | `0` | Communications Officer, Channel 10, first choice selected |
| Down | `0` | `0` | Close the Channel selected |
| Return | `0xC801000C` | `0xC801000C` | Session closed and map visible |
| Click Commlink | `0xC801000C` | `0xC801000C` | Yang, Truce |
| Click Commlink again | `0xC801000C` | `0xC801000C` | List closed and map visible |

The original updates the Gaian last-spoke counter for the Hive from `−1` to 1
when the notice opens. The seven factions, bases and units are accounted for
at every checkpoint. Each faction's eight directed status slots, agenda,
friction, last-spoke records, counters, patience and energy are checked.
All other relationship fields and all bases and research records stay stable.
The gameplay remains in MY 2101.

## Native chronology and visible positions

The private hardware observer captures the original encounter at the Gaian
Scout's new tile, then the communication call with the same two faction slots.
The 19 ordered events include these two entries and 17 writes to the directed
words. Each word first changes to `0x10004`, then `0x8801000C`, and finally
`0xC801000C`. The final value contains Commlink (`0x8`) and Truce (`0x4`). Remaining bits are
preserved as raw original status. No fixture input writes the status words.
[Recorder](first_contact_original.py), [hardware observer](first_contact_win.py).

Painted bounds use the original 1024×768 viewport, with a top-left origin and
exclusive right and bottom edges. The Communications Officer caption spans
`[413, 223, 609, 233]`. The three options occupy `[183, 414, 838, 434]`,
`[183, 436, 838, 456]` and `[183, 458, 838, 478]`. The record measures the panel
portrait, message and OK button, and checks the selected row from the original
highlight. Yang's Commlink glyphs span `[897, 369, 932, 378]` and the Truce
glyphs span `[980, 369, 1015, 376]`. The original window registry independently
confirms whether the list is visible and reports `[886, 357, 1024, 513]` for its
native rectangle. Screenshots and runtime files remain
private. [Evidence tests](../test_first_contact_reference.py).

The case covers one human Scout spotting one rival and closing the first call.
The [known-contact negotiation](hive-commlink-negotiation.md) covers later
choices after a separately staged Commlink. Opponent-initiated discovery,
other factions and other first-contact replies remain open.

## Re-record

Use the original capture dependencies and set `SMAC_UI_WINDOWS_PYTHON_ROOT`
to the Windows helper directory. [Capture dependencies](ai-opening-contract.md#capture).

```sh
python3 tools/behavior-tests/state_trace/run.py record \
  --cases tools/behavior-tests/state_trace/cases/first-contact.json \
  --reference-command 'python3 tools/behavior-tests/state_trace/first_contact_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-first-contact-raw' \
  --output /tmp/smac-first-contact.json --timeout 270 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_first_contact_reference.py
```
