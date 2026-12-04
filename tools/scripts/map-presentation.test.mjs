import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { after, before, test } from "node:test";
import { pathToFileURL } from "node:url";
import { build, root } from "./build.mjs";

let prefs;
let dir;
before(async () => {
  dir = mkdtempSync(join(tmpdir(), "glsmac-preferences-"));
  const { manifest } = await build({ output: dir });
  prefs = await import(
    pathToFileURL(join(dir, manifest.root, "ui/preferences.js"))
  );
});
after(() => rmSync(dir, { recursive: true, force: true }));
function trace(name) {
  return JSON.parse(
    readFileSync(
      join(root, "tools/behavior-tests/ui/observations", name + ".json"),
      "utf8",
    ),
  ).observations[0].output.trace;
}
test("Classic preference labels, ordering, checked rows and all gamma samples", () => {
  const pages = {
    basic: "game",
    advanced: "advanced",
    automation: "automation",
    "audio-visual": "audio",
  };
  for (const { action, locations } of trace(
    "smac-gog-classic-preferences-gamma",
  )) {
    if (pages[action.id])
      assert.deepEqual(
        prefs.rows(pages[action.id]),
        locations.rows.map(({ label, checked }) => ({
          label: label
            .replaceAll("’", "'")
            .replace("BOREHOLES, ETE.", "BOREHOLES, ETC.")
            .replace("SEA/AIR}.", "SEA/AIR)."),
          checked,
        })),
      );
    if (locations.view === "gamma") {
      const state = prefs.gamma(
        BigInt(Math.round(Number(locations.value.label) * 100)),
      );
      assert.equal(state.label, locations.value.label);
      for (const sample of locations.samples)
        assert.equal(
          Number(state.shades[sample.xy[0] - locations.preview_bounds[0]]),
          sample.gray,
        );
    }
  }
});
test("Compact Crossfire checkbox pages and footer positions", () => {
  const groups = [
    [
      "advanced-preferences",
      {
        "game-open": "game",
        advanced: "advanced",
        warning: "warning",
        "warning-more": "warning-continuation",
        automation: "automation",
      },
    ],
    ["game-map-preferences", { "map-open": "map" }],
  ];
  for (const [file, steps] of groups) {
    for (const { id, panel } of trace("smacx-gog-2.0-crossfire-" + file)) {
      if (!steps[id]) continue;
      assert.deepEqual(
        prefs.rows(steps[id]),
        panel.rows.map(({ label, checked }) => ({ label, checked })),
      );
      const { left, top, footer } = prefs.layout({ width: 800n, height: 600n });
      assert.deepEqual(panel.buttons.OK.native_bounds.slice(0, 2), [
        Number(left) + 33,
        Number(top + footer) + 23,
      ]);
    }
  }
});
