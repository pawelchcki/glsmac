// The mode announcement names these three cascades. Keep their primary
// commands bound to the same controls when presenting the shorter lists.
return (menu, child, id, detailed) => {
	let top = 0; let pending = null;
	const hide = (row) => {
		row.el.hide(); if (#is_defined(row.hint) && row.hint != null) { row.hint.hide(); }
	};
	const show = (row) => {
		row.el.top = top + (#is_defined(row.entry.separator) ? menu.item_height / 2 : 0); row.el.show();
		if (#is_defined(row.hint) && row.hint != null) { row.hint.top = top; row.hint.show(); }
		top += menu.item_height;
	};
	for (row of child.rows) {
		const entry = row.entry;
		if (detailed) { show(row); }
		else if (#is_defined(entry.separator)) { hide(row); pending = row; }
		else {
			let primary = false;
			if (id == 'left_menu_map') { primary = entry.source_index <= 7 || entry.source_index == 9 || entry.source_index == 10; }
			if (id == 'left_menu_action') { primary = row.visible && (entry.source_index <= 3 || (entry.source_index >= 9 && entry.source_index <= 17) || entry.source_index >= 26); }
			if (id == 'left_menu_terraform') { primary = #is_defined(entry.terrain_index) && entry.terrain_index <= 5 && row.visible; }
			if (primary) {
				if (pending != null && top > 0) { show(pending); }
				pending = null; show(row);
			} else { hide(row); }
		}
	}
	child.el.height = top + (menu.compact ? 4 : 0);
};
