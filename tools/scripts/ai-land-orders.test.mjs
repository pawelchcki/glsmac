import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, test } from "node:test";
import { pathToFileURL } from "node:url";
import { build } from "./build.mjs";

let directory, formerWork, patrolHeading;
before(async () => {
  directory = mkdtempSync(join(tmpdir(), "glsmac-ai-land-orders-"));
  const { manifest } = await build({ output: directory });
  ({ formerWork, patrolHeading } = await import(
    pathToFileURL(join(directory, manifest.root, "game/ai-land-orders.js"))
  ));
});
after(() => rmSync(directory, { recursive: true, force: true }));

function checkpoints(name) {
  const path = new URL(
    `../behavior-tests/state_trace/observations/smacx-gog-2.0-${name}.json`,
    import.meta.url,
  );
  return JSON.parse(readFileSync(path, "utf8")).observations[0].output
    .checkpoints;
}

test("unobstructed patrols retain all six observed routes through MY2109", () => {
  const [opening, ...later] = checkpoints("ai-later-opening-turns");
  const width = opening.state.map.width;
  const delta = { E: [2, 0], NE: [1, -1], SE: [1, 1] };
  for (const actor of opening.state.units.filter(
    (u) => u.owner !== "player:1",
  )) {
    let { x, y } = actor;
    for (const { state } of later) {
      for (let n = 0; n < (actor.prototype === "scout-rover" ? 2 : 1); n++) {
        const heading = patrolHeading({
          x: BigInt(x),
          y: BigInt(y),
          homeX: BigInt(actor.x),
          homeY: BigInt(actor.y),
          width: BigInt(width),
        });
        const [dx, dy] = delta[heading];
        x = (x + dx + width) % width;
        y += dy;
      }
      const unit = state.units.find((u) => u.id === actor.id);
      assert.deepEqual(
        [x, y],
        [unit.x, unit.y],
        `${actor.id} MY${2100 + state.turn}`,
      );
    }
  }
});

for (const [suite, key] of [
  ["ai-rival-former", "rival_former_work"],
  ["ai-rival-mine", "rival_mine"],
  ["ai-rival-infrastructure", "rival_infrastructure"],
]) {
  test(suite + " assignment from live tile improvements", () => {
    const state = checkpoints(suite).at(-1).state;
    const assignments = state[key].events.filter(
      (e) => e.kind === "ai-assignment",
    );
    assert.ok(assignments.length > 0);
    for (const event of assignments) {
      const flags = event.tile_items;
      const code = { mine: 6, solar: 7, forest: 8, road: 9 };
      const action = formerWork({
        farm: Boolean(flags & 0x8000),
        road: Boolean(flags & 4),
        mine: Boolean(flags & 0x10),
        solar: Boolean(flags & 0x40),
        forest: Boolean(flags & 0x200000),
        industrial:
          state.players.find((p) => p.id === event.owner).faction === "HIVE",
      });
      assert.equal(code[action], event.order_code);
    }
  });
}
