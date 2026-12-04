import { airSpeed, cargoCapacity } from "./cargo-domains.js";
import {
  abilities,
  abilityFor,
  fits,
  installedAbilities,
} from "./workshop-abilities.js";
/** Native component identifiers are independent of their displayed names. */
export interface Recipe {
  chassis: bigint;
  weapon: bigint;
  armor: bigint;
  reactor: bigint;
  ability1: bigint;
  ability2: bigint;
}
export interface Draft extends Recipe {
  slot: bigint;
  name: string;
}

export const infantry: Recipe = {
  chassis: 0n,
  weapon: 0n,
  armor: 0n,
  reactor: 1n,
  ability1: -1n,
  ability2: -1n,
};

interface Component {
  id: bigint;
  name: string;
  prerequisite: string;
  stat: bigint;
  cost: bigint;
  kind: bigint;
  short: string;
}
function component(
  id: bigint,
  name: string,
  prerequisite: string,
  stat: bigint,
  cost: bigint,
  kind = 0n,
  short = name,
): Component {
  return { id, name, prerequisite, stat, cost, kind, short };
}
const chassis = [
  component(0n, "Infantry", "", 1n, 1n),
  component(1n, "Speeder", "Mobile", 2n, 2n),
  component(3n, "Foil", "DocFlex", 4n, 4n, 1n),
  component(5n, "Needlejet", "DocAir", 8n, 8n, 2n),
];
const weapon = [
  component(0n, "Hand Weapons", "", 1n, 1n),
  component(1n, "Laser", "Physic", 2n, 2n),
  component(17n, "Colony Module", "", 0n, 10n, 8n),
  component(18n, "Terraforming Unit", "Ecology", 0n, 6n, 9n),
  component(19n, "Troop Transport", "DocFlex", 0n, 2n, 11n),
];
const armor = [
  component(0n, "No Armor", "", 1n, 1n),
  component(1n, "Synthmetal Armor", "Indust", 2n, 2n),
];
const reactor = [
  component(1n, "Fission Plant", "", 1n, 1n),
  component(2n, "Fusion Reactor", "Fusion", 2n, 2n),
  component(3n, "Quantum Chamber", "Quantum", 3n, 3n),
  component(4n, "Singularity Engine", "SingMec", 4n, 4n),
];
const ability = abilities.map((a) =>
  component(a.id, a.name, a.prerequisite, 0n, a.cost),
);
const tables = {
  chassis,
  weapon,
  armor,
  reactor,
  ability1: ability,
  ability2: ability,
};
export type Field = keyof Recipe;
export const fields = Object.keys(tables) as Field[];
export const has = (technologies: string[], prerequisite: string): boolean =>
  prerequisite === "" ||
  prerequisite === "None" ||
  (prerequisite !== "Disable" && technologies.includes(prerequisite));

type Equipment = "chassis" | "weapon" | "armor" | "reactor";
export type Rules = Record<Equipment, string[][]> & { ability?: string[][] };
export interface RuleInput {
  rules?: Rules | null | undefined;
}

