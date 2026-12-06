const mocks = #include('./_ui_mocks');
const editor = #include('../default/ui/parts/game/workshop/editor');
return (tech, factor, difficulty, edition) => {
	const technologies = #typeof(tech) == 'Array' ? tech : [tech];
	const f = {}; const view = mocks.display(); f.view = view; view.ui.get_width = () => { return 800; };
	view.ui.get_height = () => { return 600; };
	const game = mocks.events(); f.game = game; const store = {saved: null, events: [], closed: 0};
	f.store = store;
	const player = {id: 0, get_workshop: () => { return store.saved; }, get_mineral_row_cost: () => { return #typeof(factor) == 'Int' ? factor : 8; },
		get_difficulty_level: () => { return #typeof(difficulty) == 'String' ? difficulty : 'Citizen'; }};
	game.get_player = () => { return player; }; game.get_turn = () => { return 1; };
	game.get = (name) => {
		if (name == 'technologies_initialized') { return true; }
		if (name == 'technology_rules') {
			const rows = []; for (token of technologies) { rows :+ {id: #sizeof(rows), token: token + ''}; } return rows;
		}
		if (name == 'starting_unit_rules') { return []; }
		return null;
	};
	game.technologies = {has_tech: (id, faction) => { return true; }};
	game.event = (name, data) => {
		store.events :+ name;
		if (data.action == 'apply') {
			store.saved = #js_call('game/workshop', 'apply', {state: data.expected, draft: data.draft, technologies: technologies}).state;
		}
		game.emit('event_result', {name: name, data: {action: data.action, workshop_request: data.workshop_request}, caller: 0, success: true});
	};
	const p = {}; p.game = game; p.ui = view.ui;
	p.glsmac = {config:{}};
	if (#is_defined(edition)) { p.glsmac.config['ui-edition'] = edition; }
	f.open = (choice) => { return editor(p, () => { return true; }, () => { store.closed = store.closed + 1; }, choice); };
	f.click = (label) => { view.find('button', 'text', label).emit('click', {}); };
	return f;
};
