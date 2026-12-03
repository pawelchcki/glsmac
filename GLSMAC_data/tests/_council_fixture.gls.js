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