function text(row: string[], column: number): string {
  const value = row[column]?.trim();
  if (!value)
    throw new Error(
      "Missing Workshop component data at column " + String(column),
    );
  return value;
}
function integer(
  row: string[],
  column: number,
  low: bigint,
  high: bigint,
): bigint {
  const raw = text(row, column);
  if (!/^-?[0-9]+$/.test(raw))
    throw new Error("Invalid Workshop component value");
  const n = BigInt(raw);
  if (n < low || n > high)
    throw new Error("Workshop component value out of range");
  return n;
}
function installed(field: Equipment, r: string[], index: number): Component {
  const id = BigInt(index);
  const name = text(r, 0);
  if (field === "chassis")
    return component(
      id,
      name,
      text(r, 14),
      integer(r, 8, 1n, 127n),
      integer(r, 12, 1n, 32n),
      integer(r, 9, 0n, 2n),
    );
  if (field === "weapon")
    return component(
      id,
      name,
      text(r, 6),
      integer(r, 2, -1n, 127n),
      integer(r, 4, 1n, 32n),
      integer(r, 3, 0n, 14n),
      text(r, 1),
    );
  if (field === "armor")
    return component(
      id,
      name,
      text(r, 5),
      integer(r, 2, -1n, 127n),
      integer(r, 4, 1n, 32n),
      0n,
      text(r, 1),
    );
  const power = integer(r, 2, 1n, 4n);
  return component(id + 1n, name, text(r, 3), power, power);
}
function components(field: Field, rules?: Rules | null): Component[] {
  if (field === "ability1" || field === "ability2")
    return installedAbilities(rules?.ability).map((a) =>
      component(a.id, a.name, a.prerequisite, 0n, a.cost),
    );
  if (!rules) return tables[field];
  return rules[field].map((r, i) => installed(field, r, i));
}
function eligible(
  field: Field,
  id: bigint,
  draft: Recipe,
  rules?: Rules | null,
): boolean {
  if (field === "weapon") {
    const triad = get("chassis", draft.chassis, rules).kind;
    const mode = get("weapon", id, rules).kind;
    if (triad === 2n && mode >= 8n) return false;
    return true;
  }
  if (field !== "ability1" && field !== "ability2") return true;
  if (id === -1n) return true;
  if (id === draft[field === "ability1" ? "ability2" : "ability1"])
    return false;
  return fits(
    id,
    get("chassis", draft.chassis, rules).kind,
    get("weapon", draft.weapon, rules).kind,
  );
}

export function options({
  draft,
  technologies,
  field,
  rules,
}: RuleInput & {
  draft: Recipe;
  technologies: string[];
  field: Field;
}) {
  if (field === "ability2" && !has(technologies, "Neural")) return [];
  return components(field, rules)
    .filter(
      (c) =>
        has(technologies, c.prerequisite) &&
        eligible(field, c.id, draft, rules),
    )
    .map(({ id, name, cost }) => ({
      id,
      name,
      description: field.startsWith("ability")
        ? abilityFor(id).description
        : "",
      cost,
    }));
}

export function validate(
  recipe: Recipe,
  technologies: string[],
  rules?: Rules | null,
): void {
  for (const field of fields) {
    if (field === "ability2" && recipe.ability2 === -1n) continue;
    if (
      !options({ draft: recipe, technologies, field, rules }).some(
        (c) => c.id === recipe[field],
      )
    )
      throw new Error("Unavailable Workshop component: " + field);
  }
}

export function abilityMask(draft: Recipe): bigint {
  let mask = 0n;
  for (const id of [draft.ability1, draft.ability2])
    if (id >= 0n) mask |= 1n << id;
  return mask;
}
export function sameRecipe(left: Recipe, right: Recipe): boolean {
  return (
    left.chassis === right.chassis &&
    left.weapon === right.weapon &&
    left.armor === right.armor &&
    left.reactor === right.reactor &&
    abilityMask(left) === abilityMask(right)
  );
}
function get(field: Field, id: bigint, rules?: Rules | null): Component {
  if (rules && field !== "ability1" && field !== "ability2") {
    const index = Number(id - (field === "reactor" ? 1n : 0n));
    const r = rules[field][index];
    if (r) return installed(field, r, index);
    throw new Error("Missing installed Workshop " + field);
  }
  const match = tables[field].find((c) => c.id === id);
  if (!match) throw new Error("Unknown Workshop " + field);
  return match;
}
const max = (a: bigint, b: bigint): bigint => (a > b ? a : b);

