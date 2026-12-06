import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { before, after, test } from "node:test";
import { pathToFileURL } from "node:url";
import { build, root } from "./build.mjs";

let api, policyTests, uiTests, directory;
before(async () => {
  directory = mkdtempSync(join(tmpdir(), "glsmac-workshop-"));
  const { manifest } = await build({ output: directory });
  const load = (name) =>
    import(pathToFileURL(join(directory, manifest.root, name)));
  api = await load("game/workshop.js");
  policyTests = await load("tests/workshop.js");
  uiTests = await load("tests/workshop-ui.js");
});
test("compact and wide Workshop controls and roster alignment", () =>
  assert.equal(uiTests.run(), 7n));
after(() => rmSync(directory, { recursive: true, force: true }));
function trace(name) {
  const file = join(
    root,
    "tools/behavior-tests/ui/observations",
    "smacx-gog-2.0-design-workshop" + (name ? "-" + name : "") + ".json",
  );
  const recording = JSON.parse(readFileSync(file, "utf8")).observations[0]
    .output.trace;
  return Object.fromEntries(recording.map((step) => [step.action, step]));
}
function nativeRow(d) {
  const bit = (i) => (i < 0n ? 0n : 1n << i);
  return {
    slot: Number(d.slot),
    name: d.name,
    chassis_id: Number(d.chassis),
    weapon_id: Number(d.weapon),
    armor_id: Number(d.armor),
    reactor_id: Number(d.reactor),
    ability_flags: Number(bit(d.ability1) | bit(d.ability2)),
    stored_cost: Number(d.rows),
    prototyped: d.prototyped,
    obsolete_for_player: d.obsolete,
  };
}
function gaian(technologies = []) {
  return { state: api.initialize({ faction: 1n, technologies }), technologies };
}
function checkPreview(ctx, step) {
  const actual = api.preview(ctx),
    quote = step.render ?? step.workshop_preview ?? step.workshop_quote;
  assert.equal(actual.name.toUpperCase(), quote.preview_name, step.action);
  assert.equal(Number(actual.rows) * 8, quote.cost_minerals, step.action);
  assert.equal(Number(ctx.draft.slot), step.draft.slot, step.action);
  for (const key of ["chassis", "weapon", "armor", "reactor"])
    assert.equal(
      Number(ctx.draft[key]),
      step.draft[key + "_id"],
      step.action + " " + key,
    );
  assert.equal(Number(actual.abilities), step.draft.ability_flags, step.action);
}
test("Workshop policy handles component costs, clones, ownership, naming, technology and prototype lifecycle", () =>
  assert.equal(policyTests.run(), true));

