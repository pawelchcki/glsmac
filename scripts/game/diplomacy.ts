import { assertDiplomacyPolicyInput } from "../generated/diplomacy.js";
import type { DiplomacyPolicyResult } from "../generated/diplomacy.js";

/** Bounded negotiation and capital-guard policy, evaluated on the answering
 * faction's directed relationship. Unobserved friction ranges interpolate
 * between the recorded Hive replies. */
export function policy(input: unknown): DiplomacyPolicyResult {
  assertDiplomacyPolicyInput(input);
  const { friction, personality, strategy, status } = input;
  if (
    status < 0n ||
    status > 0xffffffffn ||
    personality < 0n ||
    personality > 2047n ||
    strategy < 0n ||
    strategy > 8191n
  ) {
    throw new Error("Invalid diplomacy policy fields");
  }
  const treaty = (status & 2n) !== 0n;
  const vendetta = (status & 16n) !== 0n;
  const cooperateWithHuman = (personality & 128n) !== 0n;
  const teamUpAgainstHuman = (personality & 64n) !== 0n;
  const disposition =
    friction <= 0n
      ? "Magnanimous"
      : friction <= 2n
        ? "Solicitous"
        : friction >= 9n
          ? "Ambivalent"
          : "Noncommittal";
  return {
    accept_goodwill:
      treaty &&
      !vendetta &&
      !teamUpAgainstHuman &&
      (cooperateWithHuman || friction <= 2n),
    disposition,
    guard_capital: vendetta,
  };
}
