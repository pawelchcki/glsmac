# Classic base economy and social policy

The 4,382 cases in this suite ran twice against the same fingerprinted Classic GOG executable. Each case uses a fresh emulator. The stock social input files, original entry addresses and Unicorn version are identified in the recording. [Cases](../cases/classic-smac-economy.json) · [Observations](../observations/smac-gog-classic-economy.json)

| Contract | Classic cases | Exact outputs equal to SMAX | Different |
| --- | ---: | ---: | ---: |
| Stock social ratings and upheaval | 1,852 | 1,852 | 0 |
| Human base hurry | 905 | 803 | 102 |
| Base energy allocation and inefficiency | 1,625 | 1,625 | 0 |

A fresh repeat-2 run of each corresponding SMAX adapter reproduced every shared observation from the existing SMAX recordings, including the 102 hurry differences relative to Classic.

## Social engineering

The generator proposes each of the 256 four-policy combinations for each of the seven Classic factions. The four indices select Politics, Economics, Values and Future Society in stock order. Sixty additional Gaian cases isolate all six difficulties, human and computer control, and zero through four changed categories. Current and proposed policies are explicit in each case.

The adapter reads the policy rows from the pinned Classic `alpha.txt` and the innate social effects and immunities from the seven fingerprinted faction text files next to `terran.exe`. The original faction-modifier function writes eleven signed innate rating points. Its output initializes the original policy calculation, which writes eleven net rating points for the proposed vector. A separate original call returns the integer switching quote in energy credits. There are no built social-rating projects or temple tiles on the synthetic two-row map. Policy legality, availability, treasury affordability, confirmation and turn activation are outside the observation. [Shared input fields and rating names](../economy/economy-social-contract.md)

## Human hurry

At Classic base slot 0 the original window computes a full quote in energy credits and a production target in whole minerals. A null payment stops there. Full and integer partial-payment cases resume at the corresponding original confirmation block with the observed quote, faction offset, base and stack locals. The remaining outputs capture accumulated minerals, available credits and the partial-hurry bit. The unit price comes from a predefined design, while the negative production IDs use synthetic facility or project rows. The fixture varies INDUSTRY, stock, price in rows, map size, faction hurry percentage, early-production threshold and Voice of Planet ownership. It models eligible human production after selection and before the next base recomputation. [Shared hurry inputs](../economy/economy-hurry-contract.md)

All 102 differing cases use the same signed production ID, −68. The stock data assigns that slot to the Bulk Matter Transmitter project in Classic and the Orbital Defense Pod facility in SMAX. For `pay.-68.10.full`, both start with 10 minerals and 100,000 credits, and both reach the same 80-mineral target. Classic charges 560 credits and SMAX charges 140. Across the 102 differences, every full quote differs, 18 resulting mineral stocks differ and four resulting treasuries differ. These counts compare the raw production ID with identical input prices and stock. ID −70 also has different names in the two editions, and selects a project in both. The matrix omits SMAX IDs −101 and −106. [SMAX hurry observations](../observations/smacx-gog-2.0-economy-hurry.json)

## Energy and inefficiency

The original energy routine runs on a population-one base and optionally a second base of the same faction holding the headquarters. Its inputs supply map width and wrapping, base and HQ coordinates, faction, pending EFFIC, incoming and outgoing convoy energy, base energy intake, slider tenths and facilities. The original black-market helper reads the HQ and facility records. The adapter reads whole energy intake, consumption, loss and surplus, plus the economy, psych and labs counters at three checkpoints in a single execution. The checkpoints are the end of the initial split at `0x500C97`, the end of facility adjustments at `0x501363`, and the call into citizen mood processing at `0x501555` (before the call executes). For a width-64 seam case at EFFIC 0, the loss from intake 37 is 3 with wrapping and 37 on a flat map.

The 1,625 inputs exercise the 66 legal slider positions, rounding and the allocation cap, facility combinations, HQ location, EFFIC and convoy deficits. The fixture has zero specialists, no commerce treaties and unbuilt projects. The base records use the Classic 304-byte stride. The contract ends before citizen mood, riots, posting to the treasury or the next turn. [Shared energy inputs and units](../economy/economy-energy-contract.md)