test("recorded stock-to-draft path resolves the intrinsic design on Apply", () => {
  const t = trace(""),
    ctx = gaian(["Ecology"]);
  ctx.draft = api.open(ctx);
  checkPreview(ctx, t.open);
  ctx.draft = api.select({ ...ctx, slot: 1n });
  checkPreview(ctx, t["select-stock-formers"]);
  ctx.draft = api.change({ ...ctx, field: "weapon", value: 0n });
  checkPreview(ctx, t["choose-hand-weapons"]);
  Object.assign(ctx, api.apply(ctx));
  checkPreview(ctx, t.apply);
  ctx.draft = api.open(ctx);
  checkPreview(ctx, t.reopen);
});
test("recorded Laser creation and first production change the same faction design row", () => {
  const t = trace("creation"),
    b = trace("first-production"),
    ctx = gaian(["Physic"]);
  ctx.draft = api.open(ctx);
  checkPreview(ctx, t.open);
  ctx.draft = api.change({ ...ctx, field: "weapon", value: 1n });
  checkPreview(ctx, t["select-laser"]);
  Object.assign(ctx, api.apply(ctx));
  checkPreview(ctx, t.apply);
  const design = () => nativeRow(ctx.state.designs.at(-1));
  assert.deepEqual(design(), t.apply.prototype_changes.changed[0]);
  assert.deepEqual(design(), b["advance-turn-2103"].design);
  ctx.state = api.complete({ ...ctx, slot: 64n }).state;
  assert.deepEqual(design(), b["advance-turn-2104"].design);
  ctx.draft = api.open(ctx);
  checkPreview(ctx, t.reopen);
});
test("recorded Fusion reactor selection, cancel and production retain the Power 2 recipe", () => {
  const t = trace("fusion-reactor"),
    ctx = gaian(["Ecology", "Fusion"]);
  ctx.draft = api.open(ctx);
  checkPreview(ctx, t["open-workshop"]);
  ctx.draft = api.change({ ...ctx, field: "reactor", value: 1n });
  checkPreview(ctx, t["choose-fission"]);
  checkPreview(ctx, t["cancel-fusion"]);
  ctx.draft = api.change({ ...ctx, field: "reactor", value: 2n });
  checkPreview(ctx, t["choose-fusion"]);
  Object.assign(ctx, api.apply(ctx));
  assert.deepEqual(nativeRow(ctx.state.designs.at(-1)), t.apply.design);
  const birth = api.complete({ ...ctx, slot: 64n });
  assert.equal(birth.first, false);
  assert.deepEqual(
    nativeRow(birth.state.designs.at(-1)),
    Object.values(trace("fusion-production")).at(-1).design,
  );
});
test("recorded ability slot order persists until Apply canonicalizes the recipe", () => {
  const t = trace("second-ability-eligibility"),
    ctx = gaian(["Ecology", "Neural", "Integ"]);
  ctx.draft = api.open(ctx);
  checkPreview(ctx, t["open-workshop"]);
  for (const [action, field, value] of [
    ["choose-first-morale", "ability1", 14n],
    ["choose-second-police", "ability2", 22n],
    ["clear-first", "ability1", -1n],
    ["replace-second-with-morale", "ability2", 14n],
    ["choose-first-police", "ability1", 22n],
  ]) {
    ctx.draft = api.change({ ...ctx, field, value });
    checkPreview(ctx, t[action]);
    const other = field === "ability1" ? "ability2" : "ability1";
    if (value >= 0n)
      assert.ok(
        !api.options({ ...ctx, field: other }).some((c) => c.id === value),
      );
  }
  Object.assign(ctx, api.apply(ctx));
  assert.deepEqual(
    nativeRow(ctx.state.designs.at(-1)),
    t["apply-pair"].committed_design,
  );
  checkPreview(ctx, t["select-committed-pair"]);
});
for (const [fixture, design, prune] of [
  ["research-auto-design", true, true],
  ["research-auto-design-off", false, true],
  ["research-auto-prune-off", true, false],
]) {
  test("recorded research roster and obsolete state with " + fixture, () => {
    const t = trace(fixture),
      ctx = gaian(["Ecology"]);
    ctx.state = api.preferences({
      ...ctx,
      autoDesign: design,
      autoPrune: prune,
    });
    for (const [discovery, step] of [
      ["Physic", "physics-breakthrough"],
      ["Mobile", "mobility-breakthrough"],
    ]) {
      ctx.technologies.push(discovery);
      const next = api.research({ ...ctx, discovery });
      ctx.state = next.state;
      const rows = ctx.state.designs.map(nativeRow);
      const tested = new Set([0, 1, 2, 20]);
      assert.deepEqual(
        rows,
        t[step].prototypes.filter(
          (d) => tested.has(d.slot) || (d.slot >= 64 && d.slot < 128),
        ),
      );
      if (discovery === "Mobile" && design) {
        const accepted = trace("auto-design-proposal-yes");
        assert.deepEqual(next.proposal.map(Number), [
          accepted["accept-proposal"].draft.slot,
          accepted["cancel-recon-proposal"].draft.slot,
        ]);
      }
    }
    if (design) {
      ctx.technologies.push("DocFlex");
      ctx.state = api.research({ ...ctx, discovery: "DocFlex" }).state;
      const t2 = trace("auto-recon-production")["birth-and-breakthrough"];
      assert.deepEqual(
        ctx.state.designs.filter((d) => d.slot >= 64n).map(nativeRow),
        t2.prototypes.filter((d) => d.slot >= 64 && d.slot < 128),
      );
    }
  });
}
test("recorded retired Laser Infantry can be recreated alongside the shielded Laser Squad", () => {
  const t = trace("retired-design-recreation"),
    ctx = gaian(["Indust", "Physic"]);
  ctx.draft = api.open(ctx);
  checkPreview(ctx, t["reopen-retired-slot"]);
  const create = () => {
    ctx.draft = api.change({ ...ctx, field: "weapon", value: 1n });
    Object.assign(ctx, api.apply(ctx));
  };
  create();
  ctx.state = api.retire({ ...ctx, slot: 66n });
  ctx.draft = api.open(ctx);
  create();
  checkPreview(ctx, t["apply-recreated-design"]);
  assert.deepEqual(
    ctx.state.designs.filter((d) => d.slot >= 64n).map(nativeRow),
    t["apply-recreated-design"].prototypes.filter(
      (d) => d.slot >= 64 && d.slot < 128,
    ),
  );
});

