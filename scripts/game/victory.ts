interface MarketInput {
  turn: bigint;
  balance: bigint;
  eligible: boolean;
  active: boolean;
}

// The paired opening at 999/1000 credits establishes this quote. No observed
// prices constrain a formula for larger or more developed economies.
export function market(input: MarketInput) {
  const cost = 1000n;
  const deadline = input.turn + 20n;
  return {
    available:
      input.turn > 0n &&
      input.eligible &&
      !input.active &&
      input.balance >= cost,
    cost,
    deadline,
  };
}
