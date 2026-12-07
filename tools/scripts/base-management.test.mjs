import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { before, after, test } from "node:test";
import { build, root } from "./build.mjs";

let govern, directory;
before(async () => {
  directory = mkdtempSync(join(tmpdir(), "glsmac-governor-"));
  const { manifest } = await build({ output: directory });
  ({ govern } = await import(
    pathToFileURL(join(directory, manifest.root, "game/base-management.js"))
  ));
});
after(() => rmSync(directory, { recursive: true, force: true }));

function recording(name) {
  return JSON.parse(
    readFileSync(
      join(
        root,
        "tools/behavior-tests/ui/observations",
        "smac-gog-" + name + ".json",
      ),
      "utf8",
    ),
  ).observations[0].output.trace;
}
const priorities = ["explore", "discover", "build", "conquer"];
function replay(name, commands) {
  let state = { flags: 192n, options: 262137n };
  let project = "FORMERS";
  let samples = 0;
  for (const { id, paint } of recording(name)) {
    if (commands[id]) {
      const [action, value] = commands[id];
      state = govern({
        schema: 1n,
        flags: state.flags,
        options: state.options,
        classic: true,
        action,
        value,
      });
      if (state.choice) project = state.choice;
    }
    const label = paint.production?.project?.label ?? paint.row?.project?.label;
    if (label) {
      assert.equal(project.replaceAll("_", " "), label, id);
      ++samples;
    }
    for (const [i, mode] of priorities.entries()) {
      const selected = paint.governor?.["governor-" + mode]?.selected;
      if (selected !== undefined) {
        assert.equal(
          state.flags >= 128n && Boolean(state.flags & (1n << BigInt(i))),
          selected,
          id + " " + mode,
        );
        ++samples;
      }
    }
    if (paint.settings && !id.includes("draft")) {
      for (const [i, option] of paint.settings.options.entries()) {
        assert.equal(
          Boolean(state.options & (1n << BigInt(i))),
          option.checked,
          id + " " + i,
        );
        ++samples;
      }
    }
  }
  assert.ok(samples > 25);
}
test("Classic city priority highlights and production survive reopen", () =>
  replay("classic-city-governor", {
    "default-governor-off": ["toggle", 0n],
    explore: ["objective", 1n],
    discover: ["objective", 2n],
    build: ["objective", 4n],
    conquer: ["objective", 8n],
    "conquer-clicked-again": ["objective", 8n],
    "conquer-governor-off": ["toggle", 0n],
  }));
test("Classic committed and cancelled multiple-priority drafts", () =>
  replay("classic-advanced-governor", {
    "multiple-applied-report": ["settings", 262139n],
    "explore-added": ["objective", 1n],
    "discover-added": ["objective", 2n],
    "explore-removed": ["objective", 1n],
    "last-priority-removed": ["objective", 2n],
  }));
test("Classic colony pod permission restricts Explore until confirmation", () =>
  replay("classic-governor-pod-eligibility", {
    "denied-report": ["settings", 229369n],
    "denied-explore": ["objective", 1n],
    "restored-report": ["settings", 262137n],
  }));