// These are design-state projections. The queue, unit transaction, and pixel
// observers exercise different outputs from these same routes.
function observed(suite) {
  const name = suite.startsWith("classic-")
    ? "smac-gog-" + suite
    : "smacx-gog-2.0-" + suite;
  const output = JSON.parse(
    readFileSync(
      join(root, "tools/behavior-tests/ui/observations", name + ".json"),
      "utf8",
    ),
  ).observations[0].output;
  const steps = Object.fromEntries(
    (output.trace ?? output.checkpoints).map((s) => [
      s.action ?? s.id ?? s.checkpoint,
      s,
    ]),
  );
  return { output, steps };
}
function act(ctx, action) {
  switch (action) {
    case "open":
      ctx.draft = api.open(ctx);
      break;
    case "apply":
      Object.assign(ctx, api.apply(ctx));
      break;
    case "retire":
      ctx.state = api.retire({ ...ctx, slot: ctx.draft.slot });
      break;
    case "birth":
      ctx.state = api.complete({ ...ctx, slot: ctx.draft.slot }).state;
      break;
    case "obsolete":
      ctx.state = api.obsolete({ ...ctx, slot: ctx.draft.slot });
      break;
    case "rename":
      ctx.draft = api.rename({ draft: ctx.draft, name: "Trace Scout" });
      break;
    default: {
      const [verb, id] = action.split(" ");
      if (verb === "select")
        ctx.draft = api.select({ ...ctx, slot: BigInt(id) });
      else ctx.draft = api.change({ ...ctx, field: verb, value: BigInt(id) });
    }
  }
}
function recipeProjection(ctx) {
  const d = ctx.draft;
  return {
    ability_flags: Number(api.preview(ctx).abilities),
    armor_id: Number(d.armor),
    chassis_id: Number(d.chassis),
    custom_name: d.name,
    reactor_id: Number(d.reactor),
    slot: Number(d.slot),
    weapon_id: Number(d.weapon),
  };
}
function stats(ctx) {
  const p = api.preview(ctx);
  return (
    [p.offense, p.defense, p.movement].join("-") +
    (ctx.draft.reactor > 1n ? "*" + ctx.draft.reactor : "")
  );
}
function checkLabel(ctx, step) {
  const labels = Object.fromEntries(
    step.locations.elements.map((e) => [e.id, e.label]),
  );
  assert.equal(
    labels["draft-name"],
    api.preview(ctx).name.toUpperCase(),
    step.id,
  );
  if (labels["preview-stats"])
    assert.equal(labels["preview-stats"], stats(ctx), step.id);
  else assert.equal(labels["usage-stats"], "(" + stats(ctx) + ")", step.id);
  if (labels["prototype-quote"])
    assert.equal(
      labels["prototype-quote"],
      "PROTOTYPE COST: " + api.preview(ctx).rows * 10n,
    );
}
const stockSteps = [
  ["continue-to-workshop", "open"],
  ["select-colony-module", "weapon 17"],
  ["reopen-after-cancel", "open"],
];
for (const [suite, technologies, prepare, events] of [
  ["classic-workshop-viewport", ["Ecology"], [], stockSteps],
  ["classic-workshop-locations", ["Ecology"], [], stockSteps],
  [
    "classic-workshop-stock-apply",
    ["Ecology"],
    [],
    [
      ["examine-formers", "select 1"],
      ["choose-colony-module", "weapon 17"],
      ["apply", "apply"],
    ],
  ],
  [
    "classic-workshop-laser",
    ["Physic"],
    [],
    [
      ["continue-workshop", "open"],
      ["choose-laser", "weapon 1"],
      ["apply", "apply"],
      ["reopen", "open"],
      ["reselect-laser", "select 64"],
    ],
  ],
  [
    "classic-workshop-laser-production",
    ["Physic"],
    ["open", "apply", "birth"],
    [
      ["reopen-workshop", "open"],
      ["inspect-completed-design", "select 64"],
    ],
  ],
  [
    "classic-workshop-laser-retire",
    ["Physic"],
    ["open", "apply", "birth"],
    [
      ["ready", "select 64"],
      ["cancel-retirement", "select 64"],
    ],
  ],
  [
    "classic-workshop-bulk-upgrade",
    ["Physic"],
    ["open", "apply", "birth"],
    [
      ["ready", "select 64"],
      ["select-basic-scout", "select 2"],
      ["select-two-scouts", "select 2"],
      ["inspect-final-design", "select 64"],
    ],
  ],
  [
    "classic-workshop-individual-upgrade",
    ["Physic"],
    ["open", "apply", "birth"],
    [["ready", "select 64"]],
  ],
  [
    "classic-workshop-laser-obsolete",
    ["Physic"],
    ["open", "apply", "birth"],
    [
      ["ready", "select 64"],
      ["select-obsolete", "obsolete"],
      ["apply-marked", "apply"],
    ],
  ],
])
  test("painted names and stats projected from the policy for " + suite, () => {
    const ctx = gaian(technologies),
      { steps } = observed(suite);
    for (const action of prepare) act(ctx, action);
    for (const [id, action] of events) {
      act(ctx, action);
      checkLabel(ctx, steps[id]);
    }
  });
