import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { before, after, test } from "node:test";
import { pathToFileURL } from "node:url";
import { build, root } from "./build.mjs";

let directory, components, abilities, domains;
before(async () => {
  directory = mkdtempSync(join(tmpdir(), "glsmac-unit-domains-"));
  const { manifest } = await build({ output: directory });
  const load = (name) =>
    import(pathToFileURL(join(directory, manifest.root, "game", name + ".js")));
  [components, abilities, domains] = await Promise.all(
    ["workshop-components", "unit-abilities", "cargo-domains"].map(load),
  );
});
after(() => rmSync(directory, { recursive: true, force: true }));
function trace(name) {
  const file = join(
    root,
    "tools/behavior-tests/ui/observations",
    "smacx-gog-2.0-design-workshop-" + name + ".json",
  );
  return JSON.parse(readFileSync(file, "utf8")).observations[0].output.trace;
}
for (const name of [
  "needlejet",
  "neural-abilities",
  "needlejet-flight",
  "coastal-foil",
  "naval-launch",
  "police-chassis-eligibility",
  "needlejet-dual-ability",
]) {
  test("Workshop mineral quote or retained recipe in " + name, () => {
    let checks = 0;
    for (const step of trace(name)) {
      const d = step.draft;
      if (
        !d ||
        (!Number.isInteger(step.render?.cost_minerals) &&
          step.action !== "select-restored")
      )
        continue;
      const bits = Array.from({ length: 32 }, (_, i) => BigInt(i)).filter((i) =>
        abilities.has(BigInt(d.ability_flags), i),
      );
      const recipe = {
        chassis: BigInt(d.chassis_id),
        weapon: BigInt(d.weapon_id),
        armor: BigInt(d.armor_id),
        reactor: BigInt(d.reactor_id),
        ability1: bits[0] ?? -1n,
        ability2: bits[1] ?? -1n,
      };
      const stats = components.statistics(recipe);
      if (step.render?.cost_minerals !== undefined)
        assert.equal(
          Number(stats.rows) * 8,
          step.render.cost_minerals,
          step.action,
        );
      else {
        assert.equal(stats.abilities, BigInt(step.dual_design.ability_flags));
        assert.equal(stats.movement, 8n);
      }
      checks++;
    }
    assert.ok(checks > 0);
  });
}
test("Infantry and Needlejet ability pickers match the recorded police choices", () => {
  for (const step of trace("police-chassis-eligibility").filter((s) =>
    ["aircraft-abilities", "infantry-abilities"].includes(s.action),
  )) {
    const choices = components.options({
      draft: { ...components.infantry, chassis: BigInt(step.draft.chassis_id) },
      field: "ability1",
      technologies: ["Ecology", "DocAir", "Integ"],
    });
    const recorded = step.locations.elements
      .filter((e) => e.role === "option")
      .map((e) => e.label.split(":")[0]);
    assert.deepEqual(
      choices.map((c) => c.name.toUpperCase()),
      recorded,
    );
  }
});
test("City police changes as each eligible garrison enters or leaves", () => {
  const counts = [];
  for (const s of trace("police-city-effect").filter((s) => s.psych)) {
    const drones = (portraits) =>
      BigInt(portraits.filter((p) => p === "drone").length);
    const garrison = s.garrison.map((id) => (id === 0 ? 0n : 1n << 22n));
    const remaining = abilities.police({
      drones: drones(s.psych.unmodified),
      garrison,
      rating: -1n,
    });
    assert.equal(remaining, drones(s.psych.inhabitants));
    counts.push(remaining);
  }
  assert.deepEqual(counts, [1n, 2n, 0n]);
});
test("Reactor and chassis determine transport berths before Heavy Transport", () => {
  const capacity = (chassis, reactor, heavy) =>
    domains.cargoCapacity({
      chassis,
      reactor,
      abilities: heavy ? 1n << 19n : 0n,
    });
  assert.equal(capacity(3n, 1n, false), 2n);
  assert.equal(capacity(3n, 1n, true), 3n);
  assert.equal(capacity(4n, 2n, false), 8n);
  assert.equal(capacity(4n, 2n, true), 12n);
});
test("Typed dual-ability and domain policies", async () => {
  const { manifest } = await build({ output: directory });
  const module = await import(
    pathToFileURL(join(directory, manifest.root, "tests/unit-abilities.js"))
  );
  assert.equal(module.run(), true);
});
