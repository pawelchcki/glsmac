import assert from "node:assert/strict";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, test } from "node:test";
import { pathToFileURL } from "node:url";
import { build } from "./build.mjs";

let widgets;
let directory;
before(async () => {
  directory = mkdtempSync(join(tmpdir(), "glsmac-widget-registry-"));
  const { manifest } = await build({ output: directory });
  widgets = await import(
    pathToFileURL(join(directory, manifest.root, "ui/widget-tree.js"))
  );
});
after(() => rmSync(directory, { recursive: true, force: true }));

test("abandoned city picker retains its buttons through close and re-open", () => {
  const update = (state, action, target) =>
    widgets.update({ state, action, target });
  const initial = widgets.initial();
  const city = update(initial, "open", "city");
  const picker = update(city, "picker", "open");
  const hidden = update(picker, "close", "city");
  const reopened = update(hidden, "open", "city");
  const entries = (state) => widgets.snapshot({ state, root: "city" });
  for (const state of [hidden, reopened]) {
    const rows = entries(state);
    const help = rows.find((w) => w.id === "picker/help");
    assert.equal(help.local_visible, true);
    assert.equal(help.subtree_visible, false);
    assert.equal(
      rows.some((w) => w.id === "picker-companion"),
      false,
    );
  }
  assert.equal(
    entries(initial).some((w) => w.id === "production-picker"),
    false,
  );
  assert.equal(
    entries(picker).find((w) => w.id === "picker/help").subtree_visible,
    true,
  );
  assert.equal(entries(reopened)[0].local_visible, true);
});

test("stock view changes retain unclipped nested rectangles and ignore stale popup close", () => {
  const initial = widgets.initial();
  const report = widgets.update({
    state: initial,
    action: "open",
    target: "base-operations",
  });
  const stale = widgets.update({
    state: report,
    action: "close",
    target: "preferences",
  });
  const map = widgets.snapshot({ state: stale, root: "map" });
  assert.equal(map[1].id, "base-operations");
  assert.ok(map[1].viewport_bounds[3] > map[0].viewport_bounds[3]);
  const hud = widgets.snapshot({ state: stale, root: "lower-hud" });
  const offscreen = hud.find((w) => w.id === "lower-hud/child-36/child-0");
  assert.deepEqual(offscreen.viewport_bounds, [896, 985, 1017, 1003]);
  assert.equal(offscreen.subtree_visible, false);
  assert.deepEqual(
    widgets.snapshot({ state: stale, root: offscreen.id })[0].viewport_bounds,
    offscreen.viewport_bounds,
  );
});