export function statistics(draft: Recipe, rules?: Rules | null) {
  const c = get("chassis", draft.chassis, rules),
    w = get("weapon", draft.weapon, rules),
    a = get("armor", draft.armor, rules);
  const power = get("reactor", draft.reactor, rules).stat;
  const divisor = 1n << (power - 1n);
  const interaction = w.cost > 1n && a.cost > 1n;
  let movement = c.stat;
  let rows: bigint;
  if (c.kind === 2n) {
    const armorWeight =
      a.cost > 1n ? 2n * power * (a.cost + 1n) : 2n * power + 1n;
    const weaponWeight = max(w.cost, a.cost > 1n ? a.cost * power + 1n : 1n);
    const base = ((c.cost + armorWeight) * weaponWeight) / divisor;
    rows = max(
      2n,
      ((base + (interaction ? 4n : 0n) + 2n) * (w.kind > 2n ? 2n : 1n)) / 16n,
    );
    if (c.id === 5n && draft.ability1 !== 5n && draft.ability2 !== 5n)
      movement += 2n;
  } else if (c.kind === 1n) {
    const transport = w.kind === 11n;
    const weight = max(w.cost, a.cost / 4n + 1n);
    const base = ((c.cost + a.cost / 2n + power) * weight) / divisor;
    rows = max(
      2n,
      (base + (interaction ? 4n : 0n) + (transport ? 2n : 6n)) /
        (transport ? 4n : 8n),
    );
    if (transport) movement -= 1n;
  } else {
    const weight = max(w.cost, a.cost / 2n + 1n);
    const base =
      ((c.cost + a.cost) * weight) / divisor + (interaction ? 8n : 0n);
    rows =
      c.cost === 1n
        ? max(w.cost === 1n && a.cost === 1n ? 1n : 2n, (base + 10n) / 8n)
        : max(2n, (base + 2n) / 4n);
  }
  rows = max(rows, (5n * power) / 3n);
  const mounted = [draft.ability1, draft.ability2].filter((a) => a >= 0n);
  let modifier = mounted.length === 2 ? 1n : 0n;
  for (const id of mounted) {
    // Deep Radar's displayed cost applies to land units only.
    if (id !== 1n || c.kind === 0n) modifier += abilityFor(id).cost;
    if (id === 10n && c.kind !== 2n) movement += 1n;
  }
  if (c.kind === 2n)
    movement = airSpeed({
      speed: movement,
      reactor: power,
      abilities: abilityMask(draft),
    });
  rows += (rows * modifier + 2n) / 4n;
  return {
    rows: c.id === 8n && w.stat >= 99n ? w.cost : rows,
    movement,
    cargo:
      w.kind === 11n
        ? cargoCapacity({
            chassis: c.id,
            reactor: power,
            abilities: abilityMask(draft),
          })
        : 0n,
    triad: c.kind,
    weaponMode: w.kind,
    defense: a.stat,
    offense: w.stat,
    hp: power * 10n,
    abilities: abilityMask(draft),
  };
}

export function automaticName(
  draft: Recipe,
  names: string[],
  committed: boolean,
  rules?: Rules | null,
): string {
  const mask = abilityMask(draft);
  const trained = (mask & 16384n) !== 0n,
    police = (mask & 4194304n) !== 0n;
  const displayPrefix = trained
    ? "Trained"
    : police
      ? "Police"
      : abilityFor(draft.ability1 >= 0n ? draft.ability1 : draft.ability2)
          .prefix;
  const prefix = displayPrefix ? displayPrefix + " " : "";
  const equipment = get("weapon", draft.weapon, rules),
    hull = get("chassis", draft.chassis, rules);
  if (equipment.kind === 8n)
    return hull.kind === 1n ? "Sea Colony Pod" : "Colony Pod";
  if (equipment.kind === 9n)
    return prefix + (hull.kind === 1n ? "Sea Formers" : "Formers");
  if (equipment.kind === 11n) return prefix + "Transport";
  if (
    rules &&
    ((draft.weapon > 1n && draft.weapon < 17n) ||
      draft.armor > 1n ||
      !chassis.some((c) => c.id === draft.chassis))
  ) {
    const c = get("chassis", draft.chassis, rules),
      w = get("weapon", draft.weapon, rules),
      a = get("armor", draft.armor, rules);
    return prefix + (draft.weapon === 0n ? a.short : w.short) + " " + c.name;
  }
  if (draft.chassis === 5n)
    return prefix + ((mask & 32n) !== 0n ? "Gun Tactical" : "Gun Needlejet");
  if (draft.chassis === 3n)
    return (
      prefix +
      (draft.weapon === 1n
        ? "Laser Skimship"
        : draft.armor === 1n
          ? "Synthmetal Coastal"
          : "Gun Foil")
    );
  if (draft.chassis === 1n)
    return prefix + (draft.weapon === 1n ? "Recon Rover" : "Scout Rover");
  if (draft.weapon === 1n)
    return (
      prefix +
      (names.includes("Laser Squad") ? "Laser Infantry" : "Laser Squad")
    );
  if (draft.armor === 1n) return prefix + "Synthmetal Garrison";
  if (committed && (police || (trained && draft.ability2 !== -1n)))
    return prefix + "Infantry";
  return prefix + "Scout Infantry";
}
