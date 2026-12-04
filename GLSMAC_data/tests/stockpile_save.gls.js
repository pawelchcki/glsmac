const behavior = #include('./_behavior');
behavior.scenario('one saved two-mineral city funds either its Formers project or Stockpile Energy',() => {
	const f = test.natural_startup_fixture(16,16,'flat-arid');
	#include('./_natural_startup_mechanics')(f);
	f.initialize_single_player('GAIANS','Citizen'); f.start_world();
	const mine = (game) => {
		for (base of game.bm.get_bases()) { if (base.get_owner().id == game.get_player().id) { return base; } }
		throw Error('Expected first city');
	};
	const city = mine(f.game);
	f.with_write(() => { const p = city.get_production(); p.minerals = 12; city.restore_production(p,''); });
	f.game.save_game('STOCKPAIR');
	const run = (stock) => {
		f.load_playable_world('STOCKPAIR');
		const game = f.game; #include('../default/game/events')(game);
		// Restore production script handlers on the fresh native fixture. Its
		// actor and definition tables have already been loaded from the save.
		const handlers = {};
		for (key of ['get_bm','get_tm','get_players','get_turn','get','set','is_master','diplomacy','technologies']) { handlers[key] = game[key]; }
		handlers.event = (name,data) => {
			if (name != 'define_base_facility' && name != 'define_base_pop') { game.event(name,data); }
		};
		let start = null;
		handlers.on = (name,cb) => { if (name == 'start') { start = cb; } else { game.on(name,cb); } };
		#include('../default/game/bases')(handlers);
		start({});
		game.tm.on('get_tile_resources',(e) => {
			return e.tile.get_base() == null ? {NUTRIENTS:0,MINERALS:0,ENERGY:0} : {NUTRIENTS:2,MINERALS:2,ENERGY:2};
		});
		const base = mine(game); const player = base.get_owner();
		const before = player.get_energy_state().credits;
		if (stock) { game.event('set_base_production',{base:base,choice_id:'STOCKPILE_ENERGY'}); f.process_events(); }
		const project = stock ? 'STOCKPILE_ENERGY' : 'FORMERS';
		test.assert(base.get_production().choice_id == project && base.get_production().minerals == 12);
		const convert = #include('../default/game/stockpile');
		test.assert(convert.last(game,base) == 0 && game.get('f_base_get_pending_production')(base) == 2);
		game.event('complete_turn',{}); f.process_events(); f.iterate();
		test.assert(game.get_year() == 2102 && base.get_production().choice_id == project);
		test.assert(base.get_production().minerals == (stock ? 12 : 14) && convert.last(game,base) == (stock ? 1 : 0));
		#print('STOCKPILE_BRANCH ' + #json_text_exact([project + '',game.get_year(),base.get_production().minerals + 0,convert.last(game,base)]));
		return player.get_energy_state().credits - before;
	};
	const control = run(false); const stockpile = run(true);
	test.assert(stockpile - control == 1);
	#print('STOCKPILE_DELTA ' + #to_string(stockpile - control));
	f.game.save_game('STOCKAFTER'); f.load_playable_world('STOCKAFTER');
	test.assert(#include('../default/game/stockpile').last(f.game,mine(f.game)) == 1);
	f.retire();
});
