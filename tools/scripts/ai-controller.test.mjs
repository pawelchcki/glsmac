import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, test } from "node:test";
import { pathToFileURL } from "node:url";
import { build, root } from "./build.mjs";

let directory, policy;
before(async () => {
  directory = mkdtempSync(join(tmpdir(), "glsmac-ai-controller-"));
  const { manifest } = await build({ output: directory });
  policy = await import(
    pathToFileURL(join(directory, manifest.root, "game/ai-controller.js"))
  );
});
after(() => rmSync(directory, { recursive: true, force: true }));

const factions = {
  MORGAN: "MORGANITES",
  UNIV: "UNIVERSITY",
  BELIEVE: "BELIEVERS",
  PEACE: "PEACEKEEPERS",
};
const project = (city) => city.project.name.replaceAll("-", "_").toUpperCase();

for (const name of [
  "ai-opening-turns",
  "ai-later-opening-turns",
  "ai-opening-production",
  "ai-base-decisions",
  "ai-first-round-order",
  "ai-difficulty-opening",
  "ai-hurry-energy",
  "ai-hive-guard-second",
]) {
  test("rival capital decisions in " + name, () => {
    const trace = join(root, "tools/behavior-tests/state_trace");
    const read = (file) => JSON.parse(readFileSync(join(trace, file), "utf8"));
    const { cases } = read("cases/" + name + ".json");
    const { observations } = read(
      "observations/smacx-gog-2.0-" + name + ".json",
    );
    for (const observation of observations) {
      const fixture = cases.find((c) => c.id === observation.id).input.fixture;
      const checkpoints = observation.output.checkpoints;
      let compared = 0;
      for (let i = 1; i < checkpoints.length; i++) {
        const previous = checkpoints[i - 1].state;
        const next = checkpoints[i].state;
        const turn = next.turn;
        if (![2, 3].includes(turn) || previous.turn !== turn - 1) continue;
        for (const player of next.players.filter((p) => !p.is_human)) {
          const capital = previous.bases.find((b) => b.owner === player.id);
          const flags =
            player.faction === "HIVE" ? (fixture.bilateral_flags ?? 0) : 0;
          const decision = policy.capitalProject({
            schema: 1n,
            turn: BigInt(turn),
            faction: factions[player.faction] ?? player.faction,
            difficulty: fixture.difficulty,
            project: project(capital),
            guard: Boolean(flags & 16),
            contact: Boolean(flags & 8),
          });
          const actual = next.bases.find((b) => b.id === capital.id);
          assert.equal(
            decision.choice,
            project(actual),
            player.faction + " MY" + (2100 + turn),
          );
          compared++;
        }
      }
      assert.ok(compared >= 6, observation.id);
    }
  });
}

for (const name of [
  "ai-later-opening-turns",
  "ai-university-physics-completion",
  "ai-university-social-completion",
]) {
  test("University lab installments and reset in " + name, () => {
    const file = join(
      root,
      "tools/behavior-tests/state_trace/observations",
      "smacx-gog-2.0-" + name + ".json",
    );
    const observations = JSON.parse(readFileSync(file, "utf8")).observations;
    let checks = 0;
    for (const { output } of observations) {
      let last = 2,
        stored = 0n;
      for (const { state } of output.checkpoints) {
        while (last < state.turn) {
          last++;
          const gain = policy.labIncome({
            baseLabs: 2n,
            stored,
            rating: 2n,
            turn: BigInt(last),
            faction: "UNIVERSITY",
          });
          stored += gain;
          if (stored >= 10n) stored = 0n;
        }
        if (state.turn < 3) continue;
        assert.equal(stored, BigInt(state.research["player:3"].accumulated));
        checks++;
      }
    }
    assert.ok(checks > 0);
  });
}

test("Believer opening research embargo and first lab installments", () => {
  const cases = ["ai-later-opening-turns", "ai-rival-expansion-stock"];
  for (const name of cases) {
    const file = join(
      root,
      "tools/behavior-tests/state_trace/observations",
      "smacx-gog-2.0-" + name + ".json",
    );
    const { checkpoints } = JSON.parse(readFileSync(file, "utf8"))
      .observations[0].output;
    let stored = 0n,
      turn = 1n;
    for (const { state } of checkpoints) {
      if (state.turn > 20) break;
      while (turn < BigInt(state.turn)) {
        turn++;
        stored += policy.labIncome({
          baseLabs: 1n,
          stored,
          rating: -2n,
          turn,
          faction: "BELIEVERS",
        });
      }
      assert.equal(stored, BigInt(state.research["player:6"].accumulated));
    }
  }
});

test("military hurry bids and natural completions through MY2109", () => {
  const file = join(
    root,
    "tools/behavior-tests/state_trace/observations/smacx-gog-2.0-ai-later-opening-turns.json",
  );
  const { checkpoints } = JSON.parse(readFileSync(file, "utf8")).observations[0]
    .output;
  for (const [slot, cost, budget] of [
    [3, 20n, 7n],
    [4, 22n, 1n],
  ]) {
    let stock = BigInt(checkpoints[1].state.bases[slot].resources.minerals);
    for (const { state } of checkpoints.slice(2)) {
      const turn = BigInt(state.turn - 1);
      const { debit, minerals } = policy.garrisonBid({
        turn,
        missing: cost - stock,
        budget,
        credits: 100n,
      });
      if (turn === 2n) assert.equal(debit, budget);
      stock += minerals;
      if (turn > 2n) stock++;
      if (stock >= cost) stock -= cost;
      assert.equal(stock, BigInt(state.bases[slot].resources.minerals));
    }
  }
});
