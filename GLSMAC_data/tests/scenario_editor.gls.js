const behavior = #include('./_behavior');
const vehicle = #include('../default/game/event/edit_vehicle');
const settings = #include('../default/game/event/edit_scenario');
const preview = #include('../default/ui/parts/game/bottom_bar/object_preview');
const make = () => {
	const f = #include('./_unit_selection_fixture')('stack',undefined,'Gaia\'s Landing',16);
	const scout = f.units[0];
	f.edit = (kind,value) => {
		const before = scout.get_editor_data(); const after = #clone(before); after[kind] = value;
		const tile = scout.get_tile();
		const command = {caller:0,data:{unit_id:scout.id + 0,turn:f.game.get_turn(),x:tile.x + 0,y:tile.y + 0,before:before,after:after}};
		command.game = f.game; const reason = vehicle.validate(command);
		test.assert(!#is_defined(reason),#is_defined(reason) ? reason : 'valid editor change');
		f.with_write(() => { command.applied = vehicle.apply(command); }); return command;
	};
	f.read = (contract,id) => {
		const data = scout.get_editor_data();
		#print('VEHICLE_READ ' + #json_text_exact([contract,id,[data.damage,data.moves,data.lurking]]));
	};
	return f;
};
behavior.scenario('Scout vehicle data commits, retains excess damage, serializes and reverses',() => {
	const f = make(); const scout = f.units[0]; const origin = scout.get_tile();
	for (row of [[5,50,'damage-five-reread'],[0,0,'first-zero-reread'],[10,100,'damage-ten-reread'],[11,100,'damage-eleven-reread'],[0,0,'last-zero-reread']]) {
		f.edit('damage',row[0]); f.read('classic-scenario-edit-damage',row[2]);
		test.assert(scout.get_editor_data().damage == row[0] && #round((1.0-scout.health)*100.0) == row[1]);
		test.assert(scout.get_tile() == origin && scout.movement == 1.0 && scout.get_order() == 'NO_ORDERS');
		test.assert(f.unit_order_codec_probe(scout.id).roundtrip);
	}
	const spent = f.edit('moves',2); f.read('classic-scenario-edit-moves','moves-committed-reread');
	test.assert(preview.format_movement(scout.movement) == '0 1/3');
	test.assert(#is_defined(vehicle.validate(spent)));
	f.with_write(() => { vehicle.rollback(spent); });
	test.assert(scout.movement == 1.0); f.read('classic-scenario-edit-moves','moves-restored-reread');
	f.edit('morale',3); test.assert(scout.morale == 3); const hardened = scout.get_editor_data().morale;
	f.edit('morale',0); test.assert(scout.morale == 0);
	#print('MORALE_READ ' + #json_text_exact([hardened,scout.get_editor_data().morale]));
});
behavior.scenario('Lurker countdown stores the accepted draft then expires on an ordinary turn',() => {
	for (sample of [[2102,54,53],[1,1,0]]) {
		const f = make(); const unit = f.units[0];
		f.edit('flags',17); f.edit('lurking',sample[0]);
		test.assert(unit.get_editor_data().lurking == sample[1]); f.action('advance');
		const after = unit.get_editor_data(); test.assert(after.lurking == sample[2] && after.flags == (sample[2] == 0 ? 1 : 17));
		#print('LURKER_READ ' + #json_text_exact([sample[0],sample[1],after.lurking]));
	}
});
behavior.scenario('Scenario Parameters, Special Rules, reserves and mission year are live reversible changes',() => {
	const f = make(); const game = f.game;
	const change = (kind,value) => {
		const d = {kind:kind,player:0,turn:game.get_turn()}; d.before = settings.read(game,d); d.after = value;
		const e = {caller:0}; e.game = game; e.data = d; f.with_write(() => { e.applied = settings.apply(e); });
		test.assert(settings.read(game,d) == value); return e;
	};
	const normal = settings.read(game,{kind:'parameters'}); test.assert(normal == [9999,9999,0,0,2100,2600,(0-1)]);
	const draft = #clone(normal); draft[0] = 234; const changed = change('parameters',draft);
	test.assert(game.victory.view().required_objectives == 234);
	f.with_write(() => { settings.rollback(changed); }); test.assert(settings.read(game,{kind:'parameters'}) == normal);
	const saved_custom = settings.read(game,{kind:'custom'}); const custom = change('custom',(saved_custom + 8) % 16);
	test.assert(game.victory.view().cooperative == (saved_custom < 8));
	f.with_write(() => { settings.rollback(custom); }); test.assert(settings.read(game,{kind:'custom'}) == saved_custom);
	const rules = change('rules',16386);
	const restricted = settings.read(game,{kind:'rules'}); test.assert(!#include('../default/game/scenario').allowed(game,'COLONY_POD'));
	f.with_write(() => { settings.rollback(rules); }); test.assert(#include('../default/game/scenario').allowed(game,'COLONY_POD'));
	change('victory',1032); change('energy',42); change('year',2117);
	#print('SETTING_READ ' + #json_text_exact([restricted,settings.read(game,{kind:'victory'}),draft[0],game.get_player().get_energy_state().credits,game.get_year()]));
	const goal = #clone(normal); goal[0] = 2; change('parameters',goal);
	change('victory',0); const original_owner = f.units[0].owner;
	f.edit('owner',0); test.assert(f.units[0].owner == 0);
	const initial = game.victory.view().objectives;
	f.edit('flags',1); const marked = game.victory.view().objectives; f.edit('flags',0);
	#print('OBJECTIVE_READ ' + #json_text_exact([initial,marked,game.victory.view().objectives]));
	test.assert(initial == 0 && marked == 1 && game.victory.view().objectives == 0); f.edit('owner',original_owner); test.assert(f.units[0].owner == original_owner); test.assert(game.get_year() == 2117 && game.get_player().get_energy_state().credits == 42);
});
behavior.scenario('Movie selector keeps the selection across overlapping pages and resets on reopen',() => {
	const display = #include('./_ui_mocks').display();
	const popup = #include('../default/ui/parts/game/popup/scenario_form');
	let result = null;
	popup.init({create:(title,w,h,body) => {
		body(display.root,(value) => { result = value; }); return {header_text:{text:''}};
	}});
	const menu = {game:{},headers:[{source:'SCENARIO',entries:[{source_index:14}]}],menus:{left_menu:{}},scenario_editor_enabled:() => { return true; }};
	menu.menus.left_menu.el = display.root;
	const p = {modules:{popup:{set:(id,data) => { popup.set(data); },show:(id,cb) => {}}}}; p.ui = display.ui;
	#include('../default/ui/parts/game/menu/scenario_commands')(menu,p);
	const open = menu.headers[0].entries[0].open;
	open(); test.assert(popup.title.text == 'Select Secret Project Movie' && popup.selected == 0);
	const button = (text) => { for (b of popup.body.children) { if (b.kind == 'button' && b.text == text) { return b; } } throw Error('Missing button ' + text); };
	button('The Ascent to Transcendence').emit('click',{}); test.assert(popup.selected == 1);
	for (first of [0,11,22,32]) {
		if (first != 0) { button('Dn').emit('click',{}); }
		test.assert(popup.first == first);
		const labels = []; for (b of popup.body.children) { if (b.kind == 'button' && b.height == 19) { labels :+ #uppercase(b.text); } }
		#print('MOVIE_PAGE ' + #json_text_exact(labels));
	}
	button('The Xenoempathy Dome').emit('click',{}); test.assert(popup.selected == 32);
	button('Cancel').emit('click',{}); test.assert(result == false);
	open(); test.assert(popup.first == 0 && popup.selected == 0);
});
behavior.scenario('City editor adjusts the current inhabitants and filled mineral cells independently',() => {
	const f = test.natural_startup_fixture(16,16,'flat-arid'); #include('./_natural_startup_mechanics')(f);
	f.initialize_single_player('GAIANS','Citizen'); f.start_world();
	const game = f.game; let base = null;
	for (b of game.bm.get_bases()) { if (b.get_owner().id == game.get_player().id) { base = b; } }
	test.assert(base != null && base.get_size() == 1);
	f.with_write(() => { base.select_production('FORMERS'); const state = base.get_production(); state.minerals = 12; base.restore_production(state,''); });
	const city = #include('../default/game/event/edit_city');
	const edit = (kind,value) => {
		const event = {caller:0,data:{base_id:base.id + 0,turn:game.get_turn(),size:base.get_size(),production:base.get_production(),kind:kind,value:value}}; event.game = game;
		f.with_write(() => { event.applied = city.apply(event); }); return event;
	};
	const stock = []; const sizes = [];
	for (n of [19,12]) { edit('minerals',n); stock :+ (base.get_production().minerals + 0); }
	for (kind of ['increase','decrease']) { edit(kind,0); sizes :+ (base.get_size() + 0); }
	test.assert(stock == [19,12] && sizes == [2,1] && base.get_production().choice_id == 'FORMERS' && game.get_turn() == 1);
	#print('CITY_READ ' + #json_text_exact([stock,sizes]));
});
behavior.scenario('Rockiness edits just the selected tile and reverse without changing its elevation',() => {
	const f = test.founding_fixture(); f.enable_economy(); f.configure('imported_arid');
	const tm = f.game.get_tm(); const terrain = #include('../default/game/event/edit_planet_terrain');
	const coord = tm.get_tile(2,2); const elev = coord.elevation; const states = [coord.rockiness];
	for (action of ['rockier','smoother']) {
		const e = {caller:0,data:{x:2,y:2,action:action}}; e.game = f.game;
		test.assert(!#is_defined(terrain.validate(e))); e.resolved = terrain.resolve(e);
		test.assert(#sizeof(e.resolved) == 1 && e.resolved[0].x == 2 && e.resolved[0].y == 2);
		f.with_write(() => { terrain.apply(e); });
		const current = tm.get_tile(2,2); states :+ (current.rockiness + 0);
		test.assert(current.elevation == elev && current.moisture == 1);
	}
	test.assert(states == [1,2,1]); #print('ROCKINESS_READ ' + #json_text_exact(states));
});
behavior.scenario('Authored scenario and terrain-only map replace live worlds at the saved year',() => {
	const f = test.natural_startup_fixture(16,16,'flat-arid');
	#include('./_natural_startup_mechanics')(f); f.initialize_single_player('GAIANS','Citizen'); f.start_world();
	const game = f.game; const tm = game.get_tm();
	const point = {x:2,y:2}; const year = game.get_year();
	const fields = (kind,after) => { const d = {kind:kind,turn:game.get_turn(),after:after}; d.before = settings.read(game,d); const e = {caller:0}; e.game = game; e.data = d; f.with_write(() => { settings.apply(e); }); };
	const params = settings.read(game,{kind:'parameters'}); params[0] = 234;
	fields('parameters',params); fields('victory',1024);
	const units = #sizeof(game.um.get_units()); test.assert(units > 0 && #sizeof(game.bm.get_bases()) > 0);
	game.save_scenario('TRCSTUDY',false);
	f.with_write(() => { tm.apply_terrain([{x:2,y:2,rockiness:2}],[]); });
	const exported = game.save_editor_map('TRCLOC',false); test.assert(exported == 'TRCLOC.MP');
	let duplicate = false; try { game.save_editor_map('TRCLOC',false); } catch { : (err) => { duplicate = true; } }
	test.assert(duplicate && #sizeof(game.um.get_units()) == units);
	f.load_playable_world(exported,'map');
	test.assert(f.game.get_year() == year && #sizeof(f.game.um.get_units()) == 0 && #sizeof(f.game.bm.get_bases()) == 0);
	test.assert(f.game.tm.get_tile(point.x,point.y).rockiness == 2 && f.game.tm.get_map_width() == 16);
	const second = f.game.save_editor_map('TRCLOC2',false); f.load_playable_world(second,'map');
	test.assert(f.game.get_year() == year && f.game.tm.get_tile(point.x,point.y).rockiness == 2);
	#print('MAP_READ ' + #json_text_exact([f.game.get_year(),#sizeof(f.game.um.get_units())]));
	f.load_playable_world('TRCSTUDY','scenario');
	const flags = settings.read(f.game,{kind:'victory'}); const restored = settings.read(f.game,{kind:'parameters'}); const required = restored[0];
	test.assert(f.game.get_year() == year && #sizeof(f.game.um.get_units()) == units && flags == 1024 && required == 234);
	#print('SCENARIO_FILE_READ ' + #json_text_exact([flags,required]));
});
behavior.scenario('Create Unit keeps the Player and Morale drafts separate and creates a selected Formers only on OK',() => {
	const f = test.natural_startup_fixture(16,16,'flat-arid'); #include('./_natural_startup_mechanics')(f);
	f.initialize_single_player('GAIANS','Citizen'); f.start_world();
	const game = f.game; let base = null; for (b of game.bm.get_bases()) { if (b.get_owner().id == game.get_player().id) { base = b; } }
	const display = #include('./_ui_mocks').display();
	const dialog = #include('../default/ui/parts/game/popup/scenario_form');
	let current = null;
	dialog.init({create:(title,w,h,body) => {
		body(display.root,(answer) => { if (current != null) { const call = current; current = null; call(answer); } });
		return {header_text:{text:''}};
	}});
	const menu = {headers:[{source:'SCENARIO',entries:[{source_index:2}]}],menus:{left_menu:{}},scenario_editor_enabled:() => { return true; }};
	menu.game = game; menu.selected_tile = base.get_tile(); menu.menus.left_menu.el = display.root;
	const p = {modules:{popup:{set:(id,data) => { dialog.set(data); },show:(id,callback) => { current = callback; }}}};
	p.ui = display.ui; #include('../default/ui/parts/game/menu/scenario_commands')(menu,p);
	const open = menu.headers[0].entries[0].open;
	const click = (text) => { for (b of dialog.body.children) { if (b.kind == 'button' && b.text == text) { b.emit('click',{}); return; } } throw Error('Missing button ' + text); };
	const read = () => { const rows = []; for (b of dialog.body.children) { if (b.kind == 'button' && b.height == 19) { rows :+ #uppercase(b.text); } } return rows; };
	const count = #sizeof(base.get_tile().get_units());
	open(); const first = read(); click('Dn'); const last = read(); click('All'); test.assert(read() == first && dialog.selected == 0);
	#print('DESIGN_READ ' + #json_text_exact([first,last]));
	click('Player'); test.assert(#sizeof(dialog.labels) == 8 && dialog.selected == 1); click('Cancel');
	click('Morale'); test.assert(#sizeof(dialog.labels) == 7 && dialog.selected == 2); click('OK');
	click('Formers'); click('Cancel'); test.assert(#sizeof(base.get_tile().get_units()) == count);
	open(); test.assert(dialog.selected == 0); click('Formers'); click('OK'); f.process_events();
	test.assert(#sizeof(base.get_tile().get_units()) == count+1);
	let found = false;
	for (unit of base.get_tile().get_units()) {
		if (unit.get_def().id == 'Formers' && unit.get_home_base_id() == base.id && unit.get_order() == 'NO_ORDERS' && unit.movement == 1.0) { found = true; }
	}
	test.assert(found);
});
behavior.scenario('Stock scenario folder and briefing launch Sparta and authored files enter the requested mode',() => {
	const display = #include('./_ui_mocks').display(); let modal = null; let last = ''; let editing = false;
	const i = {settings:{local:{},global:{map:{}}},glsmac:{init:() => {},game:{list_scenarios:() => {return ['STUDY.SC'];}},
		start_game:(faction,identity,setup) => { test.assert(faction == 'SPARTANS' && setup.factions[setup.human_slot] == faction); last = setup.stock_scenario; },
		load_scenario:(name) => {last = name;}},
		set_editor_on_start:(flag) => {editing = flag;},popup:{show:(data) => { modal = data; display.root.clear(); data.generator(display.root); },back:() => { modal = null; }}};
	const choose = (key) => { const picker = display.root.children[0].children[0]; picker.value = key; modal.buttons[0].onclick(); };
	for (row of [['1Explore','Explore.SC','explore'],['3Conquer','Conquer.SC','conquer']]) {
		#include('../default/ui/parts/mainmenu/steps/play_scenario')(i,false);
		test.assert(display.root.children[0].children[0].value == '..'); choose(row[0]); choose(row[1]); modal.buttons[0].onclick();
		test.assert(last == row[2] && !editing);
	}
	#include('../default/ui/parts/mainmenu/steps/play_scenario')(i,true); choose('file/STUDY.SC'); test.assert(last == 'STUDY.SC' && editing);
	let menu = null; i.sliding = {show:(data) => {menu = data;}};
	i.randomize_map = () => {}; i.glsmac.start_game = () => { last = 'created'; };
	i.steps = {select_map_file:(ctx) => { last = 'pick'; }};
	#include('../default/ui/parts/mainmenu/steps/scenario')(i);
	i.settings.local.network_type = 'hotseat'; menu.entries[1][1]();
	test.assert(last == 'created' && editing && i.settings.local.network_type == 'none');
	i.settings.local.network_type = 'hotseat'; menu.entries[2][1]();
	test.assert(last == 'pick' && i.settings.local.network_type == 'none');
});
