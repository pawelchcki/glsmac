/** The central cards have a fixed pitch. The roster uses the horizontal space
 * left by the two columns of presets. All coordinates are client pixels. */
export function layout(input: { width: bigint; height: bigint }) {
  const { width, height } = input;
  const x = (width - 539n) / 2n + 1n;
  const y = height > 600n ? height - 600n : 0n;
  const pitch = (width - 304n) / 10n;
  return {
    x,
    y,
    pitch,
    rosterTop: height - 62n,
    presetX: width - 238n,
    presetY: height - (height === 600n ? 169n : 170n),
  };
}

interface Row {
  slot: bigint;
  name: string;
  obsolete: boolean;
}

export function roster(input: {
  faction: bigint;
  rows: Row[];
  selected: bigint;
  center?: bigint;
  offset: bigint;
}) {
  const first = input.faction * 64n;
  const slots = input.rows
    .filter((row) => row.slot < 64n)
    .map((row) => row.slot);
  for (let i = 0n; i < 64n; i++) slots.push(first + i);
  const size = BigInt(slots.length);
  const center = BigInt(slots.indexOf(input.center ?? input.selected));
  const result = [];
  for (let column = 0n; column < 10n; column++) {
    const n = (center + column - 5n + input.offset) % size;
    const slot = slots[Number(n < 0n ? size + n : n)];
    if (slot === undefined) throw new Error("Missing Workshop roster slot");
    const row = input.rows.find((entry) => entry.slot === slot);
    const number = slot - first + 1n;
    let label = `Empty Slot #${String(number)}`;
    if (row) {
      label = slot < 64n ? `* ${row.name}` : `${String(number)}. ${row.name}`;
      if (row.obsolete) label = `Obsolete (${String(number)})`;
    }
    result.push({ slot, label, active: slot === input.selected });
  }
  return result;
}
