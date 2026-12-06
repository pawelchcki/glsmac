const behavior = #include('./_behavior');
const fixture = #include('./_design_workshop_ui_fixture');

behavior.scenario('Workshop compact and full size geometry and cyclic roster projection', () => {
	test.assert(#js_call('tests/workshop-ui', 'run', null) == 7);
});
behavior.scenario('cityless compact Workshop edits and cancels equipment without a game command', () => {
	const f = fixture('Ecology'); const s = f.open();
	const weapon = f.view.find('button', 'text', 'WEAPON');
	test.assert(weapon.left == 131 && weapon.top == 98 && weapon.width == 105);
	test.assert(s.actions.left == 104 && s.actions.top == 0 && s.actions.width == 623 && s.actions.height == 387);
	const actions = s.actions.children;
	test.assert(#sizeof(actions) == 9 && actions[0].text == 'RENAME' && actions[1].text == 'DONE' && actions[2].text == 'CANCEL' &&
		actions[3].text == 'UPGRADE' && actions[4].text == 'OBSOLETE' && !actions[5].visible && actions[6].text == 'RETIRE' &&
		!actions[7].visible && actions[8].text == 'APPLY');
	f.click('WEAPON'); test.assert(s.modal != null);
	f.click('COLONY MODULE'); test.assert(s.modal == null && s.draft.weapon == 17 && s.preview().rows * s.factor == 24);
	f.click('CANCEL'); test.assert(f.store.saved == null && f.store.events == [] && f.store.closed == 1);
});
behavior.scenario('Done accepts a new Laser draft and reopening selects the next free slot', () => {
	const f = fixture('Physic'); const s = f.open();
	test.assert(s.draft.slot == 64 && s.draft.weapon == 1 && s.preview().name == 'Laser Squad');
	f.click('DONE');
	test.assert(f.store.events == ['workshop_design'] && f.store.saved.designs[4].name == 'Laser Squad' && s.closed);
	const again = f.open();
	test.assert(again.draft.slot == 65 && again.draft.weapon == 0);
	f.click('1. Laser Squad'); test.assert(again.draft.slot == 64);
	f.click('CANCEL');
});
behavior.scenario('Rename of an intrinsic draft warns before selecting the existing Scout Patrol', () => {
	const f = fixture('Ecology'); const s = f.open();
	f.click('RENAME'); const input = f.view.find('input', 'value', 'Scout Infantry'); input.value = 'Trace Scout';
	f.click('OK'); test.assert(s.draft.name == 'Trace Scout');
	f.click('APPLY'); test.assert(s.modal != null && f.store.events == []);
	f.click('OK'); test.assert(s.draft.slot == 2 && s.preview().name == 'Scout Patrol' && f.store.events == []);
	f.click('CANCEL');
});


behavior.scenario('the live city Workshop control opens the editor and Done returns to the original production focus', () => {
	const f = #include('./_unit_workshop_fixture')();
	const player = {id: 0, get_workshop: () => { return null; }, get_mineral_row_cost: () => { return 10; }};
	f.game.get_player = () => { return player; };
	const prior = f.game.get;
	f.game.get = (name) => {
		if (name == 'technologies_initialized') { return true; }
		if (name == 'technology_rules') { return [{id: 1, token: 'Ecology'}]; }
		if (name == 'workshop_rules') { return null; }
		return prior(name);
	};
	f.game.technologies = {has_tech: (id, faction) => { return true; }};
	f.change(); f.pick('FORMERS'); f.workshop();
	const s = f.screen.design_editor;
	test.assert(s != null && s.draft.slot == 1 && s.preview().name == 'Formers');
	f.view.find('button', 'text', 'WEAPON').emit('click', {});
	f.view.find('button', 'text', 'COLONY MODULE').emit('click', {});
	f.view.find('button', 'text', 'APPLY').emit('click', {});
	test.assert(s.draft.slot == 0 && s.preview().name == 'Colony Pod');
	f.view.find('button', 'text', 'DONE').emit('click', {});
	test.assert(f.screen.design_editor == null && f.screen.production_choices.value == 'FORMERS' && f.state.events == []);
	f.screen.hide_production_selection();
});

behavior.scenario('cityless U and the installed HQ command open the same Workshop, with tour offered once', () => {
	const f = fixture('Ecology'); const p = {}; p.game = f.game; p.ui = f.view.ui; p.root = f.view.root;
	const owner = {}; owner.el = p.root.panel({}); owner.is_open = true;
	const menu = {selected_unit_id: null, close_all: () => {}};
	menu.menus = {left_menu_hq: {is_open: true}}; menu.menus.left_menu = owner;
	menu.headers = [{source: 'HQ', id: 'left_menu_hq', entries: [{label: 'Design Workshop...', shortcut: 'U'}]}];
	p.modules = {popup: {is_shown: () => { return false; }}}; p.modules.menu = menu;
	p.game.is_started = () => { return true; }; p.game.is_turn_complete = (id) => { return false; };
	p.modules.workshop = #include('../default/ui/parts/game/workshop/workshop'); p.modules.workshop.init(p);
	#include('../default/ui/parts/game/map_shortcuts')(p);
	#include('../default/ui/parts/game/menu/workshop_orders')(menu, p);
	test.assert(p.root.emit('keydown', {code: 'U', modifiers: {}}));
	f.click('CONTINUE'); f.click('CANCEL'); test.assert(#sizeof(f.view.live('window')) == 0);
	menu.headers[0].entries[0].open(); test.assert(#sizeof(f.view.live('window')) == 1);
	f.click('CANCEL'); owner.el.remove(); test.assert(#sizeof(f.view.live('window')) == 0);
});

behavior.scenario('waiting orders and full hurry payment use their owning city and default decline is inert', () => {
	const f = #include('./_unit_workshop_fixture')(); const screen = f.screen;
	screen.base.get_production_queue = () => { return ['COLONY_POD']; };
	screen.base.workshop_hurry_quote = () => { return {cost: 44, credits: 84, minerals: 2, project: 'FORMERS'}; };
	const requests = []; f.game.event = (name, data) => {
		test.assert(data.base.id == f.base.id && data.turn_id == 1); requests :+ name;
		if (name == 'set_base_production_queue') { test.assert(data.previous == ['COLONY_POD'] && data.queue == ['COLONY_POD', 'FORMERS']); }
		if (name == 'workshop_hurry') { test.assert(data.expected.cost == 44 && data.expected.credits == 84); }
	};
	screen.show_queue();
	const list = f.view.find('choicelist', 'value', 'COLONY_POD'); list.value = 'FORMERS'; list.emit('select', {});
	f.view.find('button', 'text', 'INSERT').emit('click', {});
	const w = f.view.live('window'); w[#sizeof(w) - 1].emit('keydown', {code: 'ENTER', modifiers: {}});
	test.assert(requests == ['set_base_production_queue'] && screen.queue_editor == null);
	screen.show_hurry(); const h1 = f.view.live('window'); h1[#sizeof(h1) - 1].emit('keydown', {code: 'ENTER', modifiers: {}});
	test.assert(requests == ['set_base_production_queue'] && screen.queue_editor == null);
	screen.show_hurry(); const h2 = f.view.live('window'); const quote = h2[#sizeof(h2) - 1];
	quote.emit('keydown', {code: 'DOWN', modifiers: {}}); quote.emit('keydown', {code: 'ENTER', modifiers: {}});
	test.assert(requests == ['set_base_production_queue', 'workshop_hurry'] && screen.queue_editor == null);
});

behavior.scenario('second ability requires Neural Grafting, and ability rows support separate OK and Cancel', () => {
	const f = fixture('Integ'); const s = f.open();
	f.click('SPECIAL ABILITY 2');
	test.assert(f.view.find('text', 'text', 'CHIEF ENGINEER') != null); f.click('OK');
	f.click('SPECIAL ABILITY 1'); f.click('High Morale'); f.click('Cancel'); test.assert(s.draft.ability1 < 0);
	f.click('SPECIAL ABILITY 1'); f.click('High Morale'); f.click('OK'); test.assert(s.draft.ability1 == 14);
	f.click('CANCEL'); test.assert(f.store.events == []);
});

behavior.scenario('Workshop reopen returns a built obsolete design in current production to service', () => {
	const f = fixture('Physic'); const game = f.game;
	const catalog = #include('../default/game/workshop');
	const s = f.open(); f.click('DONE');
	const built = #js_call('game/workshop', 'complete', {state: f.store.saved, slot: 64}).state;
	f.store.saved = #js_call('game/workshop', 'obsolete', {state: built, slot: 64});
	game.workshop_quote = (owner, turn, source, target, unit) => { return {error: '', active: 1, in_production: 1}; };
	game.get_bm = () => { return {get_bases: () => { return [{get_owner: game.get_player, get_production: () => { return {choice_id: 'WORKSHOP_64'}; }}]; }}; };
	game.event = (name, data) => {
		test.assert(name == 'workshop_design' && data.action == 'reopen' && data.expected == f.store.saved);
		f.store.saved = catalog.reopen(game, game.get_player(), f.store.saved);
		game.emit('event_result', {name: name, data: {workshop_request: data.workshop_request}, caller: 0, success: true});
	};
	const again = f.open(); test.assert(f.store.saved.designs[4].obsolete == false && again.state == f.store.saved);
	f.click('CANCEL');
});

behavior.scenario('compact upgrade shows shortfall, declines by default, then charges only the accepted quote', () => {
	const f = fixture('Physic'); const game = f.game;
	const initial = f.open(); f.click('DONE');
	f.store.saved = #js_call('game/workshop', 'complete', {state: f.store.saved, slot: 64}).state;
	let credits = 12; let upgrades = 0;
	game.workshop_quote = (owner, turn, source, target, unit_id) => {
		const eligible = source == 'SCOUT_PATROL' && target == 'WORKSHOP_64';
		return {error: eligible || target == '' ? '' : 'Unavailable', active: 2, in_production: 1, cost: 60, credits: credits};
	};
	game.event = (name, data) => {
		test.assert(name == 'workshop_operation' && data.source == 'SCOUT_PATROL' && data.target == 'WORKSHOP_64' &&
			data.cost == 60 && data.credits == 111 && data.unit_id == 0);
		upgrades++; credits = credits - data.cost;
		game.emit('event_result', {name: name, data: {workshop_request: data.workshop_request}, caller: 0, success: true});
	};
	const s = f.open(); f.click('* Scout Patrol');
	f.click('UPGRADE'); test.assert(s.modal.width == 534); f.click('OK'); test.assert(credits == 12 && upgrades == 0);
	credits = 111; f.click('UPGRADE'); test.assert(s.modal.width == 531);
	s.modal.emit('keydown', {code: 'ENTER', modifiers: {}}); test.assert(upgrades == 0 && credits == 111);
	f.click('UPGRADE'); s.modal.emit('keydown', {code: 'DOWN', modifiers: {}});
	s.modal.emit('keydown', {code: 'ENTER', modifiers: {}});
	test.assert(credits == 51 && upgrades == 1 && s.draft.slot == 64 && s.modal == null);
	f.click('CANCEL');
});
behavior.scenario('the map HUD renders the produced Fusion Scout reactor multiplier and its actual home city', () => {
	const f = test.founding_fixture(); f.enable_economy(); f.set_turn(1); f.add_worker(0);
	const service = #include('../default/game/workshop');
	const tech = ['Fusion']; const state = #js_call('game/workshop', 'initialize', {faction: f.owner.id + 1, technologies: tech});
	const draft = #js_call('game/workshop', 'open', {state: state, technologies: tech});
	const applied = #js_call('game/workshop', 'apply', {state: state, draft: draft, technologies: tech});
	let receipt = null;
	f.with_write(() => {
		const ranks = []; for (let i = 0; i < 7; i++) { ranks :+ {name: 'Level ' + #to_string(i)}; }
		f.game.um.define_moraleset('STANDARD', ranks);
		service.sync(f.game, f.owner, null, applied.state);
		f.base.select_production(service.choice(applied.draft.slot));
	});
	f.set_turn(2);
	f.with_write(() => { receipt = f.base.process_production(2, 100); });
	const unit = f.game.um.get_unit(receipt.unit_id); test.assert(unit.get_home_base_id() == f.base.id);
	const mocks = #include('./_ui_mocks'); const view = mocks.display({width: 1024, height: 768});
	const p = {}; p.game = f.game; p.map = mocks.events(); p.ui = view.ui; p.root = view.root;
	const bar = #include('../default/ui/parts/game/bottom_bar/bottom_bar');
	p.modules = {popup: {is_shown: () => { return false; }}, menu: {on_close: (cb) => {}}};
	p.modules.bottom_bar = bar; bar.init(p);
	const preview = bar.pp.sections.object_preview;
	preview.set_lines(unit);
	test.assert(view.find('text', 'text', '(1-1-1*2)') != null && view.find('text', 'text', f.base.name) != null);
});

behavior.scenario('Workshop quotes both normal and first prototype minerals for a higher difficulty draft', () => {
	const f = fixture('Physic', 8, 'Librarian'); const s = f.open();
	test.assert(f.view.find('text', 'text', 'COST: 16') != null);
	test.assert(f.view.find('text', 'text', 'PROTOTYPE COST: 24') != null);
	f.click('APPLY'); test.assert(f.view.find('text', 'text', 'PROTOTYPE COST: 24') != null);
	s.close(); f.store.saved = #js_call('game/workshop', 'complete', {state: f.store.saved, slot: 64}).state;
	const completed = f.open('WORKSHOP_64');
	test.assert(f.view.find('text', 'text', 'COST: 16') != null && f.view.find('text', 'text', 'PROTOTYPE COMPLETE') != null);
	completed.close();
});

behavior.scenario('Save Game and Ctrl+S validate filenames, confirm replacement and preserve canceled saves', () => {
	const f = fixture('Ecology'); const p = {}; p.game = f.game; p.ui = f.view.ui; p.root = f.view.root;
	const source = #include('./_ingame_menu_text_fixture');
	p.glsmac = {load_smac_text: (name, format) => {
		const document = source(name, format);
		if (name != 'menu.txt') { return document; }
		return {menu: (header) => {
			const declaration = document.menu(header);
			if (header == 'GAME') {
				const save = declaration.items[8]; save.label = 'SAVE GAME...'; save.shortcut = 'Ctrl+S';
			}
			return declaration;
		}};
	}};
	p.modules = {bottom_bar: {height: 256}, popup: {is_shown: () => { return false; }}};
	const menu = #include('../default/ui/parts/game/menu/menu'); p.modules.menu = menu; menu.init(p);
	p.game.is_started = () => { return true; }; p.game.is_turn_complete = (id) => { return false; };
	const writes = [];
	p.game.has_save = (name) => {
		if (name == '') { throw Error('A filename is required.'); }
		return name == 'LASER.SAV' && #sizeof(writes) > 0;
	};
	p.game.save_game = (name, overwrite) => { writes :+ [name, overwrite]; return 'LASER.SAV'; };
	p.modules.workshop = #include('../default/ui/parts/game/workshop/workshop'); p.modules.workshop.init(p);
	#include('../default/ui/parts/game/map_shortcuts')(p);
	const shortcut = () => { return p.root.emit('keydown', {code: 'S', modifiers: {ctrl: true}}); };
	const field = () => { const fields = f.view.live('input'); return fields[0]; };
	const type_name = (name) => { const input = field(); input.value = name; };
	test.assert(shortcut()); type_name('LASER'); f.click('CANCEL'); test.assert(writes == []);
	menu.open('left_menu'); f.click('GAME'); f.click('SAVE GAME...'); type_name(''); f.click('SAVE');
	test.assert(f.view.find('text', 'text', 'A filename is required.') != null && writes == []);
	type_name('LASER'); f.click('SAVE'); test.assert(writes == [['LASER', false]]);
	test.assert(shortcut() && field().value == 'LASER.SAV'); f.click('SAVE'); f.click('Cancel');
	test.assert(writes == [['LASER', false]]);
	f.click('SAVE'); f.click('OK');
	test.assert(writes == [['LASER', false], ['LASER.SAV', true]]);
	let resumed = null; p.glsmac.load_game = (name) => { resumed = name; };
	test.assert(shortcut()); f.click('Restart after saving'); f.click('SAVE'); f.click('Cancel');
	test.assert(resumed == null && #sizeof(writes) == 2);
	f.click('SAVE'); f.click('OK'); test.assert(resumed == 'LASER.SAV' && #sizeof(writes) == 3);
	p.root.remove();
});
