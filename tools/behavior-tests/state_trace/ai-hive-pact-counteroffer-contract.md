# Original Hive Pact counteroffer and response to a threat

Both original Citizen Gaian games stage the known Hive Commlink contact
with directed status words 8 and 8. They reproduce the verified
[Treaty acceptance route](../ui/hive-treaty-acceptance.md) through its
further-business checkpoint. The bilateral Treaty words then read
0x0100020E. In both routes the player chooses Make Proposal, then
requests a Pact of Brotherhood from the original six-choice list.

Chairman Yang asks what the Gaians offer in return. The reply slate
contains six measured choices. Both cases reproduce the whole shared
prefix through this slate, including the complete native and painted
selection and all seven players' relationship state. They then choose
either Goodwill or the explicit threat.

| Observed original outcome | Goodwill | Threat |
| --- | --- | --- |
| Hive response | Rejects the terms | Challenges the threat and suggests Vendetta |
| Painted disposition | Noncommittal | Ambivalent |
| Hive friction toward Gaians | 7 | 9 |
| Hive patience field at first reply | 0 | 3 |
| After acknowledging the reply | Further-business choices, patience field 1 | Yang ends the discussion, patience field 4 |
| Returned bilateral status words | 0x8900020E, 0x8900020E | 0x8900020E, 0x8900020E |

Both map returns retain Treaty. The measured response to the threat has
no Pact or Vendetta bit in either returned relationship word. The full
directed matrices establish the raw friction and patience changes.
Their internal decision scores and the interpretation of other status
bits remain outside this route. All seven factions, technologies,
projects, unit positions and base state remain stable throughout the
conversation.

Each captured open phase records the measured portrait frame and
choice rows, their glyph and selected-state geometry, the original
registered native popup and list, the relationship label, and the
input and focus control. The map checkpoint measures the restored
Commlink control. The unscaled viewport is 1024×768, with a top-left
origin and half-open pixel bounds. The observed reply text fragments
identify the recorded original choices and responses.

## Re-record

From tools/behavior-tests, use a licensed GOG SMACX 2.0 installation, Wine
11.20, Windows Python 3.11.9 and the Xvfb/OCR runtime.

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-hive-pact-counteroffer.json \
  --output /tmp/ai-hive-pact-counteroffer.json --repeat 2 --jobs 2 --timeout 600 \
  --command "python -m state_trace.ai_hive_pact_counteroffer_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ai-hive-pact-counteroffer-private"
python -m unittest test_ai_hive_pact_counteroffer_reference
```

Original binaries and raw screenshots stay private.
