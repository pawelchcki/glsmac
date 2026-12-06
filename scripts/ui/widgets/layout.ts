import { Registry } from "./registry.js";
import type { Rect } from "./registry.js";
import type { WidgetState } from "../widget-tree.js";

export const hudControls = [
  "world-map",
  "detail-map-control",
  "world-map-control",
  "commlink",
  "menu",
  "information-control",
  "message-control",
];
export const channels = ["music", "sfx", "voice", "main"];
export const locks = ["labs-lock", "psych-lock", "economy-lock"];
export const arrows = [
  "psych-increase",
  "psych-decrease",
  "labs-increase",
  "labs-decrease",
  "economy-increase",
  "economy-decrease",
];
export const categoryId = (n: number) =>
  `category-${n < 8 ? "0" : "1"}-${String(n < 8 ? n : 15 - n)}`;
export const categoryButtons = Array.from({ length: 16 }, (_, i) =>
  categoryId(15 - i),
);
const box = (x: number, y: number, w: number, h: number): Rect => [
  x,
  y,
  x + w,
  y + h,
];

function preferences(g: Registry, s: WidgetState) {
  const page = s.page;
  const add = (
    id: string,
    x: number,
    y: number,
    w: number,
    h: number,
    visible = true,
    kind = "flat-button",
    owner = "preferences",
  ) => {
    g.add("preferences/" + id, owner, kind, box(x, y, w, h), visible);
  };
  const list = (name: string, h: number) => {
    add(
      name + "-checkbox-list",
      256,
      10,
      457,
      h,
      page === name,
      "checkbox-list",
    );
  };
  list("basic", 376);
  add("ok", 33, 337, 214, 20);
  add("cancel", 33, 360, 214, 20);
  add("restore-defaults", 33, 314, 214, 20);
  add("more", 256, 360, 214, 20, page.startsWith("warning"));
  channels.forEach((name, i) => {
    add(name + "-toggle", 259, 356 - 22 * i, 120, 20, page === "audio-visual");
  });
  channels.forEach((name, i) => {
    const id = name + "-slider";
    add(
      id,
      382,
      354 - i * 22,
      328,
      20,
      page === "audio-visual",
      "volume-scroll",
    );
    add(
      id + "-right",
      308,
      0,
      20,
      20,
      true,
      "flat-button",
      "preferences/" + id,
    );
    add(id + "-left", 0, 0, 20, 20, true, "flat-button", "preferences/" + id);
  });
  list("map", 376);
  list("warning-continuation", 281);
  list("warning", 321);
  list("audio-visual", 281);
  list("automation", 376);
  list("advanced", 376);
  add("gamma-correction", 33, 164, 214, 20);
  ["map", "audio-visual", "automation", "warning", "advanced", "basic"].forEach(
    (tab, i) => {
      add(tab + "-tab", 33, 120 - i * 22, 214, 20);
    },
  );
}

function city(g: Registry, s: WidgetState) {
  const shown = s.screen === "city";
  const add = (id: string, x: number, y: number, w: number, h = 20) => {
    g.add(
      "city/" + id,
      "city",
      "flat-button",
      box(x, y, w, h),
      shown && id !== "hidden-city-button",
    );
  };
  if (s.pickerSeen) {
    g.add(
      "production-picker",
      "city",
      "production-window",
      box(0, 0, 758, 490),
      s.picker,
    );
    ["help", "workshop", "ok", "cancel"].forEach((id, i) => {
      g.add(
        "picker/" + id,
        "production-picker",
        "flat-button",
        box(157 + i * 103, 440, 100, 20),
        true,
      );
    });
    if (s.picker)
      g.add("picker-companion", "city", "native-win", box(23, 0, 712, 490));
  }
  add("hidden-city-button", 569, 231, 124);
  add("governor-conquer", 584, 7, 112);
  add("governor-build", 470, 7, 112);
  add("governor-next", 448, 7, 20);
  add("governor", 280, 7, 166);
  add("governor-previous", 258, 7, 20);
  add("governor-discover", 144, 7, 112);
  add("governor-explore", 30, 7, 112);
  ["psych-tab", "support-tab", "resource-tab"].forEach((id, i) => {
    add(id, 429 - i * 130, 234, 128);
  });
  add("rename", 131, 449, 238);
  add("ok", 381, 449, 238);
}

