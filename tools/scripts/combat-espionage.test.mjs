import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { before, after, test } from "node:test";
import { build, root } from "./build.mjs";

let combat, probe, dir;
before(async () => {
  dir = mkdtempSync(join(tmpdir(), "glsmac-combat-"));
  const { manifest } = await build({ output: dir });
  const module = (name) =>
    import(pathToFileURL(join(dir, manifest.root, "game", name + ".js")));
  combat = await module("combat");
  probe = await module("espionage");
});
after(() => rmSync(dir, { recursive: true, force: true }));
function records(name) {
  return JSON.parse(
    readFileSync(
      join(
        root,
        "tools/behavior-tests/state_trace/observations",
        "smacx-gog-2.0-" + name + ".json",
      ),
      "utf8",
    ),
  ).observations;
}
const soldier = (data = {}) => ({
  offense: 1n,
  defense: 1n,
  morale: 1n,
  social: 0n,
  faction: 0n,
  planet: 0n,
  flags: 0n,
  land: true,
  air: false,
  mobile: false,
  ...data,
});
const ground = {
  base: false,
  perimeter: false,
  rough: false,
  fungus: false,
  fortified: 0n,
  sensor: 0n,
  gas: false,
  psi: false,
};
for (const name of ["ai-hive-psi-attack", "design-workshop-trance-psi"]) {
  test(name + " native computation returns and AI commitment", () => {
    for (const { id, output } of records(name)) {
      const events =
        output.events ?? output.checkpoints.at(-1).state.ai_psi_attack.events;
      const measured = events.filter((e) => e.kind === "battle-compute-return");
      assert.ok(measured.length);
      for (const e of measured) {
        const flags = id.endsWith("trance-defender")
          ? BigInt(output.committed_design.ability_flags)
          : 0n;
        const p = combat.strength({
          ...ground,
          psi: true,
          attacker: soldier({ morale: BigInt(e.attacker.morale) }),
          defender: soldier({
            morale: BigInt(e.defender.morale),
            social: -1n,
            flags,
          }),
        });
        assert.deepEqual(
          [Math.round(p.attack * 384), Math.round(p.defense * 384)],
          [e.offense, e.defense],
          id,
        );
      }
      const e = measured[0];
      assert.equal(
        combat.computerOrder({
          psi: true,
          artillery: false,
          distance: 1n,
          attacker_hp: BigInt(10 - e.attacker.damage),
          target_hp: BigInt(10 - e.defender.damage),
        }),
        events.some((v) => v.kind === "battle-fight" && v.option === 1)
          ? "attack"
          : "return",
        id,
      );
    }
  });
}
for (const name of [
  "comm-jammer",
  "blink-displacer",
  "nerve-gas",
  "soporific-gas",
  "aaa-tracking",
  "air-superiority",
]) {
  test(name + " forecast against recorded HUD", () => {
    for (const { id, output } of records("design-workshop-" + name)) {
      const painted = output.trace
        .flatMap((s) => s.locations?.elements ?? [])
        .find((e) => e.id === "odds-quote");
      if (!painted) {
        assert.equal(id, "workshop-air-superiority-ordinary");
        continue;
      }
      const step = output.trace.find((s) =>
        s.locations?.elements?.includes(painted),
      );
      const text = (key) =>
        step.locations.elements.find((e) => e.id === key).label;
      const air = ["aaa-tracking", "air-superiority"].includes(name);
      const rover = id.includes("-rover-");
      const plus = ["comm-jammer", "aaa-tracking", "air-superiority"].includes(
        name,
      );
      const a = soldier({
        morale: plus ? 2n : 1n,
        social: -1n,
        land: !air,
        air,
        mobile: rover,
        flags: id.includes("-blink-scout")
          ? 1n << 17n
          : id.endsWith("armed-choice")
            ? 1n << 20n
            : id.endsWith("-gas-scout")
              ? 1n << 24n
              : name === "air-superiority"
                ? 1n << 5n
                : 0n,
      });
      const d = soldier({
        morale: name === "soporific-gas" ? 2n : 1n,
        land: name !== "air-superiority",
        air: name === "air-superiority",
        flags: id.endsWith("-ecm")
          ? 1n << 9n
          : id.endsWith("-aaa-defender")
            ? 1n << 8n
            : 0n,
      });
      const p = combat.strength({
        ...ground,
        attacker: a,
        defender: d,
        base: name === "blink-displacer",
        perimeter: name === "blink-displacer",
        gas: id.endsWith("armed-choice"),
      });
      const q = combat.forecast({
        ...p,
        citizen: true,
        attacker_hp: 10n,
        defender_hp: 10n,
      });
      const rendered = (v) => Math.floor((v + 1e-6) * 100) / 100;
      assert.equal(
        rendered(q.offense),
        Number(text("attacker-strength").match(/[\d.]+/)[0]),
        id,
      );
      assert.equal(
        rendered(q.defense),
        Number(text("defender-strength").match(/[\d.]+/)[0]),
        id,
      );
      assert.equal(q.numerator + " TO " + q.denominator, painted.label, id);
    }
  });
}
test("Drain Energy replays the donor debit followed by the recipient credit", () => {
  const s =
    records("probe-drain-energy")[0].output.checkpoints.at(-1).state
      .probe_mission;
  const [start, debit, credit] = s.events;
  const amount = Number(probe.drain({ reserves: BigInt(start.energy[1]) }));
  assert.deepEqual([start.energy[0], start.energy[1] - amount], debit.energy);
  assert.deepEqual([start.energy[0] + amount, debit.energy[1]], credit.energy);
  assert.equal(amount, s.energy_drained);
});
test("Encryption doubles the funded Scout subversion quote", () => {
  for (const { id, output } of records(
    "design-workshop-polymorphic-encryption",
  )) {
    const amount = probe.price({
      base: false,
      population: 0n,
      garrison: 0n,
      offense: 1n,
      defense: 1n,
      reactor: 1n,
      encrypted: id.includes("secure-scout"),
    });
    assert.equal(
      Number(amount),
      output.trace[0].energy["1"] - output.trace.at(-1).energy["1"],
    );
  }
});
test("Empath and Gaian Planet rating reproduce the native psi returns", () => {
  for (const { id, output } of records("design-workshop-empath-psi")) {
    const flags = id.endsWith("empath-attacker")
      ? BigInt(output.committed_design.ability_flags)
      : 0n;
    const odds = combat.forecast({
      attack: 1,
      defense: 1,
      citizen: true,
      psi: { land: true, empath: flags !== 0n, trance: false },
      attacker_hp: 10n,
      defender_hp: 10n,
    });
    assert.deepEqual(
      [Number(odds.numerator), Number(odds.denominator)],
      output.combat.find((step) => step.odds).odds,
    );
    const rows = output.events.filter(
      (e) => e.kind === "battle-compute-return",
    );
    assert.ok(rows.length);
    for (const e of rows) {
      const p = combat.strength({
        ...ground,
        psi: true,
        attacker: soldier({
          morale: BigInt(e.attacker.morale),
          social: -1n,
          planet: 1n,
          flags,
        }),
        defender: soldier({ morale: BigInt(e.defender.morale) }),
      });
      assert.deepEqual(
        [Math.round(p.attack * 384), Math.round(p.defense * 384)],
        [e.offense, e.defense],
      );
    }
  }
});
test("The distant AI artillery evaluation leaves the healthy Scout intact", () => {
  for (const { output } of records("ai-hive-artillery")) {
    const route = output.checkpoints.at(-1).state.artillery_route;
    const first = route.events.find(
      (x) => x.kind === "artillery-action-entry",
    ).actor;
    const [x, y] = route.actions[0].target_tile;
    const distance = BigInt(
      (Math.abs(first.x - x) + Math.abs(first.y - y)) / 2,
    );
    assert.equal(
      combat.computerOrder({
        psi: false,
        artillery: true,
        distance,
        attacker_hp: 10n,
        target_hp: BigInt(10 - route.target_damage_before),
      }),
      route.actions[0].option === 1 ? "range" : "return",
    );
  }
});
test("Terrain, crossings, sensors and altitude modify the applicable side", () => {
  const match = {
    ...ground,
    attacker: soldier({ morale: 6n }),
    defender: soldier({ morale: 6n }),
  };
  const strength = (changes) => combat.strength({ ...match, ...changes });
  assert.deepEqual(strength({ rough: true, river: true, sensor: 25n }), {
    attack: 1,
    defense: 2.34375,
  });
  assert.deepEqual(strength({ fungus: true, fortified: 50n }), {
    attack: 1,
    defense: 2.25,
  });
  assert.deepEqual(strength({ duel: true, height: 2n }), {
    attack: 1.5,
    defense: 1,
  });
  assert.deepEqual(strength({ duel: true, height: -2n }), {
    attack: 1,
    defense: 1.5,
  });
  assert.deepEqual(
    strength({
      psi: true,
      attacker: soldier({ morale: 6n, land: false }),
      defender: soldier({ morale: 6n, land: false }),
    }),
    { attack: 1, defense: 1 },
  );
});
test("Probe morale and social rating enter defense and evasion before a casualty is applied", () => {
  const ordinary = {
    actor: 1n,
    guard: 1n,
    attack_rating: 0n,
    defense_rating: 0n,
  };
  assert.equal(probe.winsContest({ ...ordinary, roll: 49n }), true);
  assert.equal(probe.winsContest({ ...ordinary, roll: 50n }), false);
  assert.equal(probe.winsContest({ ...ordinary, guard: 4n, roll: 49n }), false);
  assert.equal(
    probe.evadesDetection({ morale: 1n, rating: 0n, roll: 0n }),
    false,
  );
  assert.equal(
    probe.evadesDetection({ morale: 4n, rating: 1n, roll: 39n }),
    true,
  );
  assert.equal(
    probe.evadesDetection({ morale: 4n, rating: 1n, roll: 40n }),
    false,
  );
});
test("Operations Director mission rows and headquarters sabotage quotes", () => {
  const { output } = records("probe-sabotage")[0];
  const labels = (step) =>
    output.checkpoints
      .find((s) => s.id === step)
      .state.probe_ui.choices.map(
        (row) =>
          row.label +
          (row.percentages
            ? " (" + row.percentages.map((n) => n + "%").join(", ") + ")"
            : ""),
      );
  const operation = {
    research: true,
    headquarters: true,
    facilities: ["PERIMETER_DEFENSE"],
    production: "SCOUT_PATROL",
  };
  for (const [stage, step] of [
    ["mission", "mission-menu"],
    ["scope", "scope-menu"],
    ["target", "target-menu"],
    ["warning", "hq-security-warning"],
  ]) {
    assert.deepEqual(
      probe
        .choices({ ...operation, stage })
        .map((row) => row.label.toUpperCase()),
      labels(step),
    );
  }
});
test("Operations Director dispatches city disruptions and restricts covert capture to field targets", () => {
  const operation = {
    research: false,
    headquarters: true,
    production: "",
    facilities: [],
    price: 7n,
  };
  const actions = (stage) =>
    probe.choices({ ...operation, stage }).map((row) => row.action);
  assert.deepEqual(actions("mission").slice(-2), ["riot", "assassinate"]);
  assert.ok(actions("field").includes("covert"));
  assert.ok(!actions("control").includes("covert"));
  assert.equal(probe.covertCapture({ roll: 49n }), true);
  assert.equal(probe.covertCapture({ roll: 50n }), false);
});
