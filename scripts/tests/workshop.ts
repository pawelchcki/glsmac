import {
  apply,
  change,
  complete,
  initialize,
  obsolete,
  open,
  options,
  preferences,
  preview,
  produceQuote,
  rename,
  research,
  retire,
  roster,
  select,
} from "../game/workshop.js";
import type { Draft, Field } from "../game/workshop.js";
import type { Rules } from "../game/workshop-components.js";

function check(value: boolean, message: string): void {
  if (!value) throw new Error(message);
}

export function run(): boolean {
  const startup = initialize({ faction: 1n });
  const physics = ["Physic"];
  const first = open({ state: startup, technologies: physics });
  const created = apply({
    state: startup,
    draft: first,
    technologies: physics,
  });
  const quote = {
    slot: 64n,
    rowMinerals: 10n,
    surcharge: true,
    prototypeFacility: false,
  };
  check(
    produceQuote({ state: created.state, ...quote }) === 30n,
    "Prototype surcharge",
  );
  check(
    produceQuote({
      state: created.state,
      ...quote,
      prototypeFacility: true,
    }) === 20n,
    "Facility prototype exemption",
  );
  check(
    produceQuote({
      state: created.state,
      ...quote,
      surcharge: false,
      rowMinerals: 8n,
    }) === 16n,
    "Citizen cost",
  );
  const birth = complete({ state: created.state, slot: 64n });
  check(birth.first && birth.moraleBonus === 1n, "First prototype morale");
  check(
    !complete({ state: birth.state, slot: 64n }).first &&
      produceQuote({ state: birth.state, ...quote }) === 20n,
    "Second base follows faction completion",
  );
  check(
    startup.designs.length === 4 && !created.state.knownWeapons.includes(1n),
    "Immutable command inputs",
  );
  const retired = retire({ state: birth.state, slot: 64n });
  const rebuilt = apply({
    state: retired,
    draft: open({ state: retired, technologies: physics }),
    technologies: physics,
  });
  check(
    rebuilt.state.designs.at(-1)?.prototyped === true &&
      rebuilt.draft.slot === 64n,
    "Retirement retains component experience",
  );
  const scout = open({ state: startup, technologies: [] });
  const duplicate = apply({
    state: startup,
    draft: rename({ draft: scout, name: "Trace Scout" }),
    technologies: [],
  });
  check(
    duplicate.state === startup &&
      duplicate.draft.slot === 2n &&
      !!duplicate.warning,
    "Intrinsic recipe overlap",
  );
  const manual = apply({
    state: startup,
    draft: rename({ draft: first, name: "Custom Laser" }),
    technologies: physics,
  });
  check(manual.state.designs.at(-1)?.name === "Custom Laser", "Named design");
  const taken = apply({
    state: manual.state,
    draft: rename({ draft: manual.draft, name: "Colony Pod" }),
    technologies: physics,
  });
  check(
    !!taken.warning && taken.state === manual.state,
    "Reserved design name",
  );
  const marked = obsolete({ state: manual.state, slot: 64n });
  const centered = apply({
    state: marked,
    draft: select({ state: marked, slot: 64n }),
    technologies: physics,
  });
  check(
    centered.state === marked &&
      obsolete({ state: marked, slot: 64n }).designs.at(-1)?.obsolete === false,
    "Obsolete Apply and return to service",
  );
  const pairTech = ["Integ", "Neural", "DocAir"];
  const edit = (draft: Draft, field: Field, value: bigint) =>
    change({ state: startup, draft, technologies: pairTech, field, value });
  const police = edit(scout, "ability1", 22n);
  const pair = edit(police, "ability2", 14n);
  const committed = apply({
    state: startup,
    draft: pair,
    technologies: pairTech,
  });
  check(
    pair.ability1 === 22n &&
      committed.draft.ability1 === 14n &&
      committed.draft.ability2 === 22n,
    "Commit sorts ability bits",
  );
  const cleared = edit(pair, "ability1", -1n);
  check(
    cleared.ability1 === -1n && cleared.ability2 === 14n,
    "Clearing first slot preserves second card",
  );
  check(edit(police, "chassis", 5n).ability1 === -1n, "Chassis rejects police");
  check(
    edit(scout, "ability2", 14n).ability2 === 14n &&
      change({
        state: startup,
        draft: scout,
        technologies: ["Integ"],
        field: "ability2",
        value: 14n,
      }).ability2 === -1n,
    "Neural Grafting required",
  );
  const cloned = change({
    state: committed.state,
    draft: committed.draft,
    technologies: pairTech,
    field: "ability2",
    value: -1n,
  });
  check(
    cloned.slot === 65n && committed.state.designs.at(-1)?.ability2 === 22n,
    "Editing clones a committed design",
  );
  check(
    apply({
      state: startup,
      draft: { ...first, slot: 70n },
      technologies: physics,
    }).draft.slot === 70n,
    "Choose unused faction slot",
  );
  const fromOtherFaction = initialize({ faction: 2n });
  check(
    open({ state: fromOtherFaction, technologies: physics }).slot === 128n &&
      !fromOtherFaction.knownWeapons.includes(1n),
    "Independent factions",
  );
  for (const autoDesign of [true, false])
    for (const autoPrune of [true, false]) {
      const settings = preferences({ state: startup, autoDesign, autoPrune });
      const result = research({
        state: settings,
        technologies: ["Physic", "Ecology", "Mobile"],
        discovery: "Mobile",
      });
      check(
        result.proposal.length === (autoDesign ? 2 : 0),
        "Automatic design preference",
      );
      check(
        result.state.designs.find((d) => d.slot === 20n)?.obsolete ===
          (autoDesign && autoPrune),
        "Automatic prune preference",
      );
      check(
        research({
          state: result.state,
          technologies: ["Physic", "Ecology", "Mobile"],
          discovery: "Mobile",
        }).proposal.length === 0,
        "Repeated proposal",
      );
    }
  const combined = initialize({
    faction: 1n,
    technologies: ["Physic", "Indust"],
  });
  const lightLaser = change({
    state: combined,
    draft: open({ state: combined, technologies: physics }),
    technologies: physics,
    field: "weapon",
    value: 1n,
  });
  const light = apply({
    state: combined,
    draft: lightLaser,
    technologies: physics,
  });
  check(
    light.draft.slot === 66n &&
      preview({ state: light.state, draft: light.draft }).name ===
        "Laser Infantry" &&
      light.state.designs.at(-1)?.prototyped === true,
    "Previously built components and default name",
  );
  check(
    roster({ state: startup, technologies: [] }).length === 2 &&
      roster({ state: startup, technologies: ["Ecology"] }).length === 3,
    "Technology filtered intrinsic roster",
  );
  // Compact synthetic installed tables use different equipment ordinals and costs.
  const rules: Rules = {
    chassis: [
      [
        "Foot",
        "1",
        "Squad",
        "1",
        "Defenders",
        "1",
        "Garrison",
        "1",
        "3",
        "0",
        "0",
        "0",
        "1",
        "1",
        "None",
      ],
    ],
    weapon: [
      ["Hand", "Gun", "1", "0", "1", "-1", "None"],
      ["Found", "Pod", "0", "8", "10", "-1", "None"],
      ["Engineer", "Tools", "0", "9", "6", "-1", "Ecology"],
      ["Beam Cannon", "Beam", "4", "0", "8", "-1", "Custom"],
    ],
    armor: [["Basic", "Scout", "1", "0", "1", "None"]],
    reactor: [["Cell", "Cell", "1", "None"]],
  };
  const installed = initialize({ faction: 1n, rules });
  const list = (technologies: string[]) =>
    options({ draft: scout, technologies, field: "weapon", rules }).map(
      (c) => c.name,
    );
  check(
    !list([]).includes("Beam Cannon") &&
      list(["Custom"]).includes("Beam Cannon"),
    "Installed prerequisites",
  );
  const authored = change({
    state: installed,
    technologies: ["Custom"],
    draft: scout,
    field: "weapon",
    value: 3n,
    rules,
  });
  const custom = preview({ state: installed, draft: authored, rules });
  check(
    custom.name === "Beam Foot" &&
      custom.rows === 3n &&
      custom.offense === 4n &&
      custom.movement === 3n,
    "Installed stats and naming",
  );
  check(
    apply({
      state: installed,
      technologies: ["Custom"],
      draft: authored,
      rules,
    }).state.designs.at(-1)?.rows === 3n,
    "Installed cost survives Apply",
  );
  // The Heavy Transport capture changes a single prerequisite while retaining
  // the source's native ability ordering. Other unlocked rows remain visible.
  const sourceAbilities = Array.from({ length: 28 }, () => [
    "Unavailable",
    "1",
    "Disable",
  ]);
  sourceAbilities[5] = ["Air Superiority", "1", "DocAir"];
  sourceAbilities[14] = ["High Morale", "1", "Integ"];
  sourceAbilities[19] = ["Heavy Transport", "1", "Disable"];
  sourceAbilities[22] = ["Non-Lethal Methods", "1", "Integ"];
  const shipRules: Rules = {
    ...rules,
    chassis: [
      ...rules.chassis,
      ...Array.from({ length: 3 }, () => [
        "Foil",
        "1",
        "1",
        "1",
        "1",
        "1",
        "1",
        "1",
        "4",
        "1",
        "0",
        "0",
        "4",
        "1",
        "DocFlex",
      ]),
    ],
    weapon: [
      ...rules.weapon,
      ["Troop Transport", "Transport", "0", "11", "2", "-1", "DocFlex"],
    ],
    ability: sourceAbilities,
  };
  const fleet = research({
    state: installed,
    discovery: "DocFlex",
    technologies: ["Ecology", "DocFlex"],
    rules: shipRules,
  }).state.designs;
  check(
    fleet.some((d) => d.name === "Sea Formers" && d.weapon === 2n) &&
      fleet.some((d) => d.name === "Sea Colony Pod" && d.weapon === 1n),
    "Naval templates use installed module ordinals",
  );
  const transport: Draft = { ...scout, chassis: 3n, weapon: 4n };
  const picker = () =>
    options({
      draft: transport,
      field: "ability1",
      technologies: ["DocFlex", "Metal"],
      rules: shipRules,
    });
  check(!picker().some((a) => a.id === 19n), "Disabled source ability hidden");
  sourceAbilities[19] = ["Heavy Transport", "1", "Metal"];
  check(
    picker().some(
      (a) =>
        a.id === 19n &&
        a.description === "+50% transport capacity" &&
        a.cost === 1n,
    ),
    "Installed ability prerequisite override",
  );
  const psiRules: Rules = {
    ...rules,
    weapon: [
      ...rules.weapon,
      ["Psi Emitter", "Psi", "-1", "0", "4", "-1", "Custom"],
    ],
    armor: [...rules.armor, ["Psi Shield", "Psi", "-1", "0", "3", "Custom"]],
  };
  for (const [weapon, armor, offense, defense] of [
    [4n, 0n, -1n, 1n],
    [0n, 1n, 1n, -1n],
    [4n, 1n, -1n, -1n],
  ] as const) {
    const signed = apply({
      state: installed,
      technologies: ["Custom"],
      draft: { ...scout, weapon, armor },
      rules: psiRules,
    });
    const p = preview({
      state: signed.state,
      draft: signed.draft,
      rules: psiRules,
    });
    check(
      signed.warning === "" && p.offense === offense && p.defense === defense,
      "Signed psi components survive Apply",
    );
  }
  return true;
}
