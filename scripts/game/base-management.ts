import { assertGovernorCommand } from "../generated/base-management.js";
import type { GovernorDecision } from "../generated/base-management.js";

const active = 128n;
const multiple = 2n;
const production = 16n;
const pods = 1n << 15n;
const formers = 1n << 14n;
const scouts = 1n << 5n;
const objectiveMask = 15n;
const optionsLimit = 1n << 19n;

export function govern(input: unknown): GovernorDecision {
  assertGovernorCommand(input);
  let { flags, options } = input;
  const { action, value } = input;
  if (
    flags < 0n ||
    (flags & ~207n) !== 0n ||
    options < 0n ||
    options >= optionsLimit
  )
    throw new Error("Invalid governor state");
  let choose = false;
  if (action === "toggle") {
    flags =
      (flags & active) !== 0n
        ? flags & ~active
        : active | (flags & objectiveMask);
    choose = (flags & objectiveMask) !== 0n;
  } else if (action === "off") {
    flags &= ~active;
  } else if (action === "objective" || action === "set_objective") {
    if (![1n, 2n, 4n, 8n].includes(value))
      throw new Error("Invalid governor objective");
    const priorities =
      action === "objective" && (options & multiple) !== 0n
        ? (flags & objectiveMask) ^ value
        : value;
    flags = priorities === 0n ? 0n : active | priorities;
    choose = true;
  } else if (action === "settings") {
    if (value < 0n || value >= optionsLimit)
      throw new Error("Invalid governor options");
    choose = ((options ^ value) & (multiple | pods | production)) !== 0n;
    options = value;
    flags = (options & 1n) !== 0n ? flags | active : flags & ~active;
  } else {
    throw new Error("Unknown governor command");
  }
  const enabled = (flags & active) !== 0n;
  options = (options & ~1n) | (enabled ? 1n : 0n);
  let choice = "";
  if (choose && enabled && (options & production) !== 0n) {
    const priorities = flags & objectiveMask;
    if ((priorities & 8n) !== 0n)
      choice = (options & scouts) !== 0n ? "SCOUT_PATROL" : "";
    else if (
      (priorities & 4n) !== 0n ||
      ((priorities & 2n) !== 0n && !input.classic)
    )
      choice = (options & formers) !== 0n ? "FORMERS" : "";
    else if (priorities !== 0n || (options & multiple) !== 0n)
      choice =
        (options & pods) !== 0n
          ? "COLONY_POD"
          : (options & scouts) !== 0n
            ? "SCOUT_PATROL"
            : "";
  }
  return { flags, options, choice };
}

export function locatorOrder(rows: { name: string; id: bigint }[]) {
  return [...rows]
    .sort((a, b) => {
      const first = a.name.toUpperCase();
      const second = b.name.toUpperCase();
      return first < second
        ? -1
        : first > second
          ? 1
          : a.id < b.id
            ? -1
            : Number(a.id > b.id);
    })
    .map((row) => row.id);
}
