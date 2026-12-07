interface Operation {
  stage: string;
  sabotage?: { production: string; facilities: string[] } | null;
  research: boolean;
  headquarters: boolean;
  production: string;
  facilities: string[];
  price?: bigint;
}

interface Choice {
  label: string;
  action: string;
}
const row = (label: string, action: string): Choice => ({ label, action });

/** The unavailable rows remain visible at the recorded capital. A command
 * uses the same choices as the popup and rechecks the live target. */
export function choices(s: Operation): Choice[] {
  const gap = s.sabotage ? "   " : " ";
  switch (s.stage) {
    case "mission":
      return [
        row("Infiltrate Datalinks", "infiltrate"),
        row("Procure Research Data", s.research ? "mission" : ""),
        row("Activate Sabotage Virus", "sabotage"),
        row("Drain Energy Reserves", "drain"),
        row("Incite Drone Riots", "riot"),
        row("Assassinate Prominent Researchers", "assassinate"),
        ...(!s.headquarters && s.price !== undefined
          ? [row("Mind Control", "mind")]
          : []),
      ];
    case "defense":
      return [
        row("Abort mission", "close"),
        row("Engage defending Probe Team", "duel"),
      ];
    case "field":
    case "control":
      return [
        row("Abort mission", "close"),
        row(
          "Expend " + String(s.price) + " energy credits (100%, 50%)",
          "capture",
        ),
        ...(s.stage === "field"
          ? [row("Untraceable capture (50%, 0%)", "covert")]
          : []),
      ];
    case "scope":
      return [
        row("Just stir things up in there" + gap + "(100%, 50%)", "widespread"),
        row("Have a specific target in mind" + gap + "(50%, 0%)", "specific"),
      ];
    case "target":
      return [
        ...s.facilities.map((id, index) =>
          row(
            s.sabotage?.facilities[index] ?? id.replaceAll("_", " "),
            "facility/" + id,
          ),
        ),
        ...(s.production
          ? [
              row(
                (s.sabotage?.production ?? s.production.replaceAll("_", " ")) +
                  " (Production)",
                "production",
              ),
            ]
          : []),
        row("Attempt to abort mission", "close"),
      ];
    case "security":
    case "warning":
      return [
        row("Abort mission", "close"),
        row(
          s.headquarters
            ? "Proceed to viral activation" + gap + "(0%, -50%)"
            : "Proceed to viral activation",
          "proceed",
        ),
      ];
    default:
      return [];
  }
}

/** Half of the target treasury reproduces the observed 10 → 5 debit.
 * The recording supplies no odd-balance or multi-base rounding cases. */
export function drain(input: { reserves: bigint }) {
  if (input.reserves < 0n) throw new RangeError("Negative energy reserves");
  return input.reserves / 2n;
}

/** Only the two field infantry quotes are measured. City population and
 * garrison scaling are candidate pricing policy for non-capital bases. */
export function price(input: {
  base: boolean;
  population: bigint;
  garrison: bigint;
  offense: bigint;
  defense: bigint;
  reactor: bigint;
  encrypted: boolean;
}) {
  if (input.base) return 100n * input.population + 25n * input.garrison;
  const equipment =
    (input.offense > 0n ? input.offense : 1n) +
    (input.defense > 0n ? input.defense : 1n);
  return ((7n * equipment * input.reactor) / 2n) * (input.encrypted ? 2n : 1n);
}

/** Candidate opposition policy for Probe-on-Probe contests. The held-Scout
 * and Hunter-Seeker records establish neither contest odds nor a casualty. */
export function winsContest(input: {
  actor: bigint;
  guard: bigint;
  attack_rating: bigint;
  defense_rating: bigint;
  roll: bigint;
}) {
  const power = (morale: bigint, rating: bigint) => {
    const n = 6n + morale + rating;
    return n > 0n ? n : 1n;
  };
  const a = power(input.actor, input.attack_rating),
    d = power(input.guard, input.defense_rating);
  return input.roll * (a + d) < 100n * a;
}

/** The field offer displays 50% success and no chance of team survival. */
export function covertCapture(input: { roll: bigint }) {
  return input.roll < 50n;
}

export function evadesDetection(input: {
  morale: bigint;
  rating: bigint;
  roll: bigint;
}) {
  const advantage = input.morale + input.rating - 1n;
  return advantage > 0n && input.roll < advantage * 10n;
}