function datalinks(g: Registry, s: WidgetState) {
  const shown = s.screen === "datalinks";
  const add = (
    id: string,
    kind: string,
    bounds: Rect,
    visible = false,
    owner = "datalinks",
  ) => {
    g.add("datalinks/" + id, owner, kind, bounds, visible);
  };
  const scroll = (owner: string, x: number, h: number, visible: boolean) => {
    const id = owner + "-scroll";
    add(id, "scrollbar", box(x, 0, 20, h), visible, "datalinks/" + owner);
    add(
      id + "-down",
      "flat-button",
      box(0, h - 20, 20, 20),
      true,
      "datalinks/" + id,
    );
    add(id + "-up", "flat-button", box(0, 0, 20, 20), true, "datalinks/" + id);
  };
  add("quote", "text-window", box(245, 257, 519, 198));
  scroll("quote", 499, 198, false);
  add("article", "text-window", box(242, 39, 525, 419), shown && !s.graph);
  scroll("article", 505, 419, false);
  add("back", "flat-button", box(152, 472, 246, 20), shown);
  add("exit", "flat-button", box(402, 472, 246, 20), shown);
  add(
    "library",
    "list-window",
    s.librarySeen ? box(0, 0, 174, 426) : box(33, 32, 194, 426),
    shown,
  );
  if (s.librarySeen) scroll("library", 174, 426, true);
  if (shown && s.graph) {
    // Registration visits the right column, then the left, each bottom-to-top.
    let index = 0;
    for (const [x, count] of [
      [612, s.rightLinks],
      [247, s.leftLinks],
    ] as const) {
      for (let row = count - 1; row >= 0; row--) {
        add(
          "technology-link-" + String(index++),
          "technology-link",
          box(x, 159 + 56 * row - 28 * (count - 1), 150, 40),
          true,
        );
      }
    }
  }
}

function social(g: Registry, s: WidgetState) {
  if (s.screen !== "social-engineering") return;
  const add = (id: string, x: number, y: number, w: number) => {
    g.add(
      "social/" + id,
      "social-engineering",
      "flat-button",
      box(x, y, w, 20),
      true,
    );
  };
  add("ok", 154, 314, 162);
  add("reset", 319, 314, 162);
  [
    "research",
    "industry",
    "probe",
    "planet",
    "growth",
    "police",
    "morale",
    "support",
    "effic",
    "economy",
  ].forEach((factor, i) => {
    add("rating-" + factor, 628, 227 - i * 22, 143);
  });
  add("cancel", 484, 314, 162);
  // Policy choices register in reverse row and column order.
  for (const [category, row] of Array.from(s.choices.entries()).reverse()) {
    for (let choice = row.length - 1; choice >= 0; choice--) {
      const name = row[choice];
      if (name) add(name, 29 + 148 * choice, 29 + 73 * category, 146);
    }
  }
}

function upper(g: Registry, s: WidgetState) {
  const root = (id: string, kind: string, bounds: Rect) => {
    g.add(id, "map", kind, bounds, s.screen === id);
  };
  g.add("map", null, "map-main-window", box(0, 0, 1024, 555), true);
  root("preferences", "preferences-window", box(162, 150, 778, 390));
  preferences(g, s);
  g.add(
    "map/child-1",
    "map",
    "native-win",
    box(160, 485, 704, 56),
    s.screen === "map" || s.screen === "preferences",
  );
  g.add(
    "map/child-1/child-0",
    "map/child-1",
    "native-win",
    box(684, 0, 20, 56),
  );
  for (const i of [0, 1])
    g.add(
      "map/child-1/child-0/child-" + String(i),
      "map/child-1/child-0",
      "native-win",
      box(0, 36 - 36 * i, 20, 20),
      true,
    );
  root("social-engineering", "social-window", box(111, 201, 833, 354));
  social(g, s);
  root("base-operations", "base-operations-window", box(164, 3, 728, 553));
  if (s.reportSeen) {
    const report = "base-operations";
    const shown = s.screen === report;
    const rects: Rect[] = [
      [0, 0, 32, 300],
      [101, 474, 595, 494],
      [349, 28, 667, 48],
      [29, 28, 347, 48],
      [455, 28, 667, 48],
      [241, 28, 453, 48],
      [29, 28, 239, 48],
      [349, 507, 595, 527],
      [101, 507, 347, 527],
    ];
    rects.slice(0, shown ? 9 : 7).forEach((rect, i) => {
      g.add(
        report + "/child-" + String(i),
        report,
        "native-win",
        rect,
        shown && i >= 4,
      );
    });
    for (const i of [0, 1])
      g.add(
        report + "/child-0/child-" + String(i),
        report + "/child-0",
        "native-win",
        box(0, 268 - 268 * i, 32, 32),
        true,
      );
  }
  root("map/child-4", "native-win", box(178, 105, 700, 450));
  root("workshop", "design-window", box(216, 168, 623, 387));
  const workshopButtons = [
    ["rename", 135],
    ["done", 27],
    ["cancel", 459],
    ["upgrade", 351],
    ["obsolete", 243],
    ["child-5", 351],
    ["retire", 459],
    ["child-7", 135],
    ["apply", 27],
  ] as const;
  workshopButtons.forEach(([id, x], i) => {
    g.add(
      "workshop/" + id,
      "workshop",
      "flat-button",
      box(x, i < 5 ? 347 : 321, 105, 20),
      s.screen === "workshop" && !id.startsWith("child-"),
    );
  });
  root("city", "base-window", box(149, 65, 758, 490));
  city(g, s);
  root("datalinks", "content-window", box(112, 30, 832, 525));
  datalinks(g, s);
  root("map/child-8", "native-win", box(0, 0, 150, 300));
  root("map/child-9", "native-win", box(0, 0, 1024, 555));
}

