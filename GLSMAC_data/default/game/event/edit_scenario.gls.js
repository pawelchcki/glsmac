const scenario = #include('../scenario');
const read = (game,d) => {
	if (d.kind == 'editor_used') { return game.victory.view().cheated; }
	if (d.kind == 'year') { return game.get_year(); }
	if (d.kind == 'energy') { return game.get_player(d.player).get_energy_state().credits; }
	if (d.kind == 'custom') {
		const rules = game.get_settings().global.rules;
		return (rules.get_blind_research() ? 1 : 0) + (rules.get_do_or_die() ? 2 : 0) + (rules.get_classic_governors() ? 4 : 0) + (game.victory.view().cooperative ? 8 : 0);
	}
	const data = scenario.settings(game);
	if (d.kind == 'parameters') {
		const row = game.diplomacy.editor(0,0);
		if (row.sunspots > 0) { data.parameters[6] = row.sunspots + 0; }
		else { data.parameters[6] = data.parameters[6] == (0-1) ? (0-1) : 0; }
	}
	return data[d.kind];
};
const validate = (e) => {
	const d = e.data;
	if (e.caller != 0 || !e.game.is_started() || !#include('../computer_production').offline(e.game) || d.turn != e.game.get_turn()) { return 'Scenario edit requires the current single-player turn'; }
	if (d.kind == 'editor_used') {
		if (d.before != false || d.after != true || read(e.game,d) != d.before) { return 'Invalid editor activation'; }
		return;
	}
	if (d.kind != 'rules' && d.kind != 'victory' && d.kind != 'parameters' && d.kind != 'year' && d.kind != 'energy' && d.kind != 'custom') { return 'Unknown scenario setting'; }
	if (d.kind == 'energy') {
		let live = false; for (player of e.game.get_players()) { if (d.player == player.id) { live = true; } }
		if (!live) { return 'Unknown faction'; }
	}
	if (read(e.game,d) != d.before) { return 'Scenario setting has changed'; }
	if (d.kind == 'parameters') {
		if (#typeof(d.after) != 'Array' || #sizeof(d.after) != 7) { return 'Invalid parameters'; }
		let i = 0;
		for (value of d.after) {
			if (#typeof(value) != 'Int' || value > 32767 || value < (i == 6 ? (0-1) : 0)) { return 'Invalid scenario parameter'; }
			i++;
		}
		if (d.after[5] < d.after[4]) { return 'Final year precedes starting year'; }
	} else {
		const limit = d.kind == 'custom' ? 15 : (d.kind == 'victory' ? 8191 : 32767);
		if (#typeof(d.after) != 'Int' || d.after < 0 || d.after > limit) { return 'Invalid scenario setting'; }
	}
};
const custom = (rules,mask) => {
	rules.set_blind_research(mask % 2 == 1); rules.set_do_or_die((mask / 2) % 2 == 1); rules.set_classic_governors((mask / 4) % 2 == 1);
};
const configure = (game,s) => {
	return game.victory.configure(s.owner,s.enemy,s.final_year,s.required_objectives,s.points_per_objective,s.victory_bonus,s.initial_objectives,s.cooperative,s.cheated);
};
return {
	read:read,validate:validate,
	apply:(e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		const d = e.data; const game = e.game;
		const receipt = {};
		if (d.kind == 'editor_used') {
			const config = game.victory.view(); config.cheated = true; configure(game,config); return receipt;
		}
		if (d.kind == 'energy') {
			if (d.after != d.before) { receipt.energy = game.get_player(d.player).change_energy(d.after-d.before,d.before,d.turn); }
		} else {
			if (d.kind == 'year') { game.set('scenario_year_offset',d.after-2100-d.turn); }
			else {
				if (d.kind == 'custom') {
					const config = game.victory.view(); config.cooperative = (d.after / 8) % 2 == 1;
					receipt.config = configure(game,config); custom(game.get_settings().global.rules,d.after);
				}
				else {
					const data = scenario.settings(game); receipt.settings = #clone(data);
					if (d.kind == 'parameters') {
						const settings = game.victory.view();
						settings.owner = settings.owner < 0 ? e.caller : settings.owner;
						settings.final_year = d.after[5]; settings.required_objectives = d.after[0];
						settings.points_per_objective = d.after[2]; settings.victory_bonus = d.after[3]; settings.cheated = true;
						receipt.config = configure(game,settings);
						if (d.before[6] != d.after[6]) {
							const row = game.diplomacy.editor(0,0);
							const edit = {kind:'sunspots',from:0,revision:row.revision,changes:[{to:0,before:row.sunspots,after:#max(0,d.after[6])}]};
							if (edit.changes[0].before != edit.changes[0].after) {
								try { receipt.sunspots = game.diplomacy.apply_edit(0,edit); }
								catch { : (err) => { configure(game,receipt.config); throw err; } }
							}
						}
					}
					data[d.kind] = d.kind == 'parameters' ? #clone(d.after) : d.after + 0; game.set('scenario_settings',data);
				}
			}
		}
		return receipt;
	},
	rollback:(e) => {
		const game = e.game; const d = e.data; const r = e.applied;
		if (d.turn != game.get_turn() || read(game,d) != d.after) { throw Error('Scenario edit has expired'); }
		if (d.kind == 'editor_used') {
			const config = game.victory.view(); config.cheated = d.before; configure(game,config); return;
		}
		if (#is_defined(r.energy)) { game.get_player(d.player).rollback_energy(r.energy); }
		if (d.kind == 'year') { game.set('scenario_year_offset',d.before-2100-d.turn); }
		if (d.kind == 'custom') { custom(game.get_settings().global.rules,d.before); }
		if (#is_defined(r.sunspots)) { game.diplomacy.rollback(r.sunspots); }
		if (#is_defined(r.config)) { configure(game,r.config); }
		if (#is_defined(r.settings)) { game.set('scenario_settings',r.settings); }
	},
};
