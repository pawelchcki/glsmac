# Technology valuation and seeded research selection

The `technology.ai_valuation_and_selection.v1` contract covers 2,196 synthetic cases. The original executable returns both integer valuations for a specified technology in 1,730 cases. In the other 466 cases it searches the technology table itself, returning a technology ID and leaving an observable random-generator state.

## Valuation fixtures

`mode: "value"` supplies a faction slot (1–7), a technology ID (0–88), four technology weights and four faction research priority switches. Both arrays use Explore, Discover, Build and Conquer order. The selected technology row has two empty prerequisites. Other rows are disabled and unowned. The low bit of `tech_flags` is the Secrets flag. `owners` and `vendettas` use bit N for faction N. The latter sets the scoring faction's outgoing vendettas with other slots. The fixture controls the native turn counter, the faction's human status, the blind-research rule and signed faction PSI and population rules.

Each case calls four original component helpers, then calls `tech_val` twice on independently initialized fixtures. The `components` array uses the same order as the input weights. `research_value` uses the scoring mode called by the research chooser. `trade_value` uses the alternate valuation mode (third argument 1). Both outputs are signed integer scores. An actual energy-credit offer depends on the surrounding negotiations.

The matrix crosses all 89 IDs with every one of the 16 priority masks. Additional cases pair human and computer ownership profiles, known and widely held technologies, blind research, the Secrets flag, vendettas and signed faction rules. The synthetic prerequisite for the Dream Twister is technology 32, for the Hab Complex 63 and for the Habitation Dome 88. This gives the PSI and population rules concrete unlocks to act on. Other consulted facility prerequisites are unset. The faction base count and the base inventory for land region 1 both equal `regional_bases` (0–8). A nonempty region has native base plan 7. Other regions and rivals have no bases. Weapon attack values, social engineering and economic victory timers are zero. No diplomatic victory rule or Voice of Planet is active. Cloud cover is average.

## Research choices

`mode: "select"` installs up to four enabled, prerequisite-free technology rows into an otherwise disabled table. Each row declares its own weights and whether the choosing faction owns it. The original `tech_ai` function performs the search in a **human-controlled faction slot**. The fixture specifies the blind-research and expansion rules, priority switches, the Former unit prerequisite and an unsigned 32-bit game RNG seed. Selection uses zero bases, no vendettas, neutral faction rules and turn one. The returned `selected` is the native technology ID or −1. `final_seed` is the unsigned state read from emulated memory after the entire call.

The 274 human-slot cases include a matrix that fixes rows 0, 79 and 87 and varies all eight local ownership masks, four seeds, both rules and the Former prerequisite. The single-row cases additionally exercise slot 88 and all-zero weights.

In 192 additional cases, `mode: "select-computer"` runs the same original search for a computer-controlled faction. The enabled technologies are 0, 10, 79 and 87, each with zero weights and neutral faction priorities. Three faction slots, both rules and all sixteen local ownership masks exercise zero-value ties, single-eligible choices and empty sets. The recorded result includes the selected ID and post-call game RNG word.

A computer choice that needs a random draw calls the C runtime, whose per-thread state accessor invokes the imported Windows functions GetLastError, TlsGetValue and SetLastError. The adapter has no Windows thread context. Randomized computer choices, research acquisition, stock ruleset weights, gameplay-generated world state and diplomacy outcomes are outside this recording.

The adapter uses the pinned image and the harness's bounded original execution. Only the original chooser's game RNG word is writable outside the stack. Each valuation helper and each complete chooser call starts with a fresh emulator. The record metadata gives the executable digest, original entry points, emulator version and source digests.

## Recorded witnesses

With weights [2, 4, 3, 5] and the Discover and Conquer priorities set, an unowned technology 10 scored 32 for research and 23 in the alternate trade mode. Giving it to all six rival slots kept the research value at 32 and reduced the computer faction's trade value to 13. At turn 250 with neutral priorities and three bases in region 1, the research value was 14. Four bases yielded 7 in peace and 19 with a vendetta against faction 2.

With seed zero, expansion and blind research enabled, and all three choices available, the chooser selected technology 87 and finished with seed 3519870697. Assigning the Former prerequisite to technology 79 changed the selection to 79 and the final seed to 1013904223. With all three choices already owned, the result was −1 and the seed stayed at zero.
