const behavior = #include('./_behavior');
behavior.scenario('navigate the mounted Datalinks article browser', () => {
	const display = #include('./_ui_mocks').display();
	display.ui.get_width = () => { return compact ? 800 : 1024; };
	display.ui.get_height = () => { return compact ? 600 : 768; };
	const body = display.root.panel({}); const popup = #include('../default/ui/parts/game/popup/datalinks');
	let closed = false;
	const pp = {create: (title, width, height, render) => {
		render(body, (result) => { popup.on_hide(); closed = true; });
		return {el: body};
	}};
	pp.ui = display.ui;
	popup.init(pp);
	const definitions = []; const none = 0 - 1;
	for (let i = 0; i < 89; i++) {
		definitions :+ {id: i + 0, name: 'Synthetic ' + #to_string(i), prerequisites: [none, none]};
	}
	// The named technology and two direct edges are declared input for
	// navigation, not a reconstruction of the installed technology tree.
	definitions[80].name = 'Adaptive Doctrine'; definitions[81].name = 'Adaptive Economics';
	definitions[22].name = 'Polymorphic Software'; definitions[17].name = 'Advanced Military Algorithms';
	definitions[80].prerequisites = [22, none]; definitions[17].prerequisites = [80, none];
	const document = {ids: () => { return ['UNITS','CHASSIS','REACTORS','WEAPONS','DEFENSES','ABILITIES','TERRAIN','FACILITIES']; },
		rows: (section) => {
			// A sparse declared catalog exercises the real row-to-article mapping.
			const examples = {UNITS: [8, 'Alien Artifact'], CHASSIS: [6, 'Copter'], REACTORS: [0, 'Fission Plant'],
				WEAPONS: [5, 'Chaos Gun'], DEFENSES: [7, 'Antimatter Plate'], ABILITIES: [8, 'AAA Tracking'],
				TERRAIN: [6, 'Build Mag Tube'], FACILITIES: [28, 'Aerospace Complex']};
			const spec = examples[section]; const rows = [];
			const count = section == 'FACILITIES' ? 102 : spec[0] + 1;
			for (let i = 0; i < count; i++) {
				let name = 'Z ' + section + ' ' + #to_string(i);
				if (i == spec[0]) { name = spec[1] + ''; }
				if (section == 'FACILITIES' && i == 101) { name = 'The Ascent to Transcendence'; }
				rows :+ [name, 'fixture'];
			}
			return rows;
		}};
	const players = [{id: 0, get_faction: () => { return {name: 'Gaia\'s Stepdaughters'}; }}];
	const library = #include('../default/game/datalinks').catalog(document, definitions, players);
	const input = {initial: null}; input.library = library;
	popup.set(input); popup.on_show();
	const click = (name, left) => {
		for (node of body.children) {
			if (node.kind == 'button' && node.text == name && (!#is_defined(left) || node.left == left)) {
				node.emit('click', {}); return;
			}
		}
		throw Error('Missing Datalinks control ' + name);
	};
	const checkpoints = [];
	const record = () => {
		const v = popup.view; const address = #to_string(v.article);
		const entry = library.articles[address];
		const geometry = {}; const categories = [];
		const bounds = (node) => { return [node.left + 0, node.top + 0, node.left + node.width, node.top + node.height]; };
		for (node of body.children) {
			if (node.kind == 'panel' && node.width == 206) { geometry.library = bounds(node); }
			if (node.kind == 'panel' && node.width == 537) { geometry.article = bounds(node); }
			if (node.kind == 'button') {
				if (node.text == 'BACK') { geometry.back = bounds(node); }
				if (node.text == 'EXIT') { geometry.exit = bounds(node); }
				if (node.width == 233) { categories :+ {label: node.text + '', selected: node.active, bounds: bounds(node)}; }
			}
		}
		const state = {article: entry.id + 0, title: #uppercase(entry.title), category: v.category + 0, history: #clone(v.history), capacity: v.slots + 0};
		state.geometry = geometry; state.buttons = categories;
		checkpoints :+ state;
	};
	record();
	if (sweep) {
		for (id of [0,1,2,3,4,5,6,7,15,14,13,12,11,10,9,8]) {
			click(#uppercase(library.categories[id])); record();
		}
	} else {
	click('TECH ADVANCES'); record();
	if (compact) {
		click('▼'); test.assert(popup.view.top == 1); record();
		click('▲'); test.assert(popup.view.top == 0); record();
		click('Adaptive Economics', 33); record();
		click('BACK'); record();
	} else {
		click('Advanced Military Algorithms', 724); record(); click('BACK'); record();
		click('Polymorphic Software', 359); record(); click('BACK'); record();
		click('▼'); record(); click('▲'); record();
	}
	}
	click('EXIT'); test.assert(closed);
	#print('DISCOVERY_STATE|' + #json_text_exact(checkpoints));
});
