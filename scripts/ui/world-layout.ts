// Unscaled rectangles use a top-left origin and exclusive far edges. Return
// integer values to GSE so they can be passed directly to native UI controls.
type Viewport = { width: bigint; height: bigint };
type Point = { x: bigint; y: bigint };
const box = (left: bigint, top: bigint, width: bigint, height: bigint) => ({
  left,
  top,
  width,
  height,
});

export function slidingMenu() {
  return {
    pitch: 75n,
    // The row panel is 46 high, with its painted face inset six pixels.
    bottom: 9n,
    faceLeft: 14n,
    faceWidth: 287n,
    faceHeight: 34n,
    captionGap: 95n,
  };
}

export function cascade(input: {
  height: bigint;
  index: bigint;
  rows: bigint;
  menuTop: bigint;
  classic?: boolean;
}) {
  const compact = input.height <= 600n;
  const widths = [281n, 283n, 256n, 313n, 278n, 310n, 287n, 335n, 276n];
  const rowHeight = compact ? 14n : 20n;
  const classicHQ = compact && input.classic === true && input.index === 1n;
  const height =
    rowHeight * input.rows + (compact ? (classicHQ ? 2n : 4n) : 0n);
  const expandedWidth = widths[Number(input.index)];
  if (expandedWidth === undefined) throw new RangeError("Invalid menu index");
  const preferred =
    input.menuTop +
    (compact ? (classicHQ ? 14n : 15n) : 16n) +
    input.index * 18n;
  return box(
    compact ? 139n : 140n,
    preferred + height > input.height ? 1n : preferred,
    compact ? (classicHQ ? 287n : 251n) : expandedWidth,
    height,
  );
}

export function hudButtons({
  width,
  height,
  classic,
}: Viewport & { classic?: boolean }) {
  return {
    menu: box(width === 800n && classic ? 10n : 11n, height - 237n, 106n, 14n),
    commlink: box(width - 116n, height - 235n, 106n, 14n),
  };
}

// The pod source canvas includes transparent margins. Offsets are relative to
// the projected HQ, measured at five source frames. Interpolate between those
// anchors; intermediate-frame placement has no measured reference.
const podTrack = [
  [1n, 110n, -180n],
  [7n, 17n, -249n],
  [15n, -78n, -284n],
  [21n, -129n, -269n],
  [27n, -162n, -218n],
] as const;
export function podOrigin({ x, y, frame }: Point & { frame: bigint }) {
  const next = podTrack.findIndex(([i]) => i >= frame);
  const b = next < 0 ? podTrack.length - 1 : Math.max(1, next);
  const [i, ax, ay] = podTrack[b - 1] ?? podTrack[0];
  const [j, bx, by] = podTrack[b] ?? podTrack[4];
  return {
    x: x + ax + ((bx - ax) * (frame - i)) / (j - i),
    y: y + ay + ((by - ay) * (frame - i)) / (j - i),
  };
}

export function fileSelector({ width, height }: Viewport) {
  return {
    outline: box((width - 316n) / 2n, (height - 460n) / 2n, 316n, 390n),
    filename: box(8n, 322n, 300n, 20n),
    ok: box(10n, 348n, 146n, 20n),
    cancel: box(159n, 348n, 147n, 20n),
  };
}

export function citizenChooser({ width, height }: Viewport) {
  const w = width < 621n ? width - 16n : 605n;
  const row = w - 8n;
  const button = (row - 6n) / 2n;
  return {
    window: box((width - w) / 2n, (height - 150n) / 2n, w, 150n),
    title: box(0n, 0n, w, 18n),
    message: box(0n, 28n, w, 43n),
    choices: box(3n, 78n, row, 42n),
    ok: box(4n, 130n, button, 20n),
    cancel: box(4n + button + 6n, 130n, button, 20n),
  };
}

export function multiplayer({ width, role }: { width: bigint; role: boolean }) {
  const compact = width <= 800n;
  return {
    width: (compact ? 342n : 502n) - (role ? 3n : 0n),
    height: role ? (compact ? 162n : 152n) : compact ? 193n : 200n,
  };
}

export function openingLayout({
  width,
  height,
  phase,
}: Viewport & { phase: string }) {
  if (phase === "planetfall") {
    return {
      window: box(width - 627n, height - 207n, 622n, 202n),
      ok: box(10n, 167n, 600n, 20n),
      textTop: 38n,
      textLeft: 11n,
    };
  }
  if (phase === "first-base-name") {
    return {
      window: box((width - 502n) / 2n, (height - 258n) / 2n, 502n, 291n),
      ok: box(10n, 79n, 480n, 20n),
      textTop: 39n,
      textLeft: 14n,
    };
  }
  return {
    window: box(14n, height - 212n, 470n, 200n),
    ok: box(238n, 169n, 222n, 20n),
    tour: box(10n, 169n, 222n, 20n),
    textTop: 18n,
    textLeft: 10n,
  };
}

export function identityLayout({ width, height }: Viewport) {
  return {
    faction: box(width - 552n, height - 223n, 547n, 218n),
    identity: box(width - 687n, height - 119n, 682n, 114n),
    row: box(10n, 38n, 525n, 16n),
    rowPitch: 19n,
  };
}

export function reportLayout({ width, height }: Viewport) {
  const x = (width - 644n) / 2n;
  const bottom = height - 265n;
  return {
    title: box(x, 6n, 644n, 48n),
    list: box(x, 56n, 644n, bottom - 56n),
    tabs: [
      box(3n, 25n, 210n, 20n),
      box(215n, 25n, 212n, 20n),
      box(429n, 25n, 212n, 20n),
    ],
    footer: box(x + 72n, bottom + 4n, 500n, 26n),
    buttons: [box(3n, 3n, 246n, 20n), box(251n, 3n, 246n, 20n)],
    row: box(3n, 3n, 638n, 40n),
  };
}

export function loadSummary({ width, height }: Viewport) {
  return {
    outline: box((width - 634n) / 2n, (height - 258n) / 2n, 633n, 276n),
    title: box(4n, 4n, 625n, 24n),
    portrait: box(5n, 32n, 131n, 157n),
    details: box(141n, 32n, 488n, 49n),
    buttons: [box(11n, 204n, 302n, 20n), box(319n, 204n, 302n, 20n)],
  };
}