for (const [suite, events] of [
  [
    "crossfire-workshop-rename",
    [
      ["workshop", "open"],
      ["name-cancel", "open"],
      ["named-draft", "rename"],
      ["workshop-reopened", "open"],
    ],
  ],
  [
    "crossfire-workshop-duplicate-apply",
    [
      ["workshop", "open"],
      ["named-draft", "rename"],
      ["intrinsic-selected", "apply"],
    ],
  ],
  [
    "crossfire-workshop-roster",
    [
      ["workshop", "open"],
      ["select-formers", "select 1"],
      ["apply-garrison-preset", "weapon 0"],
      ["reopen", "open"],
    ],
  ],
  [
    "crossfire-workshop-viewport",
    [
      ["workshop", "open"],
      ["colony-draft", "weapon 17"],
      ["reopened", "open"],
    ],
  ],
  [
    "crossfire-workshop-components",
    [
      ["workshop", "open"],
      ["chassis-returned", "chassis 0"],
      ["reactor-returned", "reactor 1"],
      ["ability-1-returned", "ability1 -1"],
    ],
  ],
  [
    "design-workshop-component-locations",
    [
      ["open-workshop", "open"],
      ["cancel-chassis", "chassis 0"],
      ["cancel-armor", "armor 0"],
    ],
  ],
  [
    "design-workshop-special-locations",
    [
      ["open", "open"],
      ["click-reactor-second", "reactor 2"],
      ["select-fission", "reactor 1"],
      ["select-no-ability", "ability1 -1"],
    ],
  ],
])
  test("native draft recipe projected through " + suite, () => {
    const ctx = gaian(["Ecology"]),
      { steps } = observed(suite);
    for (const [id, action] of events) {
      act(ctx, action);
      assert.deepEqual(recipeProjection(ctx), steps[id].draft, id);
    }
  });

function armored() {
  const ctx = gaian(["Physic", "Indust"]);
  for (const a of ["open", "weapon 1", "apply", "birth"]) act(ctx, a);
  return ctx;
}
function own(rows) {
  return rows.filter((r) => r.slot >= 64 && r.slot < 128);
}
for (const [suite, id, after, remove] of [
  [
    "design-workshop-two-base-retirement",
    "select-built-source",
    "confirm-retire",
    true,
  ],
  [
    "design-workshop-two-base-upgrade",
    "select-built-source",
    "confirm-upgrade",
    true,
  ],
  [
    "design-workshop-queued-upgrade",
    "select-source-design",
    "confirm-upgrade",
    true,
  ],
  [
    "design-workshop-queued-upgrade-shortfall",
    "select-source-design",
    "finish-map",
    false,
  ],
  ["crossfire-workshop-upgrade", "built-design", "paid", true],
  [
    "crossfire-workshop-upgrade-insufficient",
    "built-design",
    "offers-after-failure",
    false,
  ],
  ["design-workshop-individual-upgrade", "built", "acknowledge", false],
  ["design-workshop-recreated-design-production", "done", "finish-map", false],
])
  test(
    "faction roster before and after the documented operation in " + suite,
    () => {
      const ctx = armored(),
        { steps } = observed(suite);
      for (const [i, action] of [id, after].entries()) {
        const step = steps[action].native ?? steps[action];
        if (i === 1 && remove) act(ctx, "retire");
        assert.deepEqual(
          ctx.state.designs.filter((d) => d.slot >= 64n).map(nativeRow),
          own(step.prototypes ?? step.designs),
          action,
        );
      }
    },
  );
