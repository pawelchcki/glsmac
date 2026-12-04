const behavior = #include('./_behavior');
const mocks = #include('./_ui_mocks');
behavior.scenario('retirement refusal and Archives through filtered rankings and Replay', () => {
	const display = mocks.display(); display.ui.get_height = () => { return 768; };
	const native = test.production_fixture();
	const game = mocks.events(); game.hall_of_fame = native.game.hall_of_fame;
	const player = {id:0,get_faction:() => { return {id:'GAIANS',identity:['Deirdre','','Gaians','Gaian','Lady'],text_color:{r:0.0,g:1.0,b:0.0}}; },
		get_difficulty_level:() => { return 'Citizen'; },get_energy_state:() => { return {credits:11}; }};
	const hive = {id:1,get_faction:() => { return {id:'HIVE',identity:['Yang','','Hive','Hive','Chairman'],text_color:{r:1.0,g:0.0,b:0.0}}; }};
	const city = {get_owner:() => { return player; },get_size:() => { return 1; },get_facilities:() => { return {}; },
		get_tile:() => { return {x:19,y:67}; }};
	game.get_player = (id) => { return id == 1 ? hive : player; };
	const storage = {}; game.get = (name) => { return storage[name]; };
	game.set = (name,v) => { storage[name] = v; };
	game.get_players = () => { return [player,hive]; };
	let turn = 1; game.get_year = () => { return 2100 + turn; }; game.get_turn = () => { return turn; };
	game.get_settings = () => { return {global:{map:{native_lifeforms:0.25}}}; };
	game.get_bm = () => { return {get_bases:() => { return [city]; }}; };
	game.get_tm = () => { return {get_map_width:() => { return 40; },get_map_height:() => { return 80; }}; };
	game.technologies = {has_tech:(id,owner) => { return id == 0 && owner == 1; }};
	game.victory = {view:() => { return {continued:false}; }};
	let left = false; let root_open = true;
	const menu = {open:(name) => { root_open = name == 'left_menu'; },close_all:() => { root_open = false; },menus:{left_menu:{}}};
	menu.menus.left_menu.el = display.ui.root.panel({});
	const p = {modules:{bottom_bar:{height:256}},glsmac:{reset:() => { left = true; }}};
	p.ui = display.ui; p.game = game; p.modules.menu = menu;
	const manager = #include('../default/ui/parts/game/popup/popup');
	manager.available_popups = ['score','endgame']; manager.no_sliding = true; p.modules.popup = manager;
	manager.init(p);
	const endgame = #include('../default/ui/parts/game/endgame')(p);
	const key = (code) => { manager.popup.el.emit('keydown',{code:code,modifiers:{}}); };
	const click = (name) => {
		for (node of manager.popup_def.body.children) { if (node.kind == 'button' && node.text == name) { node.emit('click',{}); return true; } }
		return false;
	};
	const count = #sizeof(game.hall_of_fame.list());
	test.assert(endgame.resign() && manager.popup_def.stage == 'resign');
	key('ENTER'); test.assert(!manager.is_shown() && root_open && #sizeof(game.hall_of_fame.list()) == count);
	test.assert(endgame.resign()); key('DOWN'); key('ENTER');
	test.assert(manager.popup.id == 'score' && p.modules.score.total == 2 && game.get_year() == 2101);
	p.modules.score.close.emit('click',{});
	test.assert(manager.popup_def.stage == 'archives' && #sizeof(game.hall_of_fame.list()) == count + 1);
	test.assert(click('Close') && manager.popup_def.stage == 'highest_score');
	test.assert(click('Hive') && click('Gaians'));
	test.assert(click('Close') && manager.popup_def.stage == 'replay');
	test.assert(click('Close') && left && !manager.is_shown());
	// The same presenter receives an economic victory from the native controller.
	const replay = #include('../default/game/replay'); replay.capture(game);
	game.technologies.has_tech = (id,owner) => { return id < 4 && owner == 1; };
	player.get_energy_state = () => { return {credits:19}; };
	turn = 21; replay.capture(game);
	test.assert(#sizeof(storage.replay_history) == 1);
	endgame.open('economic',{});
	for (pair of [['chronicle','Back'],['memorial','Close'],['epilogue','OK'],['epilogue_page','Continue'],['credits','Continue']]) {
		test.assert(manager.popup_def.stage == pair[0] && click(pair[1]));
	}
	test.assert(manager.popup.id == 'score' && p.modules.score.total == 873);
	p.modules.score.close.emit('click',{});
	let found = false;
	for (row of game.hall_of_fame.list()) { if (row.ending == 'economic' && row.year == 2121 && row.rating == 32 && row.energy == 19) { found = true; } }
	for (record of game.hall_of_fame.list()) { #print('ENDGAME_RECORD ' + #json_text_exact(record)); }
	test.assert(found && click('Close') && click('Close') && manager.popup_def.stage == 'replay');
	const heading = manager.popup_def.body.children[0];
	test.assert(heading.text == 'Replay: 2100');
	for (clock of display.timers) {
		if (clock.interval == 250 && clock.running) { for (let i = 0; i < 20; i++) { clock.tick(); } }
	}
	test.assert(heading.text == 'Replay: 2120'); #print('REPLAY_YEAR ' + heading.text);
	test.assert(click('Close') && manager.popup_def.stage == 'game_over');
	let resumed = false; game.event = (command,args) => { resumed = command == 'victory_continue'; };
	key('DOWN'); key('ENTER'); test.assert(resumed && !manager.is_shown());
	display.ui.root.remove();
});
behavior.scenario('Show Base Names drafts, confirmation and new-game default', () => {
	const display = mocks.display();
	let show = true; let saved = true;
	const manager = #include('../default/ui/parts/game/popup/popup');
	manager.available_popups = ['map_preferences']; manager.no_sliding = true;
	const p = {modules:{bottom_bar:{height:256}},glsmac:{
		show_base_names:() => { return show; },
		set_base_names:(visible) => { saved = visible; show = visible; },
	}};
	p.ui = display.ui; p.game = mocks.events(); p.modules.menu = {close_all:() => {}}; p.modules.popup = manager;
	manager.init(p); manager.show('map_preferences');
	const checkbox = manager.popup_def.checkbox;
	test.assert(checkbox.active); checkbox.emit('click',{}); test.assert(!checkbox.active && saved);
	manager.popup.el.emit('keydown',{code:'ENTER',modifiers:{}});
	test.assert(!manager.is_shown() && !saved && !show);
	manager.show('map_preferences'); test.assert(!checkbox.active); manager.hide('map_preferences');
	show = true; manager.show('map_preferences'); test.assert(checkbox.active);
	display.ui.root.remove();
});
