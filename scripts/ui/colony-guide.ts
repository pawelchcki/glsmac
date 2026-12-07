/** The two tutorial topics have independent dismissal lifetimes. */
export function topic(input: {
  spent: boolean;
  nearbyNutrient: boolean;
  colonyDisabled: boolean;
  nutrientSeen: boolean;
}) {
  if (input.spent) {
    return input.nearbyNutrient && !input.nutrientSeen ? "nutrient" : "";
  }
  return input.colonyDisabled ? "" : "colony";
}

export function layout(input: { viewportWidth: bigint; nutrient: boolean }) {
  const maxWidth = input.nutrient ? 672n : 614n;
  const available = input.viewportWidth - 36n;
  const width = available < maxWidth ? available : maxWidth;
  const buttonWidth = input.nutrient ? width - 14n : (width - 20n) / 2n;
  return {
    width,
    inset: input.nutrient ? 106n : 0n,
    buttonWidth,
    closeLeft: input.nutrient ? 6n : width - buttonWidth - 8n,
  };
}
