// The inventory sends the observed ownership bit. An old Toggle cannot silently
// invert a newer edit. Grants share the research ledger with ordinary awards.
const check = (e) => {
	const d = e.data;
	if (e.caller != 0 || #typeof(d.turn) != 'Int' || d.turn != e.game.get_turn()) { return 'Stale technology editor'; }
	if (#typeof(d.player_id) != 'Int' || d.player_id < 0 || d.player_id > 6 || #typeof(d.target_id) != 'Int' ||
		d.target_id < 0 || d.target_id >= 88 || #typeof(d.owned) != 'Bool') { return 'Invalid technology edit'; }
	let valid = false; for (player of e.game.get_players()) { if (d.player_id == player.id) { valid = true; } }
	if (!valid || d.owned != e.game.technologies.has_tech(d.target_id, d.player_id + 1)) { return 'Technology inventory has changed'; }
	if (!d.owned) { return e.game.validate_technology_grant(d.player_id,d.target_id,0 - 1); }
};
const write_bit = (game, player, id, present) => {
	const row = game.technologies.get(id); let bit = 2;
	for (let i = 0; i < player; i++) { bit = bit * 2; }
	game.technologies.set(id, row[0], row[1] + (present ? bit : (0 - bit)), row[2]);
};
return {
	validate: check,
	apply: (e) => {
		const error = check(e); if (#is_defined(error)) { throw Error(error); }
		const d = e.data; const game = e.game;
		const key = 'editor_tech_' + #to_string(d.player_id) + '_' + #to_string(d.target_id);
		const previous = #is_defined(game.get(key)) ? game.get(key) : 0;
		const receipt = {key: key, version: previous + 1};
		if (d.owned) { write_bit(game, d.player_id, d.target_id, false); }
		else {
			// Only the settled Gaian Advanced Subatomic Theory transition
			// establishes a ranking change in the supplied editor records.
			const faction = game.get_player(d.player_id).get_faction().id;
			const counters = game.get_research_counters(d.player_id);
			const ranking = faction == 'GAIANS' && d.target_id == 12 && counters.ranking == 0 ? 4 : (0 - 1);
			receipt.grant = game.grant_technology(d.player_id,d.target_id,ranking);
			receipt.added = [];
			const player = game.get_player(d.player_id);
			const catalog = game.get('facility_catalog');
			if (#typeof(catalog) == 'Array') {
				const known = {}; for (item of player.get_production_choices()) { known[item.id] = true; }
				try {
					for (facility of catalog) {
						if (facility.technology == d.target_id && !#is_defined(known[facility.id])) {
							player.add_production_choice(facility.id,{type:'facility',id:facility.id + ''});
							receipt.added :+ (facility.id + ''); known[facility.id] = true;
						}
					}
				} catch { : (err) => {
					for (id of receipt.added) { player.remove_production_choice(id); }
					game.rollback_research(receipt.grant); throw Error(err.reason);
				} }
			}
		}
		game.set(key,receipt.version); return receipt;
	},
	rollback: (e) => {
		const r = e.applied; const d = e.data; const game = e.game;
		if (game.get_turn() != d.turn || game.get(r.key) != r.version || game.technologies.has_tech(d.target_id,d.player_id + 1) == d.owned) {
			throw Error('Stale technology edit');
		}
		if (d.owned) { write_bit(game,d.player_id,d.target_id,true); } else {
			if (!game.is_research_receipt_current(r.grant)) { throw Error('Stale research grant'); }
			const player = game.get_player(d.player_id);
			for (city of game.get_bm().get_bases()) {
				if (city.get_owner().id == d.player_id) {
					for (id of r.added) {
						if (city.get_production().choice_id == id) { throw Error('Granted project is in production'); }
						for (queued of city.get_production_queue()) { if (queued == id) { throw Error('Granted project is queued'); } }
					}
				}
			}
			for (id of r.added) { player.remove_production_choice(id); }
			game.rollback_research(r.grant);
		}
		game.set(r.key,r.version - 1);
	},
};
