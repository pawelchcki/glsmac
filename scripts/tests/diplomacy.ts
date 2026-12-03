import { policy } from "../game/diplomacy.js";

export function run(): bigint {
  let checks = 0n;
  for (const [friction, disposition, accept] of [
    [0n, "Magnanimous", true],
    [2n, "Solicitous", true],
    [7n, "Noncommittal", false],
    [9n, "Ambivalent", false],
  ] as const) {
    const input = {
      schema: 1n,
      friction,
      personality: 28n,
      strategy: 0n,
      status: 14n,
    };
    const result = policy(input);
    if (
      result.disposition !== disposition ||
      result.accept_goodwill !== accept ||
      result.guard_capital
    ) {
      throw new Error("Incorrect Treaty response");
    }
    const war = policy({ ...input, status: 24n });
    if (war.accept_goodwill || !war.guard_capital)
      throw new Error("Incorrect Vendetta response");
    checks += 2n;
  }
  return checks;
}
