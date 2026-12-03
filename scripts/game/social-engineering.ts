import { assertAllocationStep } from "../generated/social-engineering.js";
import type { EnergyRates } from "../generated/social-engineering.js";

/** Transfer one ten-percent step between unlocked allocations. */
export function adjust(input: unknown): EnergyRates {
  assertAllocationStep(input);
  const values = [input.rates.economy, input.rates.psych, input.rates.labs];
  if (
    values.some((rate) => rate < 0n || rate > 100n || rate % 10n !== 0n) ||
    values.reduce((sum, rate) => sum + rate) !== 100n
  )
    throw new Error("Invalid energy allocation");
  const keys = ["economy", "psych", "labs"] as const;
  const target = keys[Number(input.index)];
  if (target === undefined) throw new Error("Invalid allocation control");
  const delta = input.increase ? 10n : -10n;
  const next = input.rates[target] + delta;
  if (input[`${target}_locked`] || next < 0n || next > 100n) return input.rates;
  const partner = keys.find(
    (key) =>
      key !== target &&
      !input[`${key}_locked`] &&
      input.rates[key] - delta >= 0n &&
      input.rates[key] - delta <= 100n,
  );
  if (partner === undefined) return input.rates;
  return {
    ...input.rates,
    [target]: next,
    [partner]: input.rates[partner] - delta,
  };
}
