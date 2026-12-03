import { assertCampaignResearchCostInput } from "../generated/research-cost.js";
import type { CampaignResearchCost } from "../generated/research-cost.js";

const max = (a: bigint, b: bigint) => (a > b ? a : b);
const min = (a: bigint, b: bigint) => (a < b ? a : b);

/** Campaign estimate outside the measured human cost domain, including AI. */
export function estimate(input: unknown): CampaignResearchCost {
  assertCampaignResearchCostInput(input);
  const c = input;
  if (
    c.discoveries < 0n ||
    c.ranking < 0n ||
    c.turn < 1n ||
    c.difficulty < 0n ||
    c.difficulty > 5n ||
    c.area < 1n ||
    c.discovery_rate < 0n ||
    c.faction_percent < 1n
  ) {
    throw new Error("Invalid campaign research cost inputs");
  }
  if (c.discovery_rate === 0n) return { science: 999999999n };
  const count = max(1n, c.discoveries + c.ranking / 2n);
  const adjustment = c.rating > 0n ? 1n : c.rating < 0n ? -1n : 0n;
  const difficulty = c.difficulty > 2n ? c.difficulty - 1n : c.difficulty;
  const factor =
    min(24n, max(12n, 12n + count - c.turn / 8n)) + min(count, 4n * difficulty);
  let science =
    (max(1n, count - adjustment) * factor * 100n) / c.discovery_rate;
  science = (science * c.faction_percent) / 100n;
  science = (science * c.area) / 56n;
  return { science: min((1n << 63n) - 1n, max(1n, science)) };
}
