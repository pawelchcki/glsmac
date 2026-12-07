import { layout, roster } from "../ui/workshop.js";

export function run(): bigint {
  let count = 0n;
  const check = (condition: boolean): void => {
    if (!condition) throw new Error("Workshop layout mismatch");
    count++;
  };
  const compact = layout({ width: 800n, height: 600n });
  const wide = layout({ width: 1024n, height: 768n });
  check(compact.x === 131n && compact.y === 0n && compact.pitch === 49n);
  check(wide.x === 243n && wide.y === 168n && wide.pitch === 72n);
  check(compact.rosterTop === 538n && wide.rosterTop === 706n);
  check(compact.presetX === 562n && compact.presetY === 431n);
  const input = {
    faction: 1n,
    rows: ["Colony Pod", "Formers", "Scout Patrol"].map((name, i) => ({
      slot: BigInt(i),
      name,
      obsolete: false,
    })),
    selected: 64n,
    offset: 0n,
  };
  const cards = roster(input);
  check(cards[0]?.label === "Empty Slot #63");
  check(cards[3]?.label === "* Formers" && cards[5]?.active === true);
  check(roster({ ...input, offset: 1n })[4]?.active === true);
  return count;
}
