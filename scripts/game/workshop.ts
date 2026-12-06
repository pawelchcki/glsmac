import {
  automaticName,
  fields,
  has,
  infantry,
  options,
  sameRecipe,
  statistics,
  validate,
} from "./workshop-components.js";
import type {
  Draft,
  Field,
  Recipe,
  RuleInput,
  Rules,
} from "./workshop-components.js";

export { options };
export type { Draft, Field, Recipe };
export interface Design extends Draft {
  rows: bigint;
  prototyped: boolean;
  obsolete: boolean;
}
export interface Workshop {
  faction: bigint;
  designs: Design[];
  knownChassis: bigint[];
  knownWeapons: bigint[];
  knownArmor: bigint[];
  autoDesign: boolean;
  autoPrune: boolean;
}
interface Context extends RuleInput {
  state: Workshop;
  technologies: string[];
}
interface Selected {
  state: Workshop;
  slot: bigint;
}
interface Editing extends Context {
  draft: Draft;
}

function row(
  slot: bigint,
  name: string,
  recipe: Recipe,
  prototyped: boolean,
  rules?: Rules | null,
): Design {
  return {
    ...recipe,
    slot,
    name,
    rows: statistics(recipe, rules).rows,
    prototyped,
    obsolete: false,
  };
}
function insert(state: Workshop, design: Design): Workshop {
  return {
    ...state,
    designs: [...state.designs, design].sort((a, b) => Number(a.slot - b.slot)),
  };
}
function at(state: Workshop, slot: bigint): Design {
  const match = state.designs.find((d) => d.slot === slot);
  if (!match) throw new Error("Workshop design is no longer available");
  return match;
}
function availableSlot(state: Workshop): bigint | null {
  const first = state.faction * 64n;
  for (let slot = first; slot < first + 64n; ++slot) {
    if (!state.designs.some((d) => d.slot === slot)) return slot;
  }
  return null;
}
function vacancy(state: Workshop): bigint {
  const slot = availableSlot(state);
  if (slot === null) throw new Error("All Workshop design slots are in use");
  return slot;
}
function copyDraft(d: Draft, name: string): Draft {
  const { slot, chassis, weapon, armor, reactor, ability1, ability2 } = d;
  return { slot, chassis, weapon, armor, reactor, ability1, ability2, name };
}
function replace(state: Workshop, design: Design): Workshop {
  return {
    ...state,
    designs: state.designs.map((d) => (d.slot === design.slot ? design : d)),
  };
}
function known(state: Workshop, recipe: Recipe): boolean {
  // Special abilities and new reactors do not require a separate first build.
  return (
    state.knownChassis.includes(recipe.chassis) &&
    state.knownWeapons.includes(recipe.weapon) &&
    state.knownArmor.includes(recipe.armor)
  );
}
function learn(state: Workshop, recipe: Recipe): Workshop {
  const add = (ids: bigint[], id: bigint): bigint[] =>
    ids.includes(id) ? ids : [...ids, id];
  const next = {
    ...state,
    knownChassis: add(state.knownChassis, recipe.chassis),
    knownWeapons: add(state.knownWeapons, recipe.weapon),
    knownArmor: add(state.knownArmor, recipe.armor),
  };
  return {
    ...next,
    designs: next.designs.map((d) =>
      d.slot >= 64n && !d.prototyped && known(next, d)
        ? { ...d, prototyped: true }
        : d,
    ),
  };
}

