/** Picker costs and role restrictions for abilities observed in the clean
 * Workshop recordings. The flags identify recipes independently of text. */
type Mount =
  | "combat"
  | "landCombat"
  | "navalCombat"
  | "land"
  | "sea"
  | "air"
  | "transport"
  | "seaTransport"
  | "former"
  | "any";
interface Ability {
  id: bigint;
  name: string;
  prerequisite: string;
  cost: bigint;
  role: Mount;
  prefix: string;
  description: string;
}
function ability(
  id: bigint,
  name: string,
  prerequisite: string,
  cost: bigint,
  role: Mount,
  prefix: string,
  description: string,
): Ability {
  return { id, name, prerequisite, cost, role, prefix, description };
}
export const abilities = [
  ability(-1n, "No Special Ability", "", 0n, "any", "", ""),
  ability(
    0n,
    "Super Former",
    "EcoEng2",
    1n,
    "former",
    "Super",
    "Terraform rate doubled",
  ),
  ability(1n, "Deep Radar", "MilAlg", 1n, "any", "", "Sees 2 spaces"),
  ability(
    2n,
    "Cloaking Device",
    "Surface",
    1n,
    "landCombat",
    "Cloaked",
    "Invisible; ignores ZOCs",
  ),
  ability(
    3n,
    "Amphibious Pods",
    "DocInit",
    1n,
    "landCombat",
    "",
    "Attacks from ship",
  ),
  ability(4n, "Drop Pods", "MindMac", 2n, "land", "Drop", "Makes air drops"),
  ability(
    5n,
    "Air Superiority",
    "DocAir",
    1n,
    "combat",
    "",
    "Attacks air units",
  ),
  ability(
    6n,
    "Deep Pressure Hull",
    "Metal",
    1n,
    "sea",
    "Sub",
    "Operates underwater",
  ),
  ability(
    7n,
    "Carrier Deck",
    "Metal",
    1n,
    "seaTransport",
    "Carrier",
    "Mobile airbase",
  ),
  ability(
    8n,
    "AAA Tracking",
    "MilAlg",
    1n,
    "landCombat",
    "AAA",
    "x2 vs. air attacks",
  ),
  ability(
    9n,
    "Comm Jammer",
    "Subat",
    1n,
    "combat",
    "ECM",
    "+50% vs. fast units",
  ),
  ability(
    10n,
    "Antigrav Struts",
    "Gravity",
    1n,
    "any",
    "Grav",
    "+1 movement rate (or +reactor*2 for air)",
  ),
  ability(
    11n,
    "Empath Song",
    "CentEmp",
    2n,
    "combat",
    "Empath",
    "+50% attack vs. psi",
  ),
  ability(
    12n,
    "Polymorphic Encryption",
    "Algor",
    1n,
    "any",
    "Secure",
    "x2 cost to subvert",
  ),
  ability(
    13n,
    "Fungicide Tanks",
    "Fossil",
    1n,
    "former",
    "Fungicidal",
    "Clear fungus at double speed",
  ),
  ability(
    14n,
    "High Morale",
    "Integ",
    1n,
    "combat",
    "Trained",
    "Gains morale upgrade",
  ),
  ability(
    15n,
    "Heavy Artillery",
    "Poly",
    1n,
    "landCombat",
    "",
    "Long-range fire",
  ),
  ability(
    16n,
    "Clean Reactor",
    "BioEng",
    2n,
    "any",
    "Clean",
    "Requires no support",
  ),
  ability(
    17n,
    "Blink Displacer",
    "Matter",
    1n,
    "landCombat",
    "Blink",
    "Bypass base defenses",
  ),
  ability(
    18n,
    "Hypnotic Trance",
    "Brain",
    1n,
    "combat",
    "Trance",
    "+50% defense vs. psi",
  ),
  ability(
    19n,
    "Heavy Transport",
    "Disable",
    1n,
    "transport",
    "Heavy",
    "+50% transport capacity",
  ),
  ability(
    20n,
    "Nerve Gas Pods",
    "Chemist",
    1n,
    "combat",
    "X",
    "Can +50% offense (atrocity)",
  ),
  ability(
    21n,
    "Repair Bay",
    "Metal",
    1n,
    "transport",
    "Repair",
    "Repairs ground units on board",
  ),
  ability(
    22n,
    "Non-Lethal Methods",
    "Integ",
    1n,
    "landCombat",
    "Police",
    "x2 police powers",
  ),
  ability(
    24n,
    "Soporific Gas Pods",
    "Bioadap",
    1n,
    "combat",
    "Gas",
    "-2 enemy morale vs. non-native",
  ),
  ability(
    25n,
    "Dissociative Wave",
    "CentPsi",
    2n,
    "combat",
    "Wave",
    "Fizzles special abilities",
  ),
  ability(
    26n,
    "Marine Detachment",
    "AdapDoc",
    1n,
    "navalCombat",
    "Marine",
    "Capture enemy ships",
  ),
  ability(
    27n,
    "Fuel Nanocells",
    "MatComp",
    1n,
    "air",
    "Nanocell",
    "Increased air range",
  ),
];
export function abilityFor(id: bigint): Ability {
  const match = abilities.find((a) => a.id === id);
  if (!match) throw new Error("Unknown Workshop special ability");
  return match;
}
export function fits(id: bigint, triad: bigint, mode: bigint): boolean {
  const combat = mode < 8n;
  const roles: Record<Mount, boolean> = {
    combat,
    landCombat: triad === 0n && combat,
    navalCombat: triad === 1n && combat,
    land: triad === 0n,
    sea: triad === 1n,
    air: triad === 2n,
    transport: mode === 11n,
    seaTransport: triad === 1n && mode === 11n,
    former: mode === 9n,
    any: true,
  };
  return roles[abilityFor(id).role];
}

/** Locate the source technology column using declared, independent ability
 * prerequisites. This also handles a modified prerequisite on any one row. */
export function installedAbilities(rows?: string[][]) {
  if (!rows?.length) return abilities;
  const votes = new Map<number, number>();
  for (const a of abilities) {
    if (a.id < 0n) continue;
    const r = rows[Number(a.id)];
    const column =
      r?.findIndex((cell, i) => i > 0 && cell.trim() === a.prerequisite) ?? -1;
    if (column >= 0) votes.set(column, (votes.get(column) ?? 0) + 1);
  }
  const strongest = [...votes].sort((a, b) => b[1] - a[1])[0];
  if (!strongest || strongest[1] < 2) return abilities;
  const column = strongest[0];
  return abilities.flatMap((a) => {
    if (a.id < 0n) return [a];
    const r = rows[Number(a.id)];
    if (!r) return [];
    return [
      {
        ...a,
        name: r[0]?.trim() || a.name,
        prerequisite: r[column]?.trim() || "Disable",
      },
    ];
  });
}
