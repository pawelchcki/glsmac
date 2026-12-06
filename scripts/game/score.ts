export interface ScoreInput {
  ending: string;
  turn: bigint;
  population: bigint;
  technologies: bigint;
  projects: bigint;
  lifePercent: bigint;
  difficulty: string;
  objectives: bigint;
  pointsPerObjective: bigint;
  victoryBonus: bigint;
}

export function calculate(input: ScoreInput) {
  const rows: [string, bigint][] = [];
  if (["scenario_victory", "scenario_defeat"].includes(input.ending)) {
    rows.push([
      `${input.objectives.toString()} Objectives Achieved`,
      input.objectives * input.pointsPerObjective,
    ]);
    if (input.ending === "scenario_victory")
      rows.push(["Victory Bonus", input.victoryBonus]);
  } else {
    rows.push(
      ["Population", input.population],
      ["Technology", input.technologies],
    );
    if (input.projects > 0n)
      rows.push(["Secret Projects", 25n * input.projects]);
    const bonus =
      input.ending === "economic"
        ? 1200n
        : input.ending === "transcendence"
          ? 2000n
          : 0n;
    if (bonus > 0n) {
      const remaining = bonus - 2n * input.turn;
      rows.push([
        input.ending === "economic"
          ? "Economic Victory"
          : "Objectives Achieved",
        remaining > 0n ? remaining : 0n,
      ]);
    }
    const subtotal = rows.reduce((sum, [, value]) => sum + value, 0n);
    const adjustment = (subtotal * input.lifePercent) / 100n;
    if (adjustment !== 0n)
      rows.push([
        adjustment < 0n ? "Rare Life Forms -25%" : "Abundant Life Forms +25%",
        adjustment,
      ]);
  }
  const total = rows.reduce((sum, [, value]) => sum + value, 0n);
  // Only the Citizen rating scale has a measured nonzero endpoint.
  const rating =
    input.difficulty.toLowerCase() === "citizen" ? total / 27n : -1n;
  return { rows, total, rating };
}

export interface ScoreRecord {
  faction: string;
  leader: string;
  people: string;
  difficulty: string;
  ending: string;
  year: bigint;
  score: bigint;
  rating: bigint;
  population: bigint;
  technologies: bigint;
  energy: bigint;
  projects: bigint;
}

export function rank({
  records,
  faction,
  category,
}: {
  records: ScoreRecord[];
  faction: string;
  category: string;
}) {
  const fastest = category === "conquest" || category === "transcendence";
  const key =
    category === "technologies" ||
    category === "population" ||
    category === "energy"
      ? category
      : fastest
        ? "year"
        : "score";
  return records
    .filter(
      (record) =>
        record.faction === faction && (!fastest || record.ending === category),
    )
    .sort((a, b) => {
      if (a[key] !== b[key]) return a[key] < b[key] === fastest ? -1 : 1;
      if (a.year !== b.year) return a.year < b.year ? -1 : 1;
      return a.leader.localeCompare(b.leader);
    })
    .slice(0, 5);
}
