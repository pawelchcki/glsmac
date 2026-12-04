// The flat opening shows Scouts leaving east and sweeping alternating rows.
// Terrain legality and encounter resolution belong to the live game adapter.
export function patrolHeading({
  x,
  y,
  homeX,
  homeY,
  width,
}: {
  x: bigint;
  y: bigint;
  homeX: bigint;
  homeY: bigint;
  width: bigint;
}) {
  const east = (x - homeX + width) % width;
  if (east === 0n || east >= width / 2n - 1n) return "E";
  return y < homeY ? "SE" : "NE";
}

export function formerWork({
  road,
  farm,
  forest,
  mine,
  solar,
  industrial,
}: {
  road: boolean;
  farm: boolean;
  forest: boolean;
  mine: boolean;
  solar: boolean;
  industrial: boolean;
}) {
  if (!road) return "road";
  if (mine || solar || forest) return "";
  if (!farm) return "forest";
  return industrial ? "mine" : "solar";
}
