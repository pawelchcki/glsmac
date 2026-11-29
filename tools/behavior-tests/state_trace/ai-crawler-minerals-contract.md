# Original Hive Crawler mineral convoy

The original Hive Crawler moves along the [verified home-bound route](ai-supply-crawler-contract.md) from (1, 3) through (3, 3) to (5, 3). At MY2103 it arrives with order 0. A declared change replaces the destination’s nutrient bonus with a mineral bonus and a Mine, keeping the existing Farm and the rest of the tile intact. The Hive AI then assigns a mineral convoy at that tile. The following upkeep adds three minerals to the Hive capital’s adjusted intake, surplus and stock.

The case preserves the frozen seven-faction opening, 40×80 farm/resource map, Citizen difficulty, Gaian human, seed 1, Hive Industrial Automation and stock Supply Crawler grant, and the separately declared home slot 1. The native Mine definition reads back as action 2, name Mine and item bit 16. The stage applies one item-word change from 0x20108402 to 0x00128412 on (5, 3). It reads back the complete native tile projection while the game is stopped. The actor, city and route before this stage match the earlier nutrient case.

Both resource choices use order code 3. The original player-controlled Supply Convoy dialog independently identifies the mineral selector. Its rendered second choice offers three minerals per year. Selecting it changes the native order from 0 to 3 and the distinct resource selector from 0 to 1. The Hive trace samples that selector during the ordinary Crawler action that writes order 3. Its first observed value of 1 is recorded separately from the order write. The recorder does not watch the selector’s write instruction.

The Crawler stays at the Mine through MY2105. Its original home receives mineral intake 3 before adjustments, adjusted intake 6, mineral surplus 6 and 20 stored minerals in MY2105. The frozen nutrient case has the same raw mineral intake, adjusted intake and surplus of 3, and 17 stored minerals. The new case keeps raw and adjusted nutrient intake at 5 and stores 12 nutrients. The nutrient case has adjusted nutrient intake 8 and stores 15. The compared capital keeps its worked tile mask and population.

Seven checkpoints include the whole original seven-faction state, eight actors, seven cities, and the route’s land records. The native record has 56 events, including the same vehicle actions and position and order writes as the nutrient route plus samples of the resource selector. The original Gaian camera stays at (19, 67). The city, year and Turn Complete glyphs have measured 1024×768 viewport bounds. The Crawler and Mine are offscreen. The trace covers one settled upkeep and leaves internal selection scores and later convoy maintenance open.

Run twice using fresh isolated original worlds and the pinned Windows Python helper. Keep screenshots, raw process data and runtime files private.

```sh
python tools/behavior-tests/compare.py record \
  --cases tools/behavior-tests/state_trace/cases/ai-crawler-minerals.json \
  --command "python tools/behavior-tests/state_trace/ai_crawler_minerals_original.py --assets $SMAC_ORIGINAL_ASSETS --wine $SMAC_WINE --artifacts $SMAC_PRIVATE_ARTIFACTS" \
  --output tools/behavior-tests/state_trace/observations/smacx-gog-2.0-ai-crawler-minerals.json \
  --repeat 2 --jobs 1 --timeout 600
```
