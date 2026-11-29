# Original Hive energy loan after a Treaty

The original GOG SMACX 2.0 session repeats the measured [Hive Treaty acceptance](../ui/hive-treaty-acceptance.md) on the same seeded 40 × 80 arid Citizen map with the existing controlled bilateral Commlink contact. The further-business checkpoint has 11 Gaian credits and 10 Hive credits. A single additional scenario input raises the Hive treasury from 10 to 250. The recorder verifies the initial and written values directly and captures the whole world and seven native relationship records before proceeding.

The Gaian player chooses the urgent need for energy credits, then the offer of scheduled loan payments. The original Hive paints a loan choice for 83 credits and states a schedule of 2 credits per year for 100 years. The trace measures both choices, the native list and focus, the original terms painted on separate lines, and the painted highlight while the acceptance remains pending. Original confirmation changes the two observed treasuries from 11/250 to 94/167 and returns directly to further business. The observed Hive-to-Gaia patience field increases from 0 to 1. The same balances and Treaty persist at the actual return to the map. The all-player physical world and every other native relationship field are guarded throughout.

Registered modal and list geometry and painted text and control bounds use the original unscaled 1024 × 768 viewport with top-left origin and half-open bounds. The visible Commlink control identifies the map return. Two independent game captures must match. The schedule is the stated original offer. Repayment execution, internal loan balances, refusal outcomes, alternative lender balances, AI valuation, display timing and audio remain outside this capture.

## Re-record

From tools/behavior-tests, use a licensed GOG SMACX 2.0 installation and the [original capture dependencies](ai-opening-contract.md#capture).

```sh
PYTHONPATH="$(pwd -P)" python compare.py record \
  --cases state_trace/cases/ai-hive-energy-loan.json \
  --output /tmp/ai-hive-energy-loan.json --repeat 2 --jobs 2 --timeout 600 \
  --command "python -m state_trace.ai_hive_energy_loan_original --assets $SMAC_ASSETS_DIR --wine $SMAC_WINE --artifacts /tmp/ai-hive-energy-loan-private"
python -m unittest test_ai_hive_energy_loan_reference
```

Original binaries and raw screenshots stay private.
