# Original same-year Planetary Council cooldown

The case replays the [original failed Global Trade Pact vote](planetary-global-trade-vote.md) with the same seed-1 map, stock seven factions, reciprocal Gaian contacts and Planetary Economics grant. It uses the same opening populations and treasuries. The first seven checkpoints must match that frozen observation in full, including the failed 1–5 faction tally and Morgan's abstention.

The original result OK leaves the Commlink open in MY2101. Clicking the displayed Council control reopens the Protocol Director's agenda. Elect Planetary Governor starts selected. Down selects the Global Trade Pact again, then Return confirms it. The original displays a Protocol Director notice limiting non-election calls to once every 20 years, or every 10 years for the Planetary Governor. The notice names MY2101 as the last call and offers one OK. Clicking that control dismisses it and restores the Commlink with Detail Map focus in MY2101.

The trace measures the reopened agenda controls and highlights, the notice frame, three lines of message text, and the acknowledgment. Coordinates are half-open viewport pixels at 1024×768. It records the registered native dialog, list and button state independently of paint. The hidden first ballot retains its proposal, result, seven native votes and seven weights through all four later checkpoints. Faction, diplomacy, research, treasury, actor and map viewport projections, and the 1,600-tile census and digests, are unchanged apart from the dialog field.

The 20-year and 10-year values, and the election exception, are the displayed original text. This case exercises a same-year repeat by a non-governor. Later-year thresholds, a separate same-proposal rule and actual election exceptions remain untested.

## Repeat the original capture

Use the [original capture dependencies](../state_trace/ai-opening-contract.md#capture) and `compare.py record` with `ui/cases/planetary-council-cooldown.json`. The reference command uses `-m ui.planetary_council_cooldown_original` with a fresh private artifact directory. Two independent runs must agree.
