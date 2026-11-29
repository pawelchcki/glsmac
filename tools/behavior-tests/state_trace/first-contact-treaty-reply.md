# Original incoming Hive Treaty replies

The seeded GOG SMACX 2.0 game replays the verified incoming Channel 10 contact. Its prior fixture places the existing Hive Scout at a hidden location. One legal original Gaian Scout step discovers it. The player opens the original incoming call, accepts Yang's original research barter and then accepts his map offer. Yang proposes a Treaty in the same incoming session. The new cases make no additional native writes. [Incoming call and original barter](first-contact-active-channel.md) · [Accepted map offer](first-contact-map-exchange.md)

| Original checkpoint | Accept | Refuse |
| --- | --- | --- |
| Yang's live Treaty offer | Default first choice highlighted. Both native words 0x01010004. | The same live offer and state, then the refusal row is highlighted. |
| Confirm reply | The Social Experiments acknowledgment appears. Both native words become 0x01000206. | The Hive goes directly to Further Business. Both native words stay 0x01010004. |
| Follow-up | A separate original Commerce notice precedes Further Business. | Further Business paints Truce. |
| Return to the map | Both native words become 0xC900020E. | Both native words become 0xC901000C. |
| Open the original Commlink | Yang's row shows Treaty. | Yang's row shows Truce. |

The original overlay reads None while the Treaty offer is pending. Acceptance installs the Treaty bit while the conversation is still active. Both routes set the Commlink bit and clear the encounter coordinates to [-1, -1] when the call closes. The first-call barter, every actor and base, treasury and research records for all seven factions, every visibility mask, both capitals' shared knowledge and all six prior map hardware events remain guarded. Gaia and Hive keep 43 known tiles each. The other five factions keep 21 each.

The original 1024 × 768 viewport uses a top-left origin and half-open bounds. The capture measures the offer rows and highlight, portrait frames, message text and acknowledgment, the separately painted Commerce notice, and Commlink contact and relationship positions. The capture covers the first incoming offer through inspection of its closed outcome. Later diplomacy, internal AI scoring, audio, timing, and other factions' incoming offers remain outside scope. Two independently fresh original runs per reply must agree.

## Re-record

Run from tools/behavior-tests with a licensed GOG SMACX 2.0 installation. [Original capture dependencies](ai-opening-contract.md#capture)

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/first-contact-treaty-reply.json \
  --output /tmp/first-contact-treaty-reply.json --repeat 2 --jobs 2 --timeout 600 \
  --command "python -m state_trace.first_contact_treaty_reply_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/first-contact-treaty-reply-private"
python -m unittest test_first_contact_treaty_reply_reference
```

Original binaries and raw screenshots stay private.
