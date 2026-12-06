const ranking = (data) => { return #is_defined(data.ranking) ? data.ranking : (0 - 1); };
return {
	validate: (e) => {
		if (e.caller != 0) { return 'Only the host can grant technology'; }
		if (#typeof(e.data.player_id) != 'Int' || #typeof(e.data.target_id) != 'Int' || #typeof(ranking(e.data)) != 'Int') { return 'Invalid technology grant'; }
		if (#is_defined(e.data.free_remaining) && (#typeof(e.data.free_remaining) != 'Int' || e.data.free_remaining < 0 || e.data.free_remaining > 87 || e.game.get_turn() != 2)) { return 'Invalid opening grant count'; }
		return e.game.validate_technology_grant(e.data.player_id, e.data.target_id, ranking(e.data));
	},
	apply: (e) => {
		const receipt = e.game.grant_technology(e.data.player_id, e.data.target_id, ranking(e.data));
		if (#is_defined(e.data.free_remaining) && #is_defined(e.game.get('workshop_rules'))) {
			receipt.discovered = e.data.target_id + 0;
			return #include('../workshop_research').publish(e,receipt);
		}
		return receipt;
	},
	rollback: (e) => { #include('../workshop_research').rollback(e); },
};
