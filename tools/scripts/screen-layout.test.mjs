import assert from "node:assert/strict";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, test } from "node:test";
import { pathToFileURL } from "node:url";
import { build } from "./build.mjs";

let city, production, social;
const dir = mkdtempSync(join(tmpdir(), "glsmac-city-controls-"));
before(async () => {
  const { manifest } = await build({ output: dir });
  const load = (name) =>
    import(pathToFileURL(join(dir, manifest.root, name + ".js")));
  [city, production, social] = await Promise.all([
    load("ui/city-layout"),
    load("ui/production-grid"),
    load("game/social-engineering"),
  ]);
});
after(() => rmSync(dir, { recursive: true, force: true }));

test("city grid and actions anchor to the viewport across a resize", () => {
  const make = (width, height) =>
    production.layout({ width, height, queue: false, classic: true });
  const compact = make(800n, 600n);
  const large = make(1024n, 768n);
  assert.equal(compact.left, 60n);
  assert.equal(large.left, 172n);
  assert.deepEqual(compact.cards, large.cards.slice(0, 15));
  assert.equal(large.cards.length, 20);
  assert.equal(compact.buttons[0].height, 19n);
  assert.equal(large.buttons[0].height, 20n);
  const taller = city.layout({ width: 1024n, height: 900n });
  const reference = city.layout({ width: 1024n, height: 768n });
  assert.equal(taller.tabs[1].y - reference.tabs[1].y, 66n);
  assert.equal(taller.tabs[1].x, reference.tabs[1].x);
});

test("decreasing an unlocked allocation credits the next available rate", () => {
  const step = {
    schema: 1n,
    rates: { economy: 50n, psych: 10n, labs: 40n },
    index: 1n,
    increase: false,
    economy_locked: false,
    psych_locked: false,
    labs_locked: false,
  };
  assert.deepEqual(social.adjust(step), { economy: 50n, psych: 0n, labs: 50n });
  assert.deepEqual(social.adjust({ ...step, labs_locked: true }), {
    economy: 60n,
    psych: 0n,
    labs: 40n,
  });
});
