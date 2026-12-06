/** The central city controls follow the viewport centre. The city footer moves
 * inwards and the tutorial narrows on the small display. Client pixels. */
export function layout(input: { width: bigint; height: bigint }) {
  const centre = input.width / 2n;
  const compact = input.height <= 600n;
  const top = compact ? 0n : (input.height - 638n) / 2n;
  const box = (x: bigint, y: bigint, width: bigint, height: bigint) => ({
    x: centre + x,
    y: top + y,
    width,
    height,
  });
  const tabs = [-194n, -64n, 66n].map((x) => box(x, 234n, 128n, 20n));
  const controls = [
    box(-332n, 8n, 110n, 18n),
    box(-218n, 8n, 110n, 18n),
    box(-105n, 7n, 20n, 20n),
    box(-82n, 8n, 164n, 18n),
    box(85n, 7n, 20n, 20n),
    box(108n, 8n, 110n, 18n),
    box(222n, 8n, 110n, 18n),
  ];
  const footer = compact
    ? [box(-172n, 354n, 178n, 20n), box(10n, 354n, 178n, 20n)]
    : [box(-232n, 449n, 238n, 20n), box(18n, 449n, 238n, 20n)];
  return { top, tabs, controls, footer };
}
