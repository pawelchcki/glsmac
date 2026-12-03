const behavior = #include('./_behavior');
behavior.scenario('research acquisition event and reversible ownership', () => {
	const f = test.natural_startup_fixture(16, 16, 'flat-arid'); const game = f.game;
	#include('./_natural_startup_mechanics')(f);
	f.initialize_declared_players(['GAIANS','HIVE','UNIVERSITY','MORGANITES','SPARTANS','BELIEVERS','PEACEKEEPERS'], 'Citizen');
	f.configure_declared_world();
	const absent = (0 - 1);
	// The acquisition probes control ownership and previous science. Technology
	// weights and prerequisite selection are outside this projection.
	f.with_write(() => { for (let id = 0; id < 89; id++) { game.technologies.set(id, [absent, absent], 0, [0,0,0,0]); } });
	for (let player = 0; player < 7; player++) {
		const r = initial[player];
		f.set_declared_research(player, r[0], r[1], r[2]);
	}
	game.event('complete_turn', {}); f.process_events();
	test.assert(game.get_turn() == 2);
	const read = () => {
		const players = [];
		for (let player = 0; player < 7; player++) {
			const owned = [];
			for (let id = 0; id < 88; id++) { if (game.technologies.has_tech(id, player + 1)) { owned :+ (id + 0); } }
			players :+ {owned_tech_ids: owned, target_id: game.get_research_state(player).target_id, accumulated: game.get_research_science(player).accumulated};
		}
		return players;
	};
	const exchange = #sizeof(action) == 4;
	const before = read();
	const event = exchange ? 'transfer_research' : 'advance_research';
	const data = exchange ? {from_player: action[0], to_player: action[1], technology: action[2], reciprocal: action[3]} :
		{player_id: 2, turn_id: 2, target_id: action[0], income: action[1], requirement: action[2]};
	const e = {caller: 0}; e.game = game; e.data = data;
	const handler = #include('../default/game/event/' + event);
	test.assert(!#is_defined(handler.validate(e)), 'valid host research action');
	f.with_write(() => { e.applied = handler.apply(e); });
	const after = read();
	if (exchange) { #print('DISCOVERY_STATE|' + #json_text_exact(after)); }
	else {
		for (let i = 0; i < 7; i++) { if (i != 2) { test.assert(after[i] == before[i]); } }
		test.assert(game.get_research_counters(2).discoveries == 1);
		#print('DISCOVERY_STATE|' + #json_text_exact({owned_tech_ids: after[2].owned_tech_ids, accumulated: after[2].accumulated}));
	}
	test.assert(#is_defined(handler.validate(e)), 'replay must be rejected');
	f.with_write(() => { handler.rollback(e); });
	test.assert(read() == before, 'rollback restores all seven research ledgers and ownership masks');
});
