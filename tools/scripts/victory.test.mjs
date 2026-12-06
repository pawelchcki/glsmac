import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, test } from "node:test";
import { pathToFileURL } from "node:url";
import { build, root } from "./build.mjs";

const directory = mkdtempSync(join(tmpdir(), "glsmac-victory-"));
let policy;
before(async () => {
  const { manifest } = await build({ output: directory });
  policy = await import(
    pathToFileURL(join(directory, manifest.root, "game/victory.js"))
  );
});
after(() => rmSync(directory, { recursive: true, force: true }));

const evidence = join(root, "tools/behavior-tests/ui");
const read = (file) => JSON.parse(readFileSync(join(evidence, file), "utf8"));
const { cases } = read("cases/energy-market.json");
const { observations } = read("observations/smacx-gog-2.0-energy-market.json");

for (const { id, input } of cases) {
  test(id, () => {
    const trace = observations.find((r) => r.id === id).output.trace;
    const opening = trace[0].world;
    const proposal = policy.market({
      turn: BigInt(opening.turn),
      balance: BigInt(input.balance),
      eligible: opening.players[0].owned_tech_ids.includes(61),
      active: false,
    });
    const quote = trace.find((r) => r.surface === "quote");
    assert.equal(proposal.available, Boolean(quote));
    if (quote) assert.equal(proposal.cost, BigInt(quote.paint.quoted_credits));
    const accepted = trace.find((r) => r.surface === "approved");
    if (accepted) {
      const market = accepted.markets["player:1"];
      assert.equal(proposal.deadline, BigInt(market.deadline_turn));
      assert.equal(proposal.cost, BigInt(market.stake));
    }
  });
}