export function initialize({
  faction,
  technologies = [],
  rules,
}: RuleInput & {
  faction: bigint;
  technologies?: string[];
}): Workshop {
  if (typeof faction !== "bigint" || faction < 1n || faction > 7n)
    throw new Error("Invalid Workshop faction");
  const stockWeapon = (mode: bigint, fallback: bigint): bigint => {
    if (!rules) return fallback;
    const index = rules.weapon.findIndex(
      (r) => r[3]?.trim() === mode.toString(),
    );
    if (index < 0) throw new Error("Missing starting unit equipment");
    return BigInt(index);
  };
  const colony = stockWeapon(8n, 17n),
    former = stockWeapon(9n, 18n);
  let state: Workshop = {
    faction,
    designs: [
      row(0n, "Colony Pod", { ...infantry, weapon: colony }, false, rules),
      row(1n, "Formers", { ...infantry, weapon: former }, false, rules),
      row(2n, "Scout Patrol", infantry, false, rules),
      ...(!rules || rules.weapon[1]?.[3]?.trim() === "0"
        ? [
            row(
              20n,
              "Unity Mining Laser",
              { ...infantry, weapon: 1n },
              false,
              rules,
            ),
          ]
        : []),
    ],
    knownChassis: [0n],
    knownWeapons: [0n, colony, former],
    knownArmor: [0n],
    autoDesign: true,
    autoPrune: true,
  };
  for (const discovery of ["Indust", "Mobile", "DocFlex", "DocAir"]) {
    if (technologies.includes(discovery))
      state = research({ state, technologies, discovery, rules }).state;
  }
  return state;
}
export function roster({ state, technologies, rules }: Context): Design[] {
  return state.designs.filter(
    (d) =>
      d.slot >= 64n ||
      d.slot === 0n ||
      d.slot === 2n ||
      d.slot === 3n ||
      (d.slot === 1n &&
        options({ draft: d, technologies, field: "weapon", rules }).some(
          (c) => c.id === d.weapon,
        )),
  );
}
export function select({ state, slot }: Selected): Draft {
  return copyDraft(at(state, slot), "");
}
export function open({ state, technologies, rules }: Context): Draft {
  const reactor =
    options({ draft: infantry, technologies, field: "reactor", rules }).at(-1)
      ?.id ?? 1n;
  const slot = availableSlot(state);
  if (slot === null) {
    const first =
      state.designs.find((d) => d.slot >= 64n && !d.obsolete) ??
      state.designs.find((d) => d.slot >= 64n);
    if (!first) throw new Error("No Workshop design slots");
    return select({ state, slot: first.slot });
  }
  const draft: Draft = { ...infantry, slot, reactor, name: "" };
  const validChassis = options({
    draft,
    technologies,
    rules,
    field: "chassis",
  });
  if (has(technologies, "DocAir") && validChassis.some((c) => c.id === 5n))
    return { ...draft, chassis: 5n, ability1: 5n };
  if (has(technologies, "DocFlex") && validChassis.some((c) => c.id === 3n))
    return { ...draft, chassis: 3n, weapon: at(state, 0n).weapon };
  if (
    has(technologies, "Physic") &&
    (!rules || rules.weapon[1]?.[3]?.trim() === "0") &&
    options({ draft, technologies, field: "weapon", rules }).some(
      (c) => c.id === 1n,
    ) &&
    !state.designs.some(
      (d) => d.slot >= 64n && d.chassis === 0n && d.weapon === 1n,
    )
  )
    draft.weapon = 1n;
  return draft;
}
export function change({
  state,
  draft,
  technologies,
  rules,
  field,
  value,
}: Editing & { field: Field; value: bigint }): Draft {
  if (!fields.includes(field))
    throw new Error("Unknown Workshop component field");
  if (
    value === draft[field] ||
    !options({ draft, technologies, field, rules }).some((c) => c.id === value)
  )
    return draft;
  const next: Draft = { ...draft, [field]: value, name: "" };
  if (draft.slot >= 64n && state.designs.some((d) => d.slot === draft.slot))
    next.slot = availableSlot(state) ?? draft.slot;
  if (field === "chassis" || field === "weapon") {
    if (
      !options({ draft: next, technologies, field: "weapon", rules }).some(
        (c) => c.id === next.weapon,
      )
    )
      next.weapon = 0n;
    for (const key of ["ability1", "ability2"] as const) {
      if (
        !options({ draft: next, technologies, field: key, rules }).some(
          (c) => c.id === next[key],
        )
      )
        next[key] = -1n;
    }
  }
  return next;
}
export function rename({ draft, name }: { draft: Draft; name: string }): Draft {
  return { ...draft, name: name.trim() };
}
function named(
  state: Workshop,
  draft: Draft,
  committed: boolean,
  rules?: Rules | null,
): string {
  return (
    draft.name ||
    automaticName(
      draft,
      state.designs.map((d) => d.name),
      committed,
      rules,
    )
  );
}
export function preview({
  state,
  draft,
  rules,
}: RuleInput & { state: Workshop; draft: Draft }) {
  const selected = state.designs.find(
    (d) => d.slot === draft.slot && sameRecipe(d, draft),
  );
  return {
    ...statistics(draft, rules),
    name: draft.name || selected?.name || named(state, draft, false, rules),
    prototyped: (selected?.prototyped ?? false) || known(state, draft),
  };
}
export function apply({ state, draft, technologies, rules }: Editing) {
  validate(draft, technologies, rules);
  const stats = statistics(draft, rules);
  if (
    stats.offense < -1n ||
    stats.offense > 99n ||
    stats.defense === 0n ||
    stats.defense < -1n ||
    stats.defense > 99n
  ) {
    return {
      state,
      draft,
      warning: "This combat profile is unavailable for production.",
    };
  }
  if (
    encodeURIComponent(draft.name).replace(/%[0-9A-F]{2}/g, "x").length > 256
  ) {
    return { state, draft, warning: "The design name is too long." };
  }
  const existing = roster({ state, technologies, rules }).find((d) =>
    sameRecipe(d, draft),
  );
  const result = (next: Workshop, slot: bigint, warning = "") => ({
    state: next,
    draft: select({ state: next, slot }),
    warning,
  });
  if (existing && (!draft.name || existing.name === draft.name))
    return result(state, existing.slot);
  if (existing && existing.slot < 64n)
    return result(
      state,
      existing.slot,
      "Intrinsic units such as " + existing.name + " cannot be renamed.",
    );
  const name = named(state, draft, true, rules);
  const occupied = (candidate: string): boolean =>
    state.designs.some(
      (d) =>
        d.slot !== existing?.slot &&
        d.name.toLowerCase() === candidate.toLowerCase(),
    );
  if (draft.name && occupied(name))
    return { state, draft, warning: "A design already uses that name." };
  let unique = name;
  for (let i = 2; occupied(unique); ++i) unique = name + " " + String(i);
  if (existing)
    return result(replace(state, { ...existing, name: unique }), existing.slot);
  const active = [draft.ability1, draft.ability2]
    .filter((id) => id >= 0n)
    .sort((a, b) => (a < b ? -1 : 1));
  const first = state.faction * 64n;
  const requestedFreeSlot =
    draft.slot >= first &&
    draft.slot < first + 64n &&
    !state.designs.some((d) => d.slot === draft.slot);
  const nextSlot = requestedFreeSlot ? draft.slot : availableSlot(state);
  if (nextSlot === null)
    return { state, draft, warning: "All Workshop design slots are in use." };
  const design = row(
    nextSlot,
    unique,
    { ...draft, ability1: active[0] ?? -1n, ability2: active[1] ?? -1n },
    known(state, draft),
    rules,
  );
  return result(insert(state, design), design.slot);
}
export function obsolete({ state, slot }: Selected): Workshop {
  const design = at(state, slot);
  return replace(state, { ...design, obsolete: !design.obsolete });
}
export function retire({ state, slot }: Selected): Workshop {
  at(state, slot);
  if (slot < 64n) throw new Error("An intrinsic design cannot be retired");
  return { ...state, designs: state.designs.filter((d) => d.slot !== slot) };
}
export function complete({ state, slot }: Selected) {
  const design = at(state, slot);
  const first = slot >= 64n && !known(state, design) && !design.prototyped;
  return { state: learn(state, design), first, moraleBonus: first ? 1n : 0n };
}
/** Mineral quote for the two Workshop price lines and the production picker. */
export function mineralPrice({
  rows,
  rowMinerals,
  prototype,
}: {
  rows: bigint;
  rowMinerals: bigint;
  prototype: boolean;
}): bigint {
  if (rowMinerals < 0n) throw new Error("Invalid mineral row size");
  const base = rows * rowMinerals;
  return prototype ? base + base / 2n : base;
}
export function produceQuote({
  state,
  slot,
  rowMinerals,
  surcharge,
  prototypeFacility,
}: Selected & {
  rowMinerals: bigint;
  surcharge: boolean;
  prototypeFacility: boolean;
}): bigint {
  const design = at(state, slot);
  return mineralPrice({
    rows: design.rows,
    rowMinerals,
    prototype:
      surcharge &&
      !prototypeFacility &&
      !design.prototyped &&
      !known(state, design),
  });
}
export function preferences({
  state,
  autoDesign,
  autoPrune,
}: {
  state: Workshop;
  autoDesign: boolean;
  autoPrune: boolean;
}): Workshop {
  return { ...state, autoDesign, autoPrune };
}
export function research({
  state,
  technologies,
  discovery,
  rules,
}: Context & { discovery: string }) {
  const proposal: bigint[] = [];
  if (!state.autoDesign || !technologies.includes(discovery))
    return { state, proposal };
  const generate = (name: string, extra: Partial<Recipe>): void => {
    const recipe = { ...infantry, ...extra };
    if (
      !fields.every(
        (field) =>
          (field === "ability2" && recipe.ability2 === -1n) ||
          options({ draft: recipe, technologies, field, rules }).some(
            (c) => c.id === recipe[field],
          ),
      )
    )
      return;
    if (state.designs.some((d) => d.slot >= 64n && sameRecipe(d, recipe)))
      return;
    if (state.designs.filter((d) => d.slot >= 64n).length === 64) return;
    const design = row(vacancy(state), name, recipe, true, rules);
    state = learn(insert(state, design), design);
    proposal.push(design.slot);
  };
  if (discovery === "Indust") generate("Synthmetal Garrison", { armor: 1n });
  if (
    ["Indust", "Physic"].includes(discovery) &&
    has(technologies, "Indust") &&
    has(technologies, "Physic")
  )
    generate("Laser Squad", { weapon: 1n, armor: 1n });
  if (discovery === "Mobile") {
    if (has(technologies, "Physic"))
      generate("Recon Rover", { chassis: 1n, weapon: 1n });
    generate("Scout Rover", { chassis: 1n });
    if (
      state.autoPrune &&
      proposal.length &&
      has(technologies, "Physic") &&
      state.designs.some((d) => d.slot === 20n)
    )
      state = replace(state, { ...at(state, 20n), obsolete: true });
  }
  if (discovery === "DocFlex") {
    const transport = rules
      ? rules.weapon.findIndex((w) => w[3]?.trim() === "11")
      : 19;
    if (
      transport >= 0 &&
      !state.designs.some((d) => d.slot === 3n) &&
      (!rules || rules.chassis[3])
    ) {
      state = insert(
        state,
        row(
          3n,
          "Transport Foil",
          { ...infantry, chassis: 3n, weapon: BigInt(transport) },
          true,
          rules,
        ),
      );
    }
    if (has(technologies, "Physic"))
      generate("Laser Skimship", { chassis: 3n, weapon: 1n });
    else
      generate(
        has(technologies, "Indust") ? "Synthmetal Coastal" : "Gun Foil",
        { chassis: 3n, armor: has(technologies, "Indust") ? 1n : 0n },
      );
    if (has(technologies, "Ecology"))
      generate("Sea Formers", { chassis: 3n, weapon: at(state, 1n).weapon });
    generate("Sea Colony Pod", { chassis: 3n, weapon: at(state, 0n).weapon });
  }
  if (discovery === "DocAir") generate("Gun Needlejet", { chassis: 5n });
  return { state, proposal };
}
