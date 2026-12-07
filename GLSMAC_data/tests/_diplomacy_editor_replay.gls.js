// Display event delivery is explicit. The faction roster, opening turn,
// relationship table, edit events, and their acknowledgments use the game.
return (world) => {
	let f = world;
	if (!#is_defined(f)) {
		f = test.natural_startup_fixture(40, 80, 'flat-arid');
		const stock = ['GAIANS', 'HIVE', 'UNIVERSITY', 'MORGANITES', 'SPARTANS', 'BELIEVERS', 'PEACEKEEPERS'];
		#include('./_natural_startup_mechanics')(f, #undefined, stock);
		f.initialize_roster('GAIANS', {factions: stock, human_slot: 0, random_human: false}); f.start_world();
	}
	const game = f.game;
	const view = #include('./_ui_mocks').display();
	const p = {}; p.game = game; p.root = view.root; p.ui = view.ui;
	p.maybe_quit = () => {}; p.process_message = (message) => { throw Error(message); };
	p.glsmac = {load_smac_text: (name, kind) => { return #include('./_ingame_menu_text_fixture')(name, kind); }};
	p.modules = {bottom_bar: {height: 256}};
	const menu = #include('../default/ui/parts/game/menu/menu'); p.modules.menu = menu; menu.init(p);
	const manager = #include('../default/ui/parts/game/popup/popup'); manager.available_popups = ['commlink']; manager.no_sliding = true;
	p.modules.popup = manager; manager.init(p); #include('../default/ui/parts/game/commlink')(p);
	const panel = manager.popup_defs.commlink;
	const click = (node) => { node.emit('click', {}); f.process_events(); };
	const command = (source) => {
		menu.open('left_menu'); menu.open_child('left_menu_scenario');
		for (row of menu.menus.left_menu_scenario.items) { if (row.entry.source_index == source) { click(row.el); return; } }
		throw Error('Unknown Scenario menu command');
	};
	const join = (list) => { let out = ''; for (item of list) { out += (out == '' ? '' : ',') + #uppercase(item); } return out; };
	f.menu_action = command;
	f.button = (label) => { click(view.find('button', 'text', label)); };
	f.row = (index) => { click(panel.rows[index]); };
	f.toggle = (i) => {
		const item = panel.model.checks[i];
		click(view.find('button', 'text', (item.checked ? '[X]   ' : '[  ]   ') + item.label));
	};
	f.drawer = () => { if (menu.menus.right_menu.is_open) { menu.close('right_menu'); } else { menu.show_commlink(); } };
	f.inspect = (field) => {
		if (field == 'control_selection') { return #to_string(panel.selected); }
		if (field == 'modal') { return #to_string(panel.active == true); }
		if (field == 'control_count') { return #to_string(#sizeof(panel.rows)); }
		if (field == 'title') { return #uppercase(panel.header.text); }
		if (field == 'selected') { return #uppercase(panel.rows[panel.selected].text); }
		if (field == 'rows') { const rows = []; for (r of panel.rows) { rows :+ (r.text + ''); } return join(rows); }
		if (field == 'labels') { const names = []; for (c of panel.model.checks) { names :+ (c.label + ''); } return join(names); }
		if (field == 'checks') { let bits = ''; for (c of panel.model.checks) { bits += c.checked ? '1' : '0'; } return bits; }
		if (field == 'contacts') {
			const rows = []; for (r of menu.menus.right_menu.controls.children) {
				if (r.kind == 'button' && r.text != 'Council' && r.text != 'Report') { rows :+ (r.text + ''); }
			}
			return join(rows);
		}
		throw Error('Unknown editor observation');
	};
	return f;
};
