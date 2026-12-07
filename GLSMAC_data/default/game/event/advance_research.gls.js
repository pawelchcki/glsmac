const bonus = #include('../research_bonus');
const workshop = #include('../workshop_research');
return {
	validate: (e) => {
		if (e.caller != 0) { return 'Only the host can advance research'; }
		for (field of ['player_id', 'turn_id', 'target_id', 'income', 'requirement']) {
			if (#typeof(e.data[field]) != 'Int') { return 'Invalid research plan'; }
		}
		return e.game.validate_research_advance(e.data.player_id, e.data.turn_id, e.data.target_id, e.data.income, e.data.requirement);
	},
	apply: (e) => {
		const first = bonus.candidate(e.game,e.data.player_id,e.data.target_id);
		const receipt = e.game.advance_research(e.data.player_id, e.data.turn_id, e.data.target_id, e.data.income, e.data.requirement);
		if (#is_defined(receipt.discovered) && first && bonus.available(e.game,e.data.player_id) &&
			e.game.get_research_state(e.data.player_id).target_id != 44) {
			bonus.change(e.game,e.data.player_id,true); receipt.bonus_technology = 44;
		}
		if (#is_defined(e.game.get('workshop_rules'))) {
			try { return workshop.publish(e,receipt); }
			catch { : (err) => {
				if (#is_defined(receipt.bonus_technology)) { bonus.change(e.game,e.data.player_id,false); }
				throw Error(err.reason);
			} }
		}
		return receipt;
	},
	rollback: (e) => {
		const awarded = #is_defined(e.applied.bonus_technology);
		if (awarded && !e.game.technologies.has_tech(44,e.data.player_id + 1)) { throw Error('University bonus technology is stale'); }
		workshop.rollback(e);
		if (awarded) { bonus.change(e.game,e.data.player_id,false); }
	},
};
