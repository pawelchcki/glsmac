import { assertHotseatEntry } from "../generated/hotseat.js";
import type { HotseatDecision } from "../generated/hotseat.js";

/** Only the local form and native verifier receive the password itself. */
export function submitPassword(input: unknown): HotseatDecision {
  assertHotseatEntry(input);
  if (!input.passwordSet && input.entered && !input.verifying)
    return { action: "confirm" };
  if (input.verifying && !input.matches) return { action: "reselect" };
  return { action: "authenticate" };
}
