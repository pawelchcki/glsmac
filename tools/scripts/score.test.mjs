import assert from "node:assert/strict";
import { readFileSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { after, before, test } from "node:test";
import { build, root } from "./build.mjs";

let directory, policy;
before(async () => {
  directory = mkdtempSync(join(tmpdir(), "glsmac-scoring-"));
  const { manifest } = await build({ output: directory });
  policy = await import(
    pathToFileURL(join(directory, manifest.root, "game/score.js"))
  );
});
after(() => rmSync(directory, { recursive: true, force: true }));

function checkpoints(name) {
  const file = join(
    root,
    "tools/behavior-tests/ui/observations",
    name + ".json",
  );
  return JSON.parse(readFileSync(file, "utf8")).observations.at(-1).output
    .trace;
}
for (const [file, ending, id, population, technologies, projects, turn] of [
  ["smacx-gog-2.0-resign-locations", "retirement", "score", 1n, 1n, 0n, 1n],
  ["smacx-gog-2.0-energy-market-ending", "economic", "score", 1n, 4n, 0n, 21n],
  [
    "smacx-gog-2.0-transcendence-projects",
    "transcendence",
    "transcendence-score",
    1n,
    2n,
    2n,
    3n,
  ],
  [
    "smac-gog-classic-conquer-time-limit",
    "scenario_defeat",
    "spartan-defeat-score",
    0n,
    0n,
    0n,
    70n,
  ],
]) {
  test(ending + " score rows agree with the recorded panel", () => {
    const trace = checkpoints(file);
    const frame = trace.find((point) => point.id === id);
    const expected = (frame.paint ?? frame.locations).rows;
    const tally = policy.calculate({
      ending,
      population,
      technologies,
      projects,
      turn,
      lifePercent: -25n,
      difficulty: "Citizen",
      objectives: 1n,
      pointsPerObjective: 100n,
      victoryBonus: 100n,
    });
    assert.deepEqual(
      tally.rows.map(([label, score]) => [label.toUpperCase(), score]),
      expected
        .slice(0, -1)
        .map((row) => [row.label.label, BigInt(row.value.label)]),
    );
    assert.equal(tally.total, BigInt(expected.at(-1).value.label));
    const archives = trace.find((point) => point.id === "archives");
    if (archives)
      assert.equal(
        archives.paint.rating.label,
        "ALPHA CENTAURI RATING: " + tally.rating + "%",
      );
  });
}
test("category and faction restrict and order five records", () => {
  const records = Array.from({ length: 8 }, (_, i) => ({
    faction: i === 1 ? "HIVE" : "GAIANS",
    ending: i % 2 === 0 ? "conquest" : "retirement",
    year: 2101n + BigInt(i),
    score: BigInt(i),
    energy: BigInt(10 - i),
    leader: "Leader",
  }));
  function rank(category) {
    return policy
      .rank({ records, faction: "GAIANS", category })
      .map((row) => row.score);
  }
  assert.deepEqual(rank("score"), [7n, 6n, 5n, 4n, 3n]);
  assert.deepEqual(rank("energy"), [0n, 2n, 3n, 4n, 5n]);
  assert.deepEqual(rank("conquest"), [0n, 2n, 4n, 6n]);
});
