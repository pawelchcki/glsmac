# Original first Hive call with a completed technology exchange

Accepting the genuine first Hive call opens Yang's portrait dialogue. His
first offer exchanges Doctrine: Loyalty for Centauri Ecology. Both factions
receive the promised technology. After acknowledgment of the acquisition,
Yang proposes a map exchange. This case ends at that new offer with the
original diplomatic session still active. Two fresh GOG Alien Crossfire 2.0
runs under Wine 11.20 match at eight checkpoints. [Case](cases/first-contact-active-channel.json),
[original observations](observations/smacx-gog-2.0-first-contact-active-channel.json).

## First contact through exchange

The original starts from the same Gaian/Citizen seed 1 map and hidden Hive
Scout as the close-channel case. The fixture prepares the Scout's location
and occupancy. Both directed contact words start clear. One legal Gaian
Scout step to `(19, 69)` reveals the Hive Scout at `(19, 71)` and opens the
incoming call on Channel 10. The first three checkpoints match the full
recorded states of the close-channel case. [Companion first-contact trace](first-contact.md).

| Input | Original response |
| --- | --- |
| Return with the first incoming choice selected | Hive Noncommittal greeting opens |
| Escape on the greeting | Yang offers Doctrine: Loyalty for Centauri Ecology and highlights refusal |
| Down | Affirmative technology exchange row is highlighted |
| Return | Original acquisition notice appears and both factions gain the offered technology |
| Return on the notice | The reopened Hive portrait reads Magnanimous and proposes exchanging maps |

The Gaians' native owned technology IDs change from `[6]` to `[6, 43]`.
The Hive's change from `[43]` to `[6, 43]`. Both directed relationship
status words change from `0` to `0x01000000`, and both associated agenda
words change from `0` to `384`. After the acquisition notice closes, the
Hive's friction toward the Gaians changes from `7` to `0`. The Commlink bit
remains clear at every checkpoint in this still-open session. Every other
relationship field, faction energy, research record, unit and base is
accounted for. The game remains in MY 2101.

## Visible and native positions

The recorded 1024×768 viewport uses a top-left origin and exclusive right and
bottom edges. The original portrait frame, dialog title, relevant controls,
three choices and native choice index are recorded at each applicable phase.
The painted choice fills occupy `[211, 305, 808, 325]`, `[211, 327, 808, 347]`
and `[211, 349, 808, 369]`. The acquisition notice measures the title, the
Doctrine: Loyalty glyphs and its OK control at `[252, 649, 772, 669]`. The
original hardware watcher records eight events, including Encounter and
Communicate and six writes to the two status words. The first four writes
leave both words clear. The exchange sets the Hive direction first, followed
by the Gaian direction. Game source files and screenshots remain private.
[Recorder](first_contact_active_original.py), [evidence tests](../test_first_contact_active_reference.py).

The map offer's first choice is highlighted at the final checkpoint. Replying
to that proposal and closing this accepted channel remain outside the trace.

## Re-record

Use the original capture dependencies and set `SMAC_UI_WINDOWS_PYTHON_ROOT`
to the Windows helper directory. [Capture dependencies](ai-opening-contract.md#capture).

```sh
python3 tools/behavior-tests/state_trace/run.py record \
  --cases tools/behavior-tests/state_trace/cases/first-contact-active-channel.json \
  --reference-command 'python3 tools/behavior-tests/state_trace/first_contact_active_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-active-first-contact-raw' \
  --output /tmp/smac-active-first-contact.json --timeout 270 --jobs 2
python3 -m unittest discover -s tools/behavior-tests -p test_first_contact_active_reference.py
```