function lower(g: Registry, s: WidgetState) {
  const hud = "lower-hud";
  g.add(hud, null, "main-interface", box(0, 511, 1024, 257), true);
  const library = s.screen === "datalinks";
  const socialOpen = s.screen === "social-engineering";
  const add = (
    id: string,
    bounds: Rect,
    kind = "flat-button",
    visible = false,
  ) => {
    g.add(id, hud, kind, bounds, visible);
  };
  const normal = !library && !socialOpen;
  add("world-map", box(780, 88, 239, 119), "world-window", normal && !s.detail);
  const controls: [string, Rect][] = [
    ["detail-map-control", [960, 214, 1014, 246]],
    ["world-map-control", [904, 214, 958, 246]],
    ["commlink", [908, 22, 1014, 36]],
    ["menu", [11, 20, 117, 34]],
    ["information-control", [734, 143, 754, 163]],
    ["message-control", [734, 75, 754, 95]],
  ];
  for (const [id, rect] of controls) {
    add(id, rect, "flat-button", normal);
  }
  locks.forEach((id, i) => {
    add(id, box(516 - i * 251, 228, 24, 14), "check-button", socialOpen);
  });
  const child = (n: number, rect: Rect, kind = "flat-button") => {
    add(hud + "/child-" + String(n), rect, kind);
  };
  child(10, box(514, 207, 242, 20));
  child(11, box(785, 214, 116, 32));
  child(12, box(269, 207, 242, 20));
  child(13, box(748, 199, 12, 42));
  child(14, box(12, 199, 12, 42));
  for (let i = 0; i < 14; i++)
    child(15 + i, box(i < 7 ? 901 : 786, 225 - 23 * (i % 7), 112, 21));
  child(29, box(708, 117, 48, 48));
  child(30, box(708, 117, 48, 48));
  child(31, box(139, 225, 98, 20));
  child(32, box(139, 203, 98, 20));
  child(33, box(736, 73, 20, 35));
  child(34, box(269, 73, 20, 35));
  child(35, box(143, 63, 95, 20));
  child(36, box(886, 357, 138, 156), "native-win");
  g.add(
    hud + "/child-36/child-0",
    hud + "/child-36",
    "flat-button",
    box(10, 117, 121, 18),
  );
  add(
    "detail-map",
    box(780, 88, 239, 119),
    "detail-map-window",
    normal && s.detail,
  );
  const text = hud + "/child-38";
  const scroll = text + "/child-0";
  add(text, box(265, 69, 495, 162), "native-win", library && s.graph);
  g.add(scroll, text, "native-win", box(475, 0, 20, 162));
  for (const i of [0, 1])
    g.add(
      scroll + "/child-" + String(i),
      scroll,
      "flat-button",
      box(0, 142 - 142 * i, 20, 20),
      true,
    );
  for (let i = 15; i >= 0; i--) {
    const row = i < 8 ? i : 15 - i;
    add(
      categoryId(i),
      box(i < 8 ? 8 : 783, 59 + 24 * row, 233, 22),
      "datalinks-category-button",
      library,
    );
  }
  child(55, box(269, 73, 455, 92), "native-win");
  child(56, box(0, 343, 139, 168), "native-win");
  for (let i = 0; i < 6; i++)
    child(
      57 + i,
      box(522 - 25 * Math.floor(i / 3), 132 - 25 * (i % 3), 24, 24),
    );
  for (let i = 0; i < 25; i++)
    child(
      63 + i,
      box(445 - 44 * Math.floor(i / 5), 148 - 19 * (i % 5), 43, 18),
    );
  child(88, box(748, 199, 12, 42));
  child(89, box(244, 199, 12, 42));
  child(90, box(143, 199, 12, 42));
  child(91, box(734, 100, 20, 38));
  if (socialOpen) {
    for (const id of arrows) {
      const col = id.startsWith("economy") ? 0 : id.startsWith("psych") ? 1 : 2;
      add(
        id,
        box(14 + 251 * col + (id.endsWith("increase") ? 222 : 0), 198, 20, 20),
        "flat-button",
        true,
      );
    }
  }
}

export function layout(s: WidgetState) {
  const tree = new Registry();
  upper(tree, s);
  lower(tree, s);
  for (const [owner, order] of Object.entries(s.priority))
    tree.prioritize(owner, order);
  return tree;
}
