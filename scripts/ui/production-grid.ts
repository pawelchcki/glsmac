/** Client and local geometry of the city Change and Queue pickers. */
export function layout(input: {
  width: bigint;
  height: bigint;
  queue: boolean;
  classic?: boolean;
}) {
  const compact = input.height <= 600n;
  const rows = compact ? 3 : 4;
  const left = (input.width - 680n) / 2n;
  const top = compact ? 0n : (input.height - 638n) / 2n;
  const cards = Array.from({ length: 5 * rows }, (_, index) => {
    const x = 4n + BigInt(index % 5) * 135n;
    const y = 4n + BigInt(Math.floor(index / 5)) * 108n;
    return { x, y, width: 132n, height: 105n };
  });
  const labels = input.queue
    ? ["HELP", "OK", "REPLACE", "INSERT", "DELETE", "CANCEL"]
    : ["HELP", "WORKSHOP", "OK", "CANCEL"];
  const footer = compact ? 332n : 440n;
  const buttons = labels.map((label, index) => ({
    label,
    x: (input.queue ? 31n : 134n) + 103n * BigInt(index),
    y: footer,
    width: 100n,
    height: compact && input.classic && !input.queue ? 19n : 20n,
  }));
  return { left, top, rows: BigInt(rows), cards, buttons, footer };
}
