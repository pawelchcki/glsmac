# Original Morgan Free Market selection and activation

The original GOG SMACX 2.0 game runs the stock seven-faction Gaians/Citizen opening on the [40×80 arid map](ai-rival-expansion-stock.md) with seed 1. The player holds units and uses End Turn. Morgan's faction, treasury, research, policy slots and ratings use original state throughout the capture. The observer arms before the MY2107 advance. It verifies Morgan's capital, Morgan Industries `(37,53)`, against the complete world and independent native map read.

The original Economics definition identifies model `0` as Simple and model `1` as Free Market. The loaded prerequisite is Industrial Economics, technology `45`. Morgan starts its tracked MY2107 owner turn with 94 credits and Simple in both current and pending models. The technology is absent at policy upkeep and present by the original policy-selection entry in that native turn. Morgan has 95 credits at selection entry.

| Observed original edge | Pending Economics | Current Economics | Credits | Recorded upheaval |
| --- | --- | --- | ---: | ---: |
| Selection entry | Simple | Simple | 95 | 0 |
| Pending-ratings call entry | Free Market | Simple | 95 | 0 |
| Treasury write | Free Market | Simple | 71 | 0 |
| Paid-ledger write | Free Market | Simple | 71 | 24 |
| Following owner upkeep return | Free Market | Free Market | 71 | 0 |
| Settled MY2109 | Free Market | Free Market | 74 | 0 |

The original spends 24 credits before Free Market becomes current. The native ratings read shows pending economy `1→3`, police `0→-5`, and planet `0→-3` inside the pending-ratings call, while current ratings remain stable. The following owner's upkeep applies the pending model and ratings and clears the paid ledger. No further policy expense appears in the next tracked selection call.

Four checkpoints retain the full seven-player world, including each faction's current and pending policies, ratings and treasury. The MY2109 census overlaps the earlier independent arid campaign recording. The native sequence establishes the observed selection, payment and deferred activation. Comparative AI scoring, further economic models, and rendered policy bounds remain open.

From `tools/behavior-tests`, use the pinned original executable under Wine and the supported Windows Python. Keep raw debugger artifacts, screenshots and game files outside the checkout.

```sh
export SMAC_UI_WINDOWS_PYTHON_ROOT=/path/to/windows-python
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-morgan-free-market.json \
  --command 'python -m state_trace.ai_morgan_free_market_original --assets /path/to/smac-assets --wine /path/to/wine --artifacts /tmp/original-morgan-free-market' \
  --repeat 2 --timeout 480 --output /tmp/ai-morgan-free-market-observations.json
```

[Case](cases/ai-morgan-free-market.json) · [Recorded original observations](observations/smacx-gog-2.0-ai-morgan-free-market.json)
