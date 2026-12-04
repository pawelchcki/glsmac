const behavior = #include('./_behavior');

behavior.scenario('Ordinary turn archives rotate, stop when disabled, and restore each playable boundary', () => {
	const f = test.natural_startup_fixture(16,16,'flat-arid');
	if (f.game.has_save('TRACECOLD')) {
		f.load_playable_world('Alpha Centauri Autosave 1','auto');
		test.assert(f.game.get_year() == 2114);
		f.load_playable_world('Alpha Centauri Autosave 2','auto');
		test.assert(f.game.get_year() == 2113);
		#print('COLD_AUTOSAVES 2');
		f.retire(); return;
	}
	#include('./_natural_startup_mechanics')(f);
	f.initialize_single_player('GAIANS','Citizen');
	f.start_world();
	const game = f.game;
	game.set('scenario_year_offset',11);
	const one = 'Alpha Centauri Autosave 1.SAV'; const two = 'Alpha Centauri Autosave 2.SAV';
	test.assert(game.get_autosave() && game.list_saves(true) == []);
	const step = () => {
		game.event('complete_turn',{turn_id:game.get_turn()});
		f.process_events(); f.iterate();
	};
	const originals = (id) => {
		const files = game.list_saves(true); const years = [];
		for (name of files) { years :+ (game.inspect_save(name,true).year + 0); }
		#print('AUTOSAVE_BOUNDARY ' + #json_text_exact([id,files,years]));
	};
	step(); test.assert(game.get_year() == 2113 && game.list_saves(true) == [one]);
	originals('auto-written'); const first = f.audit_snapshot();
	game.save_game('AUTOWITNESS');
	step(); test.assert(game.get_year() == 2114 && game.list_saves(true) == [one,two]);
	originals('second-autosave-written'); const second = f.audit_snapshot();
	game.set_autosave(false);
	step(); test.assert(game.get_year() == 2115 && game.inspect_save(one,true).year == 2114);
	const mask = 8; f.relationship_flags(0,1,mask,true);
	game.set('scenario_settings',{technology:true,required:234});
	game.set('eliminated_5',true);
	test.assert(game.save_scenario('TRCSTUDY') == 'TRCSTUDY.SC' && game.list_scenarios() == ['TRCSTUDY.SC']);
	test.assert(game.list_saves() == ['AUTOWITNESS.SAV']);
	game.save_game('TRANSFER',false,'classic');
	const accepted_first = game.inspect_save('TRANSFER',false,true,'crossfire').edition == 'classic';
	test.assert(accepted_first);
	game.save_game('TRANSFER',true,'crossfire');
	let accepted = true;
	try { game.inspect_save('TRANSFER',false,true,'classic'); } catch { : (err) => { accepted = false; } }
	test.assert(!accepted);
	#print('ARCHIVE_EDITION ' + #json_text_exact([accepted_first,accepted]));
	f.load_playable_world(one,'auto');
	test.assert(!#is_defined(f.game.get('eliminated_5')) && f.game.get_year() == 2114 && f.audit_snapshot() == second && f.game.get_autosave());
	f.load_playable_world(two,'auto');
	test.assert(f.game.get_year() == 2113 && f.audit_snapshot() == first && f.game.get_autosave());
	f.load_playable_world('TRCSTUDY','scenario');
	test.assert(f.game.get_year() == 2115 && !f.game.get_autosave());
	test.assert(f.game.get('eliminated_5') == true && f.game.get('scenario_settings') == {technology:true,required:234});
	test.assert(f.relationship_flags(0,1,mask) == mask && #sizeof(f.game.get_players()) == 7);
	f.retire();
});

behavior.scenario('Conquer Rover retains its saved move through declined and confirmed replacement', () => {
	const f = test.natural_startup_fixture(48,48,'flat-arid');
	const reader = f.game.has_save('TRACECOLD');
	const rover = () => {
		for (u of f.game.um.get_units()) {
			if (u.get_def().name == 'Unity Rover' && u.get_tile().y == 22) { return u; }
		}
		throw Error('Missing Bunker 118 Unity Rover');
	};
	const west = () => {
		const actor = rover(); const target = f.game.tm.get_tile(actor.get_tile().x - 2,22);
		const event = {}; event.unit = actor; event.tile = target;
		f.game.event('move_unit',event); f.process_events(); f.finish_unit_move(actor.id);
	};
	const sample = (id) => {
		const cities = []; const units = []; const home = {};
		for (city of f.game.bm.get_bases()) {
			const tile = city.get_tile(); const faction = city.get_owner().get_faction().id;
			const production = city.get_production();
			cities :+ [city.name + '',faction + '',tile.x + 0,tile.y + 0,city.get_size(),production.minerals + 0];
			const key = #to_string(city.id); home[key] = city.name + '';
		}
		for (u of f.game.um.get_units()) {
			const tile = u.get_tile(); const key = #to_string(u.get_terraform_home());
			test.assert(#is_defined(home[key]),'Missing home ' + key + ' for ' + u.def);
			units :+ [u.get_def().name + '',u.get_owner().get_faction().id + '',tile.x + 0,tile.y + 0,home[key] + ''];
		}
		#print('CONQUER_ARCHIVE ' + #json_text_exact([id,cities,units,f.game.get_year(),f.game.get_player().get_energy_state().credits + 0,rover().movement + 0.0]));
	};
	if (!reader) {
		#include('./_natural_startup_mechanics')(f);
		f.initialize_declared_players(['SPARTANS','GAIANS','HIVE','UNIVERSITY','MORGANITES','BELIEVERS','PEACEKEEPERS'],'Citizen');
		f.configure_declared_world();
		const scenario = #include('../default/game/world/stock_scenario');
		scenario.prepare(f.game,'conquer'); f.process_events();
		f.with_write(() => { scenario.start(f.game,'conquer'); });
		f.enable_movement(); west();
		const original = f.audit_snapshot();
		f.game.save_game('TRACE'); f.game.save_game('TRACECOLD');
		west(); let refused = false;
		try { f.game.save_game('TRACE',false); } catch { : (err) => { refused = true; } }
		test.assert(refused);
		f.load_playable_world('TRACE'); test.assert(f.audit_snapshot() == original);
		sample('decline');
		f.game.register_event('move_unit',#include('../default/game/event/move_unit'));
		f.enable_movement(); west(); f.game.save_game('TRACE',true);
	} else {
		f.load_playable_world('TRACECOLD'); sample('decline');
		f.game.register_event('move_unit',#include('../default/game/event/move_unit'));
		f.enable_movement(); west(); sample('continued');
	}
	f.load_playable_world('TRACE'); sample('replace');
	test.assert(rover().get_tile().x == 26 && rover().movement == 0.0);
	f.retire();
});

behavior.scenario('Title and in-game selectors preserve the file choice and dispatch only a confirmed load', () => {
	const display = #include('./_ui_mocks').display();
	const f = test.natural_startup_fixture(16,16,'flat-arid');
	const app = {}; app.ui = display.ui; app.game = f.game;
	const loads = []; const closed = [];
	app.load_game = (name,automatic) => { loads :+ [name,automatic]; };
	const open = (title) => {
		#include('../default/ui/parts/game/load_game')(app,'TRACE.SAV',(name) => { closed :+ name; },false,title);
	};
	const click = (text) => {
		const button = display.find('button','text',text);
		test.assert(button != null); button.emit('click',{});
	};
	const field = () => { const fields = display.live('input'); return fields[0]; };
	open(false); test.assert(field().value == 'TRACE.SAV');
	click('OK'); test.assert(display.find('text','text','Mission Year 2169') != null && loads == []);
	click('Cancel'); test.assert(closed == ['TRACE.SAV'] && loads == []);
	open(false); click('OK'); click('OK'); test.assert(loads == [['TRACE.SAV',false]]);
	open(true); click('OK'); test.assert(loads == [['TRACE.SAV',false],['TRACE.SAV',false]]);
	open(true);
	const choices = display.live('choicelist'); const list = choices[0]; list.value = 'auto'; list.emit('select',{value:'auto'}); click('OK');
	test.assert(field().value == 'Alpha Centauri Autosave 1.SAV');
	click('OK'); test.assert(loads[2] == ['Alpha Centauri Autosave 1.SAV',true]);
	f.retire();
});
