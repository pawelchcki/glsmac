const behavior = #include('./_behavior');
const mocks = #include('./_ui_mocks');
behavior.scenario('Classic two-seat roster handles names, duplicates and the add-player choice', () => {
	const fixture = #include('./_faction_controls_fixture'); const f = fixture.create();
	const m = f.m; m.settings.local.game_mode = 'multi'; m.settings.local.network_type = 'hotseat';
	m.pending_research_blind = true; m.pending_do_or_die = false; m.pending_classic_governors = true;
	const calls = []; m.glsmac.start_hotseat = (a,b,c,d) => { calls :+ [a,b,c,d]; };
	fixture.show(m);
	const ok = () => { f.view.find('button','text','OK').emit('click',{}); };
	const roster = (step) => {
		const list_nodes = f.view.live('choicelist'); const list = list_nodes[0]; test.assert(#sizeof(list.items) == 7);
		for (entry of list.items) {
			#print('HOTSEAT_ROSTER ' + step + ' ' + #to_string(entry[0] == list.value) + ' ' + #uppercase(entry[1]));
		}
	};
	const name = (step) => {
		const field_nodes = f.view.live('input'); const field = field_nodes[0]; #print('HOTSEAT_NAME ' + step + ' ' + #uppercase(field.value));
	};
	const seats = (step) => {
		const no = f.view.find('button','text','No'); const yes = f.view.find('button','text','Yes');
		test.assert(yes.active != no.active);
		for (line of f.view.live('text')) {
			if (line.text != 'Add another human player?') { #print('HOTSEAT_SEATS ' + step + ' ' + #to_string(yes.active) + ' ' + line.text); }
		}
	};
	roster('gaian-roster'); ok(); name('gaian-name'); ok(); seats('one-seat');
	f.view.find('button','text','Yes').emit('click',{}); seats('add-human-selected'); ok(); roster('second-roster');
	ok(); const duplicate_nodes = f.view.live('text'); const duplicate = duplicate_nodes[0]; #print('HOTSEAT_DUPLICATE ' + #uppercase(duplicate.text)); ok(); roster('duplicate-acknowledged');
	const list_nodes = f.view.live('choicelist'); const list = list_nodes[0]; list.value = 'HIVE'; roster('hive-selected'); ok();
	name('hive-name'); ok(); seats('two-seats'); ok(); test.assert(calls == [['GAIANS','Deirdre','HIVE','Yang']]);
});
behavior.scenario('Operations Director keeps Cancel selected until a confirmed Yes', () => {
	const v = mocks.display();
	const state = {decisions: []};
	const f = test.natural_startup_fixture(16,16,'flat-arid'); #include('./_natural_startup_mechanics')(f);
	f.initialize_isolated_player('GAIANS'); f.start_world();

	const popup = #include('../default/ui/parts/game/popup/popup');
	popup.available_popups = ['first_turn_warning']; popup.no_sliding = true;
	const p = {modules: {bottom_bar: {height: 256}, menu: {close_all: () => {}}}};
	p.ui = v.ui; p.game = {};
	popup.init(p);
	const mark = (id) => {
		const window = popup.is_shown(); const yes = window && v.find('button','text','Yes, end the turn.').active;
		#print('HOTSEAT_WARNING ' + id + ' ' + (window ? 'turn-warning' : 'map') + ' ' + (window ? #to_string(yes) : #to_string(f.game.get_year())));
	};
	const open = () => { popup.show('first_turn_warning', (answer) => { state.decisions :+ answer; if (answer) { f.game.event('complete_turn',{}); f.process_events(); } }); };
	mark('initial'); open(); mark('warning-open');
	test.assert(v.find('button', 'text', 'Cancel.').active);
	popup.popup.el.emit('keydown', {code: 'ENTER', modifiers: {}});
	test.assert(state.decisions == [false] && !popup.is_shown());
	mark('warning-default-decline'); open(); mark('warning-reopen'); const yes = v.find('button', 'text', 'Yes, end the turn.');
	yes.emit('click', {}); mark('warning-choose-yes');
	test.assert(yes.active && !v.find('button', 'text', 'Cancel.').active && popup.is_shown());
	v.find('button', 'text', 'OK').emit('click', {});
	test.assert(state.decisions == [false,true] && !popup.is_shown()); mark('warning-confirm'); f.retire();
});
behavior.scenario('Pause at end drafts require OK and restore the active value when reopened', () => {
	const v = mocks.display(); const game = mocks.events();
	const state = {auto: true, closed: 0};
	game.get_player = () => { return {id: 0, get_workshop: () => { return {autoDesign: false, autoPrune: true}; }}; };
	game.get = (name) => { return false; }; game.get_turn = () => { return 1; };
	game.get_settings = () => { return {local: {game_mode: 'single'}}; };
	game.get_opening_state = () => { return {automatic_end_turn: state.auto}; };
	game.set_auto_end_turn = (enabled) => { state.auto = enabled; };
	const p = {}; p.game = game; p.ui = v.ui;
	const mark = (id,visible) => {
		#print('HOTSEAT_PAUSE ' + id + ' ' + #to_string(!state.auto) + ' ' + (visible ? #to_string(v.find('button','text','Pause at end of turn.').active) : '-'));
	};
	const open = () => { #include('../default/ui/parts/game/workshop/preferences')(p, () => { state.closed = state.closed + 1; }); };
	const pause = () => { return v.find('button','text','Pause at end of turn.'); };
	open(); mark('game-open',true); test.assert(!pause().active);
	pause().emit('click',{}); test.assert(pause().active && state.auto); mark('game-draft',true);
	v.find('button','text','CANCEL').emit('click',{});
	mark('cancel',false); open(); mark('game-reopen-canceled',true); test.assert(!pause().active && state.auto);
	pause().emit('click',{}); v.find('button','text','OK').emit('click',{});
	mark('apply',false); open(); mark('game-reopen-applied',true); test.assert(pause().active && !state.auto);
	pause().emit('click',{}); v.find('button','text','OK').emit('click',{});
	test.assert(state.auto && state.closed == 3); mark('restore',false);
});
behavior.scenario('Two human slots hold, hand off and resume a password-protected local save', () => {
	const f = test.natural_startup_fixture(40,80,'flat-arid');
	const mechanics = #include('./_ai_opening_world'); mechanics(f,true);
	f.game.get_settings().global.map.type = 'mapfile';
	let rejected = false;
	try { f.initialize_hotseat('GAIANS','GAIANS'); } catch { : (err) => { rejected = true; } }
	test.assert(rejected && #sizeof(f.game.get_players()) == 0);
	f.initialize_hotseat('GAIANS','HIVE'); f.start_world();
	const handoff_ui = (game) => {
		const view = mocks.display();
		const ui_state = {exits: 0};
		const p = {glsmac: {exit: () => { ui_state.exits = ui_state.exits + 1; }}};
		p.game = game; p.root = view.root; p.ui = view.ui;
		#include('../default/ui/parts/game/hotseat_handoff')(p,view.root);
		return {find: view.find, live: view.live, exits: () => { return ui_state.exits; }};
	};
	const game = f.game; const ui = handoff_ui(game); const players = game.get_players(); const humans = [];
	for (player of players) { if (player.is_master) { humans :+ player.get_faction().id; } }
	test.assert(#sizeof(players) == 7 && humans == ['GAIANS','HIVE']);
	const scouts = [];
	for (owner of [0,1]) {
		let scout = null;
		for (base of game.bm.get_bases()) {
			if (base.get_owner().id == owner) {
				for (unit of base.get_tile().get_units()) { if (unit.get_def().id == 'ScoutPatrol') { scout = unit; } }
			}
		}
		test.assert(scout != null); scouts :+ scout.id;
	}
	const checkpoint = (name) => {
		const handoff = game.get_hotseat_handoff();
		let minerals = '';
		for (base of game.bm.get_bases()) {
			const p = base.get_owner(); const slot = p.id + 1; const prod = base.get_production();
			minerals += ' ' + #to_string(prod.minerals);
			let owned = ''; for (let id = 0; id < 89; id++) { if (game.technologies.has_tech(id,slot)) { owned += #to_string(id) + ','; } }
			#print('HOTSEAT_PLAYER ' + name + ' ' + #to_string(slot) + ' ' + p.get_faction().id + ' ' + p.type +
				' ' + #to_string(game.get_research_state(p.id).target_id) + ' ' + #to_string(game.get_research_science(p.id).accumulated) +
				' ' + owned + ' ' + prod.choice_id + ' ' + #to_string(base.get_size()));
		}
		for (u of game.um.get_units()) {
			const def = u.get_def();
			#print('HOTSEAT_UNIT ' + name + ' ' + #to_string(u.owner + 1) + ' ' + u.def + ' ' + u.get_order() +
				' ' + #to_string(#round((def.movement_per_turn - u.movement) * 3.0)));
		}
		#print('HOTSEAT_MIN ' + name + minerals);
		const a = game.um.get_unit(scouts[0]); const b = game.um.get_unit(scouts[1]);
		#print('HOTSEAT_CP ' + name + ' ' + #to_string(handoff.slot + 1) + ' ' + #to_string(handoff.turn) + ' ' + #to_string(handoff.covered) + ' ' + a.get_order() + ' ' + b.get_order());
	};
	checkpoint('gaian-handoff');
	game.event('unit_hold',{unit_id:scouts[0]}); f.process_events();
	test.assert(game.um.get_unit(scouts[0]).get_order() == 'NO_ORDERS');
	test.assert(ui.find('window','background','black').is_visible());
	const entry = ui.find('input','password',true); entry.value = 'local rehearsal';
	entry.emit('input',{}); test.assert(ui.find('text','text','PLEASE VERIFY NEW PASSWORD').is_visible() && entry.value == '');
	entry.value = 'local rehearsal'; entry.emit('input',{});
	test.assert(!game.get_hotseat_handoff().covered); f.opening_tick();
	const guide = game.get_opening_state(); test.assert(guide.phase == 'tour');
	game.event('opening_command',{session:guide.session,action:'dismiss',base_id:0,previous_name:'',name:''}); f.process_events();
	checkpoint('gaian-map');
	game.event('unit_hold',{unit_id:scouts[0]}); f.process_events(); checkpoint('gaian-held');
	test.assert(ui.find('text','text','ALL UNITS HAVE MOVED. PRESS ENTER FOR NEXT TURN.').is_visible());
	game.event('complete_turn',{}); f.process_events(); checkpoint('hive-handoff');
	test.assert(game.get_player().id == 1 && game.get_turn() == 1 && game.get_hotseat_handoff().covered);
	const hive_archive = game.save_game('HIVE.SAV');
	test.assert(game.inspect_save(hive_archive).leader == 'Chairman Yang of the Hive');
	test.assert(game.reveal_hotseat(1,1,'')); f.process_events(); checkpoint('hive-map');
	game.event('unit_hold',{unit_id:scouts[1]}); f.process_events(); checkpoint('hive-held');
	game.event('complete_turn',{}); f.process_events(); checkpoint('gaian-next-year');
	test.assert(game.get_player().id == 0 && game.get_turn() == 2 && game.get_hotseat_handoff().protected);
	const save_and_exit = ui.find('button','text','Save and Exit');
	save_and_exit.emit('click',{}); ui.find('button','text','CANCEL').emit('click',{});
	test.assert(!game.has_save('LOCAL.SAV') && ui.exits() == 0 && game.get_hotseat_handoff().covered);
	save_and_exit.emit('click',{});
	const filename = ui.find('input','max_length',255); test.assert(#uppercase(filename.value) == 'DEIRDRE OF THE GAIANS, 2102.SAV'); filename.value = 'LOCAL.SAV';
	filename.emit('input',{});
	test.assert(ui.exits() == 1 && game.has_save('LOCAL.SAV'));
	const archive = 'LOCAL.SAV';
	test.assert(game.inspect_save(archive) == {filename:'LOCAL.SAV',leader:'Lady Deirdre of the Gaians',difficulty:'Citizen',turn:2,year:2102});
	const f2 = test.natural_startup_fixture(40,80,'flat-arid'); mechanics(f2,true);
	const menu = mocks.menu_popup(); menu.m.popup = menu.popup; menu.m.glsmac.game = f2.game;
	menu.m.glsmac.load_hotseat = (name) => { f2.load_hotseat(name); };
	#include('../default/ui/parts/mainmenu/steps/hotseat_load')(menu.m);
	const lists = menu.view.live('choicelist'); const choices = lists[0];
	test.assert(choices.items == [['HIVE.SAV','HIVE.SAV'],['LOCAL.SAV','LOCAL.SAV']]);
	choices.value = archive; menu.view.find('button','text','OK').emit('click',{});
	test.assert(menu.view.find('window','title','DIFFICULTY LEVEL: CITIZEN').is_visible());
	test.assert(menu.view.find('text','text','LADY DEIRDRE OF THE GAIANS').is_visible());
	menu.view.find('button','text','OK').emit('click',{});
	const restored = f2.game;
	test.assert(game.get('technologies_initialized') == true && restored.get('technologies_initialized') == true);
	test.assert(restored.get_hotseat_handoff().covered && restored.get_hotseat_handoff().protected);
	const resumed_ui = handoff_ui(restored);
	const field = resumed_ui.find('input','password',true);
	let reselected = false; field.select_all = () => { reselected = true; };
	field.value = 'wrong'; field.emit('input',{});
	test.assert(reselected && restored.get_hotseat_handoff().covered);
	#print('HOTSEAT_PASSWORD ' + #to_string(restored.get_hotseat_handoff().covered) + ' ' + #to_string(reselected));
	field.value = 'local rehearsal'; field.emit('input',{});
	test.assert(!restored.get_hotseat_handoff().covered);
	test.assert(resumed_ui.find('text','text','MISSION YEAR 2102: NO UNITS NEED NEW ORDERS. PRESS ENTER FOR NEXT TURN.').is_visible());
	for (id of scouts) {
		const old = game.um.get_unit(id); const now = restored.um.get_unit(id);
		#print('HOTSEAT_RESUMED ' + #to_string(now.owner + 1) + ' ' + #to_string(restored.get_year()) + ' ' + now.get_order());
		test.assert(old.get_order() == 'HOLD' && now.get_order() == old.get_order() && now.get_tile().x == old.get_tile().x && now.get_tile().y == old.get_tile().y);
	}
	f2.process_events(); restored.event('complete_turn',{}); f2.process_events();
	test.assert(restored.get_turn() == 2 && restored.get_hotseat_handoff().covered && restored.reveal_hotseat(1,2,''));
});
