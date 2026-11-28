# Original Hive Commlink negotiation and treaty refusal

The seeded Gaians/Citizen 40×80 opening uses the supported GOG Alien Crossfire
2.0 original with stock source text. After the first city and before recording,
the fixture sets exactly two directed native Commlink status words from 0 to
8, one in each direction between the Gaians and the Hive. It verifies both
readbacks. This supplies a known contact. The original executes every dialog,
choice and consequence through its own controls after that initialization.

| Stage | Observed original result |
| --- | --- |
| Call | The Commlink tab opens a list with Yang. Clicking his row opens his modal and the original reports Hive as the peer. |
| Technology | Yang offers Doctrine: Loyalty in exchange for Centauri Ecology. Declining advances to a separate appeal for Centauri Ecology. Neither refusal changes technology ownership or energy. |
| Treaty | Declining the appeal opens a Treaty of Friendship offer with the affirmative response selected. Down selects refusal, and Enter confirms it. The further-business dialog displays Truce. |
| Close | The default further-business response returns to the map and closes the native session. No treaty bit is present in either direction. |

Two independent original runs reproduce all nine checkpoints. The pair's
directed status starts at `0x8` each way. It becomes `0x1000C` at the treaty
offer and remains that value through the refusal and further-business prompt.
The closed session retains `0x8801000C` each way. The observed Truce matches bit
`0x4`, and the Treaty bit `0x2` stays clear. The other bits are preserved as raw
status values. Every other captured relationship field and each faction's
energy remain unchanged through the call.

Each checkpoint captures every faction and its energy, every native unit and
base, and all research. It also captures each faction's fields for eight
relationship slots, including slots for self and native life. The visible
recorder reads bounded text fragments, selected row and choice count and checks
them against the live native dialog lifecycle. Original narrative and pixels
stay in private artifacts.

An earlier source-only `COMMFREQ` pilot at Mission Year 2101 produced no
known contact in this seeded fixture. That pilot is diagnostic. This accepted
case covers a call to an already known peer and its refusal paths. Discovery of
a commlink, other faction leaders, successful trades, accepting the treaty, and
later-year reactions remain open.

[Cases](cases/hive-commlink-negotiation.json) ·
[Original observations](observations/smacx-gog-2.0-hive-commlink-negotiation.json)

## Re-record

Use the original installation, Wine/Xvfb, Pillow, English Tesseract data and
Windows Python helper from the [opening profile](reference-profile-contract.md).
Set `SMAC_UI_WINDOWS_PYTHON_ROOT` to the private Windows helper directory.

```sh
python3 tools/behavior-tests/state_trace/run.py record \
  --cases tools/behavior-tests/state_trace/cases/hive-commlink-negotiation.json \
  --reference-command 'python3 tools/behavior-tests/state_trace/diplomacy_live_original.py --assets /path/to/game --wine /path/to/wine --artifacts /tmp/smac-commlink-raw' \
  --output /tmp/smac-commlink-observations.json --timeout 235
python3 -m unittest discover -s tools/behavior-tests -p test_diplomacy_live_reference.py
```
