// Declared seven-player opening and real map command queue. Retain the same
// world across Preferences and compare its positions before and after each edit.
return () => {
	const initial = [];
	const bases = [[19,67],[1,3],[12,8],[37,53],[32,20],[9,13],[14,60]];
	const techs = [6,43,2,1,5,4,0];
	for (let i = 0; i < 7; i++) {
		const relation = [];
		for (let j = 0; j < 8; j++) { relation :+ [0,0,0,0,0,(0 - 1)]; }
		initial :+ [relation,0,[techs[i] + 0],bases[i][0] + 0,bases[i][1] + 0,i == 4 ? 1 : 0];
	}
	const f = #include('./_diplomacy_replay')(initial,false);
	const game = f.game;
	// The declared-world harness pauses turns for manual movement. This case
	// begins with stock automatic turn ending until Preferences changes it.
	game.set_auto_end_turn(true);
	const initial_units = game.tm.get_tile(19,67).get_units(); const unit = initial_units[0];
	f.move_scout = () => {
		const args = {}; args.unit = unit; args.tile = game.tm.get_tile(20,68);
		game.event('move_unit', args); f.process_events(); f.finish_unit_move(unit.id); f.process_events();
	};
	f.world_view = () => {
		const view = {players: [], bases: [], units: []};
		for (player of game.get_players()) {
			const owned = []; const slot = player.id + 1;
			const count = #sizeof(game.get('technology_rules'));
			for (let tech = 0; tech < count; tech++) {
				if (game.technologies.has_tech(tech,slot)) { owned :+ (tech + 0); }
			}
			view.players :+ [slot,player.type == 'human',player.get_faction().id + '',owned,
				game.get_research_state(player.id).target_id,game.get_research_science(player.id).accumulated];
		}
		for (base of game.bm.get_bases()) {
			const tile = base.get_tile(); view.bases :+ [base.get_owner().id + 1,tile.x + 0,tile.y + 0,base.get_size()];
		}
		for (id of f.audit_inspect().unit_ids) {
			const actor = game.um.get_unit(id); const tile = actor.get_tile();
			const definition = actor.get_def();
			view.units :+ [actor.owner + 1,definition.name + '',tile.x + 0,tile.y + 0,
				#round((definition.movement_per_turn - actor.movement) * 3.0),actor.get_terraforming().work_units];
		}
		return view;
	};
	return f;
};
