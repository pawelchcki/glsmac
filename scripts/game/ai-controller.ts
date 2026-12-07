import { assertRivalCapitalInput } from "../generated/ai-controller.js";
import type { RivalCapitalDecision } from "../generated/ai-controller.js";

/** Project at the settled human boundary, after the rival city's own upkeep. */
export function capitalProject(input: unknown): RivalCapitalDecision {
  assertRivalCapitalInput(input);
  const { faction, difficulty, turn, project, guard, contact } = input;
  if (turn === 2n && project === "SCOUT_PATROL") {
    if (guard) return { choice: project };
    if (difficulty === "Transcend") {
      if (faction === "MORGANITES") return { choice: "SYNTHMETAL_SENTINELS" };
      if (faction === "UNIVERSITY" || faction === "PEACEKEEPERS")
        return { choice: "RECYCLING_TANKS" };
      return { choice: project };
    }
    return { choice: "COLONY_POD" };
  }
  if (turn === 3n && project === "COLONY_POD") {
    if (faction === "MORGANITES") return { choice: "SYNTHMETAL_SENTINELS" };
    if (faction === "SPARTANS") return { choice: "SCOUT_ROVER" };
  }
  if (turn === 3n && faction === "HIVE" && contact && project === "COLONY_POD")
    return { choice: "SCOUT_PATROL" };
  return { choice: project };
}

/** Apply the research rating to opening laboratory production in whole points. */
export function labIncome({
  baseLabs,
  stored,
  rating,
  turn,
  faction,
}: {
  baseLabs: bigint;
  stored: bigint;
  rating: bigint;
  turn: bigint;
  faction: string;
}): bigint {
  if (baseLabs < 0n || stored < 0n || turn < 1n)
    throw new Error("Invalid rival laboratory ledger");
  const factor = 10n + (rating < -5n ? -5n : rating > 5n ? 5n : rating);
  if (faction === "BELIEVERS" && rating < 0n && turn < 12n) return 0n;
  if (factor < 10n) {
    // At -2 research the first four single-lab years earn one point each.
    const first = faction === "BELIEVERS" ? 12n : 3n;
    const year = turn > first ? turn - first : 0n;
    return (
      ((year + 1n) * baseLabs * factor + 9n) / 10n -
      (year * baseLabs * factor + 9n) / 10n
    );
  }
  // With a positive rating there is a unique previous raw lab subtotal
  // for every attainable store. Preserve the fractional credit across turns.
  const priorRaw = (stored * 10n + factor - 1n) / factor;
  return ((priorRaw + baseLabs) * factor) / 10n - stored;
}

export function garrisonBid({
  turn,
  missing,
  budget,
  credits,
}: {
  turn: bigint;
  missing: bigint;
  budget: bigint;
  credits: bigint;
}) {
  if (turn < 2n || missing <= 0n || credits <= 0n)
    return { debit: 0n, minerals: 0n };
  const min = (a: bigint, b: bigint) => (a < b ? a : b);
  if (turn > 2n && budget > 1n && missing <= 2n)
    return { debit: 0n, minerals: 0n };
  const ceiling =
    turn === 2n ? (min(2n, missing) * 7n + 1n) / 2n : (missing + 1n) / 2n;
  const debit = min(credits, min(budget, ceiling));
  // The small Spartan bid buys no whole mineral. As the Morgan queue nears
  // completion, the measured installments taper from two minerals to zero.
  const minerals = turn === 2n ? (debit * 2n) / 7n : (debit + 1n) / 3n;
  return { debit, minerals: min(missing, minerals) };
}
