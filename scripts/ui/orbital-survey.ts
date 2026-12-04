// Orthographic view of the current world. Sample valid staggered map tiles
// at the centres of six-pixel screen cells. Coordinates cross GSE as integers.
export function globeSamples(dimensions: { width: bigint; height: bigint }) {
  const columns = Number(dimensions.width);
  const rows = Number(dimensions.height);
  const samples = [];
  const radius = 9.5;
  for (let y = 0; y < 19; y++) {
    const latitude = Math.asin((9 - y) / radius);
    const mapY = Math.min(
      rows - 1,
      Math.floor((0.5 - latitude / Math.PI) * rows),
    );
    for (let x = 0; x < 19; x++) {
      const horizontal = (x - 9) / (radius * Math.cos(latitude));
      if (Math.abs(horizontal) > 1) continue;
      const longitude = Math.asin(horizontal);
      const column = Math.floor(
        (0.5 + longitude / (2 * Math.PI)) * (columns / 2),
      );
      samples.push([x, y, 2 * column + (mapY % 2), mapY].map(BigInt));
    }
  }
  return samples;
}
