const energy = #include('../energy_income');
const validate = (e) => {
	if (#typeof(e.caller) != 'Int' || e.caller != 0) { return 'Only host can collect completed-turn energy'; }
	for (field of ['player_id','turn_id','income','expected_balance']) {
		if (#typeof(e.data[field]) != 'Int') { return 'Invalid energy income plan'; }
	}
	if (!e.game.is_started() || e.data.turn_id <= 0 || e.data.turn_id != e.game.get_turn() || e.data.income < 0) { return 'Energy income turn is stale'; }
	const player = energy.resolve(e.game, e.data.player_id);
	if (player == null || (#typeof(player.is_alive) == 'Callable' && !player.is_alive())) { return 'Energy owner is not live'; }
	if (e.data.local_upkeep == true) {
		if (#is_defined(e.data.budget_year) || !#include('../computer_production').offline(e.game) || player.type != 'human' ||
			player.id != e.game.get_player().id || e.game.is_turn_complete(player.id)) { return 'Income requires the current local seat'; }
	} else if (#is_defined(e.data.budget_year)) {
		if (!energy.ordered_budget(e.game) || player.type != 'computer' ||
			e.data.budget_year != e.data.turn_id - 1 || e.game.get_active_faction_slot() != player.id + 1) {
			return 'Income requires the active rival budget';
		}
	} else {
		if (player.type == 'computer' && energy.ordered_budget(e.game)) { return 'Rival income requires its faction upkeep'; }
		for (p of e.game.get_players()) {
			if ((#typeof(p.is_alive) != 'Callable' || p.is_alive()) && !e.game.is_turn_complete(p.id)) { return 'Energy collection requires every completed turn'; }
		}
	}
	const state = player.get_energy_state();
	if (state.credits != e.data.expected_balance || state.last_income_turn >= e.data.turn_id ||
		e.data.income > 9223372036854775807 - state.credits || e.data.income != energy.income(e.game, player.id,e.data.budget_year)) { return 'Energy income plan changed'; }
};
return {
	validate: validate,
	apply: (e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		const player = energy.resolve(e.game, e.data.player_id);
		const due = energy.maintenance(e.game, player.id,e.data.budget_year);
		const hurry = #include('../computer_hurry')(e.game,player,e.data.budget_year);
		const result = {owner: player.id + 0}; result.player = player; result.hurry = hurry;
		try {
			if (hurry != null) {
				hurry.token = player.change_energy(0 - hurry.debit,hurry.credits,e.data.turn_id);
				hurry.base.restore_production(hurry.after,'');
			}
			result.token = player.credit_energy_income(e.data.income,e.data.turn_id);
			if (due > 0) {
				const balance = player.get_energy_state().credits; const paid = #min(balance, due);
				if (paid > 0) { result.fee_token = player.change_energy(0 - paid, balance, e.data.turn_id); }
			}
		} catch { : (err) => {
			if (#is_defined(result.token)) { player.rollback_energy(result.token); }
			if (hurry != null && #is_defined(hurry.token)) {
				hurry.base.restore_production(hurry.before,''); player.rollback_energy(hurry.token);
			}
			throw Error(err.reason);
		} }
		return result;
	},
	rollback: (e) => {
		const player = energy.resolve(e.game,e.applied.owner);
		if (player == null || player != e.applied.player) { throw Error('Energy receipt owner retired'); }
		const hurry = e.applied.hurry;
		if (hurry != null && hurry.base.get_production() != hurry.after) { throw Error('Computer hurry city changed'); }
		const tokens = []; if (#is_defined(e.applied.fee_token)) { tokens :+ (e.applied.fee_token + 0); }
		tokens :+ (e.applied.token + 0); if (hurry != null) { tokens :+ (hurry.token + 0); }
		if (#sizeof(tokens) == 1) { player.validate_energy_rollback(e.applied.token); player.rollback_energy(e.applied.token); }
		else {
			player.validate_energy_rollback_sequence(tokens);
			if (hurry != null) { hurry.base.restore_production(hurry.before,''); }
			player.rollback_energy_sequence(tokens);
		}
	},
};
