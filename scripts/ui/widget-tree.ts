// Retained registrations for the stock 1024 x 768 first-city interface.
// Normalized identities persist across reordering. No clipping is applied.
import { categoryNames } from "./datalinks.js";
import {
  arrows,
  categoryButtons,
  categoryId,
  channels,
  hudControls,
  layout,
  locks,
} from "./widgets/layout.js";

const screens = [
  "preferences",
  "city",
  "workshop",
  "base-operations",
  "social-engineering",
  "datalinks",
];
export interface WidgetState {
  screen: string;
  detail: boolean;
  picker: boolean;
  pickerSeen: boolean;
  reportSeen: boolean;
  librarySeen: boolean;
  page: string;
  graph: boolean;
  category: number;
  leftLinks: number;
  rightLinks: number;
  choices: string[][];
  selected: string[];
  priority: Record<string, string[]>;
}
export function initial(): WidgetState {
  return {
    screen: "map",
    detail: false,
    picker: false,
    pickerSeen: false,
    reportSeen: false,
    librarySeen: false,
    page: "basic",
    graph: false,
    category: -1,
    leftLinks: 0,
    rightLinks: 0,
    choices: [],
    selected: [],
    priority: {},
  };
}
interface Update {
  state: WidgetState;
  action: string;
  target?: string;
  choices?: string[][];
  models?: (number | bigint)[];
  category?: number | bigint;
  left?: number | bigint;
  right?: number | bigint;
  technology?: boolean;
}

const normalize = (name: string) => name.toLowerCase().replaceAll(" ", "-");

export function update(input: Update): WidgetState {
  // GSE passes frozen values. Keep each session independent and bound the
  // retained ordering to the number of registered sibling identities.
  const s = { ...input.state, priority: { ...input.state.priority } };
  const promote = (owner: string, ...ids: string[]) => {
    s.priority[owner] = [
      ...ids,
      ...(s.priority[owner] ?? []).filter((id) => !ids.includes(id)),
    ];
  };
  const page = (name: string) => {
    s.page =
      name === "game" ? "basic" : name === "audio" ? "audio-visual" : name;
    const ids =
      s.page === "audio-visual"
        ? [
            ...channels.map((c) => c + "-toggle"),
            ...channels.map((c) => c + "-slider"),
          ]
        : [];
    promote(
      "preferences",
      ...[...ids, s.page + "-checkbox-list"].map((id) => "preferences/" + id),
    );
  };
  const target = input.target ?? "";
  switch (input.action) {
    case "open":
      if (!screens.includes(target)) return s;
      s.screen = target;
      promote("map", target);
      if (target === "base-operations") s.reportSeen = true;
      if (target === "social-engineering") {
        s.priority["social-engineering"] = [];
        promote("lower-hud", ...locks, ...arrows);
      }
      if (target === "datalinks") {
        s.librarySeen = true;
        promote(
          "datalinks",
          "datalinks/library",
          "datalinks/exit",
          "datalinks/back",
          "datalinks/article",
        );
        promote("lower-hud", ...categoryButtons, "lower-hud/child-56", "menu");
      }
      break;
    case "close":
      if (s.screen !== target) return s;
      if (target !== "preferences") promote("map", "map/child-1");
      if (target === "social-engineering" || target === "datalinks")
        promote("lower-hud", ...hudControls);
      if (target === "datalinks") {
        promote("datalinks", "datalinks/exit");
        s.graph = false;
      }
      s.picker = false;
      s.screen = "map";
      break;
    case "page":
      page(target);
      break;
    case "picker":
      s.picker = s.screen === "city" && target === "open";
      s.pickerSeen ||= s.picker;
      break;
    case "surface":
      s.detail = target === "detail-map";
      promote("lower-hud", target, target + "-control");
      break;
    case "choices":
      s.choices = (input.choices ?? []).map((row) => row.map(normalize));
      s.selected = s.choices.map(
        (row, i) => row[Number(input.models?.[i] ?? 0)] ?? "",
      );
      break;
    case "policy":
      promote("social-engineering", "social/" + normalize(target));
      break;
    case "category":
      promote("lower-hud", categoryId(Number(input.category)));
      break;
    case "back":
      promote("datalinks", "datalinks/back");
      break;
    case "article": {
      const previous = s.graph;
      s.category = Number(input.category);
      s.graph = input.technology === true;
      s.leftLinks = Number(input.left ?? 0);
      s.rightLinks = Number(input.right ?? 0);
      if (s.graph) {
        promote("lower-hud", "lower-hud/child-38");
        const ids = Array.from(
          { length: s.leftLinks + s.rightLinks },
          (_, i) => "datalinks/technology-link-" + String(i),
        );
        // Link controls belong to the current article and are recreated on navigation.
        s.priority.datalinks = (s.priority.datalinks ?? []).filter(
          (id) => !id.startsWith("datalinks/technology-link-"),
        );
        promote("datalinks", ...ids);
      } else if (previous) promote("datalinks", "datalinks/article");
      break;
    }
  }
  return s;
}

export function snapshot(input: { state: WidgetState; root: string }) {
  const tree = layout(input.state);
  return tree.snapshot(input.root).map((w) => {
    if (w.kind === "datalinks-category-button") {
      const [, col, row] = w.id.split("-").map(Number);
      if (row === undefined || col === undefined)
        throw new Error("Missing Datalinks grid coordinate");
      const category = col === 0 ? row : 15 - row;
      const label = categoryNames()[category];
      if (!label) throw new RangeError("Unknown Datalinks category");
      return {
        ...w,
        column: col,
        row,
        selected: category === input.state.category,
        ...(w.subtree_visible ? { label: label.toUpperCase() } : {}),
      };
    }
    return w;
  });
}

// GSE distinguishes Int from Float. Project pixel coordinates and indices as Int.
export function inspect(input: Parameters<typeof snapshot>[0]) {
  return snapshot(input).map((w) => ({
    ...w,
    ...("column" in w &&
    typeof w.column === "number" &&
    "row" in w &&
    typeof w.row === "number"
      ? { column: BigInt(w.column), row: BigInt(w.row) }
      : {}),
    child_count: BigInt(w.child_count),
    registry_index: w.registry_index === null ? null : BigInt(w.registry_index),
    local_bounds: w.local_bounds.map(BigInt),
    viewport_bounds: w.viewport_bounds.map(BigInt),
  }));
}

export function status(state: WidgetState) {
  const map = layout(state).entry("map").children;
  return {
    slots: Object.fromEntries(map.map((id, index) => [id, BigInt(index)])),
    modal: state.picker || !["map", "city"].includes(state.screen),
    picker: state.picker,
    selected: state.screen === "social-engineering" ? state.selected : [],
  };
}