for (const suite of [
  "design-workshop-built-retirement",
  "design-workshop-queued-retirement",
  "design-workshop-obsolete",
  "design-workshop-persistence",
  "design-workshop-retirement",
  "design-workshop-done-cancel",
])
  test("allocation, flags and removal projected through " + suite, () => {
    const ctx = gaian(["Physic"]),
      { steps } = observed(suite);
    act(ctx, "open");
    if (suite.endsWith("done-cancel")) {
      assert.equal(
        ctx.state.designs.filter((d) => d.slot >= 64n).length,
        steps["cancel-draft"].prototype_changes.changed.length,
      );
      act(ctx, "apply");
      assert.deepEqual(
        nativeRow(ctx.state.designs.at(-1)),
        steps["done-with-draft"].prototype_changes.changed[0],
      );
      return;
    }
    act(ctx, "apply");
    if (suite.endsWith("persistence")) {
      const saved = structuredClone(ctx.state);
      assert.deepEqual(
        nativeRow(saved.designs.at(-1)),
        steps["apply-design"].design,
      );
      act(ctx, "retire");
      assert.equal(
        ctx.state.designs.some((d) => d.slot === 64n),
        steps["confirm-retirement"].design !== null,
      );
      ctx.state = saved;
      assert.deepEqual(
        nativeRow(ctx.state.designs.at(-1)),
        steps["select-restored-design"].design,
      );
      return;
    }
    if (suite === "design-workshop-retirement") {
      assert.deepEqual(
        nativeRow(ctx.state.designs.at(-1)),
        steps["accept-default-cancel"].prototype_changes.changed[0],
      );
      act(ctx, "retire");
      act(ctx, "open");
      checkPreview(ctx, steps.reopen);
      return;
    }
    act(ctx, "birth");
    assert.deepEqual(nativeRow(ctx.state.designs.at(-1)), steps.built.design);
    if (suite.endsWith("obsolete")) {
      act(ctx, "obsolete");
      assert.deepEqual(
        nativeRow(ctx.state.designs.at(-1)),
        steps["mark-obsolete"].design,
      );
      act(ctx, "obsolete");
      assert.deepEqual(
        nativeRow(ctx.state.designs.at(-1)),
        steps["toggle-current"].design,
      );
    } else {
      act(ctx, "retire");
      assert.equal(
        ctx.state.designs.find((d) => d.slot === 64n) ?? null,
        steps["confirm-retire"].design,
      );
    }
  });
test("painted source and target stats in the full Workshop upgrade quote", () => {
  const ctx = armored(),
    { steps } = observed("workshop-upgrade-quote-locations");
  const source = api.preview(ctx).name.toUpperCase() + " (" + stats(ctx) + ")";
  act(ctx, "select 65");
  const target = api.preview(ctx).name.toUpperCase() + " (" + stats(ctx) + ")";
  for (const step of Object.values(steps)) {
    assert.ok(step.quote.lines.some((l) => l.includes(source)));
    assert.ok(step.quote.lines.some((l) => l.includes(target)));
  }
});
test("source creation and target selection in the original upgrade trace", () => {
  const { steps } = observed("design-workshop-upgrade"),
    ctx = gaian(["Physic", "Indust"]);
  for (const [step, action] of [
    ["open-workshop", "open"],
    ["select-laser", "weapon 1"],
    ["apply-source-design", "apply"],
    ["select-built-design", "select 66"],
    ["confirm-upgrade", "select 65"],
  ]) {
    act(ctx, action);
    checkPreview(ctx, steps[step]);
  }
});
test("available weapon grid cells and stock tooltip draft", () => {
  const ctx = gaian(["Ecology"]);
  act(ctx, "open");
  const { output } = observed("design-workshop-tooltips");
  assert.deepEqual(recipeProjection(ctx), output.draft);
  const t = observed("design-workshop-nested-locations").steps[
    "open-weapon-picker"
  ];
  const named = t.weapon_picker
    .filter((cell) => cell.glyph_bounds)
    .map((cell) => cell.row * 5 + cell.column);
  assert.deepEqual(
    api.options({ ...ctx, field: "weapon" }).map((c) => Number(c.id)),
    named,
  );
});
