return (p) => {
	const popup = p.modules.popup; if (popup.is_shown()) { return false; }
	const owner = p.game.get_player().id; const turn = p.game.get_turn();
	const rows = []; const focus = p.modules.bottom_bar.pp.sections.objects_list.selected_tile;
	const width = p.game.get_tm().get_map_width();
	for (base of p.game.get_bm().get_bases()) {
		if (base.get_owner().id == owner) {
			const tile = base.get_tile(); let distance = 0;
			if (focus != null && #is_defined(focus)) {
				const dx = #max(tile.x - focus.x, focus.x - tile.x); const dy = #max(tile.y - focus.y, focus.y - tile.y);
				distance = (#min(dx, width - dx) + dy) / 2;
			}
			rows :+ {id: base.id + 0, name: base.name + '', size: base.get_size(), distance: distance, rank: base.id + 0};
		}
	}
	// The production JS module orders Unicode names and breaks ties by native ID.
	const order = #js_call('game/base-management','locatorOrder',rows);
	for (let i = 0; i < #sizeof(order); i++) { for (row of rows) { if (row.id == order[i]) { row.rank = i; } } }
	popup.set('base_locator', rows);
	popup.show('base_locator', (result) => {
		if ((result != 'ok' && result != 'zoom') || p.game.get_player().id != owner || p.game.get_turn() != turn) { return; }
		const selected = popup.popup_defs.base_locator.selected;
		for (base of p.game.get_bm().get_bases()) {
			if (base.get_owner().id == owner && base.id == selected) {
				if (result == 'zoom') { p.game.select_base(base); } else { p.game.center_tile(base.get_tile()); }
				return;
			}
		}
	});
	return true;
};
