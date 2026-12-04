// Layout uses half-open logical pixels. Children can extend outside an owner.
export type Rect = [number, number, number, number];
export interface Widget {
  id: string;
  kind: string;
  parent: string | null;
  local_bounds: Rect;
  local_visible: boolean;
}
export interface Entry extends Widget {
  viewport_bounds: Rect;
  registry_index: number | null;
  child_count: number;
  subtree_visible: boolean;
}

export class Registry {
  private readonly entries = new Map<
    string,
    { widget: Widget; children: string[] }
  >();

  entry(id: string) {
    const entry = this.entries.get(id);
    if (!entry) throw new RangeError(`Unknown widget: ${id}`);
    return entry;
  }

  add(
    id: string,
    parent: string | null,
    kind: string,
    local_bounds: Rect,
    local_visible = false,
  ) {
    if (this.entries.has(id) || (parent !== null && !this.entries.has(parent)))
      throw new Error(`Invalid widget registration: ${id}`);
    this.entries.set(id, {
      widget: { id, parent, kind, local_bounds, local_visible },
      children: [],
    });
    if (parent) this.entry(parent).children.push(id);
  }

  prioritize(owner: string, priority: string[]) {
    const entry = this.entry(owner);
    const children = entry.children;
    entry.children = [
      ...priority.filter((id) => children.includes(id)),
      ...children.filter((id) => !priority.includes(id)),
    ];
  }

  snapshot(root: string) {
    const result: Entry[] = [];
    const visit = (
      id: string,
      x: number,
      y: number,
      shown: boolean,
      index: number | null,
    ) => {
      const { widget: node, children } = this.entry(id);
      const [l, t, r, b] = node.local_bounds;
      const bounds: Rect = [x + l, y + t, x + r, y + b];
      const visible = shown && node.local_visible;
      result.push({
        ...node,
        parent: index === null ? null : node.parent,
        registry_index: index,
        child_count: children.length,
        viewport_bounds: bounds,
        subtree_visible: visible,
      });
      children.forEach((child, slot) => {
        visit(child, bounds[0], bounds[1], visible, slot);
      });
    };
    const boundary = this.entry(root).widget;
    let x = 0;
    let y = 0;
    let owner = boundary.parent;
    while (owner !== null) {
      const ancestor = this.entry(owner).widget;
      x += ancestor.local_bounds[0];
      y += ancestor.local_bounds[1];
      owner = ancestor.parent;
    }
    visit(root, x, y, true, null);
    return result;
  }
}
