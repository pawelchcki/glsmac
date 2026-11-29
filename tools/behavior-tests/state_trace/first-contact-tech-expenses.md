# Incoming Hive technology expenses and reciprocal counteroffer

Both original Alien Crossfire 2.0 routes reproduce the five verified starting checkpoints of the same Gaian first contact. The original Scout moves from [19,67] to [19,69] beside the declared Hive Scout at [19,71]. Yang opens Channel 10 and first proposes exchanging Doctrine: Loyalty for Centauri Ecology. The Gaian declines. Yang then invokes the UN Charter to request Centauri Ecology and presents five responses. The new recordings change only the original dialogue choices after the shared offer.

| Gaian response | Yang’s original reply | Observed outcome |
| --- | --- | --- |
| Ask for 25 credits to cover expenses. | Yang says he cannot afford the price and asks for the data anyway. | The Gaian agrees to transmit anyway. The Hive changes from technologies [43] to [6,43] and the Gaian retains [6]. Both treasuries stay [11,10]. |
| Ask for Doctrine: Loyalty in return. | Yang says he cannot trust the Gaian with that information. | The Gaian insists on a trade. The Gaian retains [6] and the Hive retains [43]. Both treasuries stay [11,10]. |

The Centauri Ecology native ownership byte is 0x02 while the original request, highlight and second choices are visible. It reaches 0x06 on the unpaid transmission route at the next Treaty offer. The reciprocal route retains 0x02. The live directed status words are 0x05010004 after transmission and 0x00010004 after insisting on the counteroffer. Both recordings decline the later Treaty, end the call and reopen the Commlink. The original paints TRUCE and the final directed words are 0xCD01000C or 0xC801000C in both directions.

The original root spans [178,105,878,555] and the live list occupies [211,304,811,489] in 1024×768 half-open viewport pixels. The capture measures all five original choices, the selected expense or reciprocal row, both replies, the acknowledgment controls and final Commlink relationship. Native registered rectangles and selection accompany the measured text, frame, row and highlight. All seven factions’ actors, world tiles, visibility masks, base intelligence, treasuries and directed diplomacy are compared at every checkpoint. The native hardware observer records the encounter, communication and directed status writes in MY2101.

The archived branches use the stock Hive balance of 10. Separate private exploratory sessions saw the same refusal with direct readbacks of 25 and 100 immediately before submitting the expense request and 1,000 before opening the channel. Those trials did not show payment and are outside the paired record. The game’s underlying affordability or willingness checks, the reason for the reciprocal refusal, and behavior at other contacts or later turns remain unverified.

## Repeat the original recording

Use the original assets and pinned Windows Python helper required by the first-contact recorder. Set the asset, Wine, helper and private artifact paths for the local environment.

```sh
python tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/state_trace/cases/first-contact-tech-expenses.json \
  --command "python tools/behavior-tests/state_trace/first_contact_tech_expenses_original.py --assets $SMAC_ASSETS --wine $SMAC_WINE --artifacts $SMAC_PRIVATE_ARTIFACTS" \
  --output "$SMAC_PRIVATE_ARTIFACTS/first-contact-tech-expenses.json" \
  --timeout 600 --repeat 2 --jobs 2
```
