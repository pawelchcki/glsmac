const order_ui = #include('../unit_order_controller');
// Observed Action source identities. Wording and shortcut hints remain data;
// native order handlers and the existing order controller own all effects.
const commands = [[26, 'unit_sentry'], [29, 'unit_hold'], [30, 'unit_skip_turn']];

return (menu, p) => {
	const root = menu.menus.left_menu;
	const state = {alive: true, pending: null};
	root.el.on('remove', () => { state.alive = false; state.pending = null; });
	// A header switch or closure invalidates presentation completion, while
	// any already queued backend command retains its own authority/lifetime.
	menu.on_close(() => { state.pending = null; });
	if (#is_defined(p.game)) {
		root.el.listen(p.game, 'event_result', (e) => {
			const pending = state.pending;
			if (!state.alive || pending == null) { return; }
			const completion = order_ui.match(pending,e,pending.caller);
			if (!completion.matched) { return; }
			const package_id = #js_package();
			state.pending = null;
			if (completion.succeeded && pending.name == 'unit_unload' && p.game.get_um().has_unit(pending.passenger_id)) {
				const passenger = p.game.get_um().get_unit(pending.passenger_id);
				if (!passenger.boarded && passenger.owner == pending.caller && passenger.get_order() == 'NO_ORDERS') { p.game.select_unit(passenger); }
			}
			if (completion.succeeded && order_ui.close_menu(true,root.is_open,pending.child.is_open,p.modules.popup.is_shown(),package_id)) {
				root.clear_active();
			}
		});
	}
	for (header of menu.headers) {
		if (header.source == 'ACTION') {
			const child_id = header.id;
			for (entry of header.entries) {
				if (entry.only_for_transport == true) {
					entry.open = () => {
						const child = menu.menus[child_id];
						if (!state.alive || state.pending != null || !root.is_open || !child.is_open || p.modules.popup.is_shown()) { return; }
						const ship = p.modules.bottom_bar.pp.sections.object_preview.get_order_unit(false);
						if (ship == null || ship.cargo_count == 0) { return; }
						let first = null;
						for (unit of ship.get_tile().get_units()) {
							if (unit.boarded == true && unit.carrier == ship.vehicle_slot && unit.owner == ship.owner &&
								(first == null || unit.id < first)) { first = unit.id + 0; }
						}
						if (first == null) { return; }
						state.pending = {name:'unit_unload',caller:ship.owner + 0,unit_id:ship.id + 0,passenger_id:first}; state.pending.child = child;
						p.game.event('unit_unload',{unit_id:ship.id + 0});
					};
				} else if (#is_defined(entry.source_index)) {
					for (binding of commands) {
						if (entry.source_index == binding[0]) {
							const command = binding[1];
							entry.open = () => {
								if (!state.alive || state.pending != null || !root.is_open) { return; }
								const child = menu.menus[child_id];
								if (!#is_defined(child) || !child.is_open) { return; }
								if (!#is_defined(p.game) || !#is_defined(p.modules) || #typeof(p.game.get_player) != 'Callable') { return; }
								const bar = p.modules.bottom_bar;
								if (!#is_defined(bar) || !#is_defined(bar.pp) || !#is_defined(bar.pp.sections) || !#is_defined(bar.pp.sections.object_preview)) { return; }
								const preview = bar.pp.sections.object_preview;
								const unit = command == 'unit_skip_turn' ? preview.get_skip_unit() : preview.get_order_unit(false);
								if (unit == null) { return; }
								const pending = {name: command, caller: p.game.get_player().id, unit_id: unit.id + 0};
								pending.child = child; state.pending = pending;
								if (!preview.submit_unit_order(command)) { state.pending = null; }
							};
						}
					}
				}
			}
		}
	}
};
