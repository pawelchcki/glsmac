// Declared Council inputs only. Votes, bonuses, eligibility, tallies, change
// receipts and policy effects are read from the production game and renderer policy.
return (technologies, population, contacts) => {
	const f = test.natural_startup_fixture(16, 16, 'flat-arid'); const game = f.game;
	const roster = ['GAIANS', 'HIVE', 'UNIVERSITY', 'MORGANITES', 'SPARTANS', 'BELIEVERS', 'PEACEKEEPERS'];
	#include('./_natural_startup_mechanics')(f); f.initialize_declared_players(roster, 'Citizen'); f.configure_declared_world();
	for (peer of contacts) {
		f.declare_relationship(0, peer, [8, 0, 0, 7, 0, (0 - 1)]);
		f.declare_relationship(peer, 0, [8, 0, 0, 7, 0, (0 - 1)]);
	}
	f.with_write(() => {
		for (id of technologies) { game.technologies.set(id, [(0 - 1), (0 - 1)], 2, [0,0,0,0]); }
		for (player of game.get_players()) {
			const base = game.bm.spawn_base(player, game.tm.get_tile(player.id * 2, 2), {name: 'City ' + #to_string(player.id), facilities: ['HEADQUARTERS']});
			let size = player.id == 0 ? population : 1;
			while (size > 0) { base.create_pop({type: 'DOCTOR'}); size--; }
			if (player.id == 0) { f.capital = base; }
			const energy = player.get_energy_state();
			const credits = player.id == 3 ? 110 : (player.id == 0 ? 11 : 10);
			player.change_energy(credits - energy.credits, energy.credits, game.get_turn());
		}
	});
	f.view = () => { return game.council.view(0); };
	// Exercise the shipping dialog presenter, including the Vote -> picker
	// callback. Only the native drawing surface is replaced by this collector.
	f.dialog = (screen) => {
		let model = null; const p = {}; p.game = game;
		const presenter = #include('../default/ui/parts/game/council_dialog')(p,(view) => { model = view; },(drawer) => {},(event,data) => {});
		const view = f.view();
		if (screen == 'welcome') { presenter.welcome((i) => {}); }
		else if (screen == 'incoming') { presenter.incoming(view); }
		else if (screen == 'agenda') { presenter.agenda(); }
		else { presenter.board(view); if (screen == 'candidates') { model.buttons[0].run(0); } }
		const result = {title:#uppercase(model.title),rows:[],buttons:[],seats:[],votes:[],lines:[],tallies:[]};
		if (model.id == 'result') { result.outcome = #uppercase(model.message); }
		for (value of model.rows) { result.rows :+ #uppercase(value); }
		for (button of model.buttons) { result.buttons :+ #uppercase(button.label); }
		if (#is_defined(model.hud) || #is_defined(model.picker)) {
			const picker = #is_defined(model.picker);
			const left = picker ? model.picker.left : (1024 - model.hud.width + 1) / 2;
			const top = picker ? model.picker.top : 768 - model.hud.bottom - model.hud.height;
			result.rectangles = [];
			for (button of model.buttons) {
				const r = button.bounds;
				result.rectangles :+ [left+r[0],top+r[1],left+r[0]+r[2],top+r[1]+r[3]];
			}
			if (picker) {
				result.row_rectangles = [];
				for (let i = 0; i < #sizeof(model.rows); i++) {
					const y = top + i * model.picker.stride; result.row_rectangles :+ [left,y,left + model.picker.width,y + 20];
				}
			}
		}
		if (#is_defined(model.effect)) { result.effect = #uppercase(model.effect); }
		if (#is_defined(model.seats)) {
			for (seat of model.seats) { result.seats :+ #uppercase(seat.name); result.votes :+ #uppercase(seat.vote); }
		}
		if (#is_defined(model.lines)) { for (line of model.lines) { result.lines :+ #uppercase(line); } }
		if (#is_defined(model.tallies)) { for (line of model.tallies) { result.tallies :+ #uppercase(line); } }
		return result;
	};
	f.contacts = () => {
		const rows = []; for (let i = 0; i < 7; i++) {
			const row = []; for (let j = 0; j < 7; j++) { const flags = game.diplomacy.flags(i,j); row :+ ((flags / 8) % 2 == 1); }
			rows :+ row;
		} return rows;
	};
	f.credits = () => { const credits = []; for (player of game.get_players()) { credits :+ (player.get_energy_state().credits + 0); } return credits; };
	f.reason = (action, value) => { const v = f.view(); return game.council.validate(0, game.get_turn(), v.revision, action, value); };
	f.act = (action, value) => {
		const v = f.view(); const data = {turn: game.get_turn(), revision: v.revision, action: action, value: value};
		game.event('council_action', data); f.process_events();
		const after = f.view(); test.assert(after.revision == v.revision + 1, 'Council action ' + action + ' rejected'); return after;
	};
	f.age = (turn, size) => {
		f.set_declared_turn(turn);
		f.with_write(() => { while (#sizeof(f.capital.get_pops()) > size) { const pops = f.capital.get_pops(); f.capital.destroy_pop(pops[0]); } });
	};
	return f;
};
