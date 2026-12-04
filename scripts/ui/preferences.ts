// Stock same-process preferences. Checkbox edits share one draft across tabs.
// The volume controls update the mixer as the user moves them.
const pages: Record<string, readonly (readonly [string, boolean])[]> = {
  game: [
    ["TUTORIAL MESSAGES.", true],
    ["DESIGN UNITS AUTOMATICALLY.", true],
    ["AUTO-PRUNE OBSOLETE UNITS (RECOMMENDED).", true],
    ["MOUSE AT EDGE SCROLLS VIEW.", true],
    ["AUTOSAVE EACH TURN.", true],
    ["PAUSE AT END OF TURN.", false],
    ["MOVE ENEMY/NEUTRAL PIECES QUICKLY.", false],
    ["MOVE ALLIED PIECES QUICKLY.", false],
  ],
  advanced: [
    ["RADIO BUTTONS SELECT WITH SINGLE CLICK.", false],
    ["CLICK ON UNIT ALWAYS CANCELS ORDERS.", false],
    ["CONFIRM ODDS BEFORE ATTACKING.", false],
    ["PAUSE AFTER EVERY BATTLE.", false],
    ["FAST BATTLE RESOLUTION.", false],
    ["MOVE UNITS WITH ORDERS QUICKLY.", true],
    ["MOVE ALL UNITS QUICKLY.", false],
    ["DON'T CENTER ON UNITS WITH ORDERS.", false],
    ["ZOOM-TO-BASE DOESN'T RECENTER MAP.", false],
    ["DETAILED MAIN MENUS.", true],
    ["DETAILED RIGHT-CLICK MENUS.", false],
    ["RIGHT-CLICK POPS UP MENU.", true],
  ],
  warning: [
    ["STOP FOR NEW FACILITIES BUILT.", true],
    ["STOP FOR NON-COMBAT UNITS BUILT.", false],
    ["STOP FOR COMBAT UNITS BUILT.", false],
    ["STOP FOR PROTOTYPES COMPLETED.", false],
    ["STOP FOR ITEMS BUILT BY GOVERNORS/QUEUES.", false],
    ["STOP FOR DRONE RIOTS.", true],
    ["STOP FOR END OF DRONE RIOTS.", false],
    ["STOP FOR GOLDEN AGE.", true],
    ["STOP FOR END OF GOLDEN AGE.", false],
    ["STOP FOR NUTRIENT LOW.", true],
    ["STOP FOR BUILD ORDERS OUT OF DATE.", true],
    ["STOP FOR POPULATION LIMIT REACHED.", false],
    ["STOP FOR DELAY IN TRANSCENDENCE.", false],
  ],
  "warning-continuation": [
    ["STOP FOR STARVATION.", true],
    ["STOP FOR MINERAL SHORTAGES.", true],
    ["STOP FOR ENERGY SHORTAGES.", true],
    ["STOP FOR RANDOM EVENTS.", true],
  ],
  automation: [
    ["AIR UNITS RETURN HOME WHEN REACH LIMIT OF FUEL RANGE.", true],
    ["AUTOMATED FORMERS CAN PLANT FORESTS.", true],
    ["AUTOMATED FORMERS CAN RAISE/LOWER TERRAIN.", false],
    ["AUTOMATED FORMERS CAN BUILD CONDENSERS, BOREHOLES, ETC.", true],
    ["AUTOMATED FORMERS CAN REMOVE FUNGUS.", true],
    ["AUTOMATED FORMERS CAN BUILD SENSORS.", true],
    ["AUTOMATED FORMERS CAN BUILD ROADS AND TUBES.", true],
    ["CANCEL MOVEMENT ORDERS WHEN SPOT UNITS W/ PACT.", false],
    ["CANCEL MOVEMENT ORDERS WHEN SPOT UNITS W/ TREATY.", true],
    ["CANCEL MOVEMENT ORDERS WHEN SPOT UNITS W/ TRUCE.", true],
    ["CANCEL MOVEMENT ORDERS WHEN SPOT UNITS W/ VENDETTA.", true],
    ["DO NOT CANCEL FOR UNITS OF DIFFERENT CLASS (LAND/SEA/AIR).", false],
    ["WAKE PASSENGERS WHEN TRANSPORT REACHES LAND.", true],
    ["ALWAYS INVESTIGATE MONOLITH.", false],
  ],
  map: [
    ["SHOW FOG OF WAR.", false],
    ["SHOW MAP GRID.", true],
    ["SHOW MAP GRID IN OCEAN SQUARES.", false],
    ["SHOW BASE GRID.", false],
    ["SHOW BASE NAMES.", true],
    ["SHOW PRODUCTION WITH BASE NAMES.", true],
    ["SHOW FLATTENED TERRAIN.", false],
    ["SHOW GO-TO PATH WHEN UNIT ACTIVE.", true],
  ],
  audio: [
    ["VOICEOVERS STOP WHEN POPUP CLOSED.", true],
    ["SECRET PROJECT MOVIES.", true],
    ["INTERLUDES.", true],
    ["MONUMENTS.", true],
    ["MAP ANIMATIONS.", true],
    ["SLIDING WINDOWS.", true],
    ["SLIDING SCROLLBARS.", true],
    ["WHOLE UNIT BLINKS.", false],
  ],
};

export function rows(page: string) {
  const pageRows = pages[page];
  if (!pageRows) throw new RangeError("Unknown preferences page");
  return pageRows.map(([label, checked]) => ({ label, checked }));
}

export function defaults() {
  return Object.fromEntries(Object.values(pages).flat());
}

export function layout(input: { width: bigint; height: bigint }) {
  const compact = input.height <= 600n;
  return {
    left: (input.width - 700n) / 2n,
    top: compact ? 0n : (input.height - 468n) / 2n,
    footer: compact ? 264n : 314n,
    audio: compact ? 238n : 288n,
  };
}

export function gamma(hundredths: bigint) {
  const exponent = Number(hundredths) / 100;
  if (exponent <= 0 || !Number.isFinite(exponent))
    throw new RangeError("Invalid gamma");
  // The recorder samples columns 1, 56, 106, 156, 226 and 232.
  // Interpolate between samples in the measured interval. Continue the
  // curve from the adjusted ramp for settings beyond the measured interval.
  const shades = Array.from({ length: 236 }, (_, i) => {
    const increment = Math.min(1, Math.max(0, (i - 1) / 55));
    const adjusted = i + increment;
    const value =
      exponent <= 1
        ? 255 * (i / 255) ** (1 / exponent)
        : exponent <= 1.01
          ? i + (exponent - 1) * 100 * increment
          : 255 * (adjusted / 255) ** (1.01 / exponent);
    return BigInt(Math.round(value));
  });
  return { label: exponent.toFixed(6), shades };
}
