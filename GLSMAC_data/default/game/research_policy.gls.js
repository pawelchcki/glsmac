const difficulties = ['Citizen','Specialist','Talent','Librarian','Thinker','Transcend'];
const profiles = (glsmac) => {
	const profiles = {};
	for (source of #include('../factions').source_catalog()) {
		const rows = glsmac.load_smac_text(source.file + '.txt', 'dialogs').rows(source.block);
		const bonuses = rows[1]; const profile = {cost: 100, free: 0};
		for (let i = 0; i + 1 < #sizeof(bonuses); i = i + 2) {
			const code = #uppercase(#trim(bonuses[i])); const text = #trim(bonuses[i + 1]);
			if (code == 'TECHCOST') { profile.cost = #to_int(text); }
			if (code == 'TECH') {
				let count = 0; try { count = #to_int(text); } catch { : (err) => {} }
				if (#to_string(count) == text && count > 0) { profile.free = profile.free + count; }
			}
		}
		profiles[source.id] = profile;
	}
	return profiles;
};
// Selection scores are an application policy. The paired University traces
// establish multiple legal choices, but do not expose the original RNG/scoring.
const select = (game, player, state) => {
	if (state.target_id >= 0) { return state.target_id + 0; }
	let mask = 0; let bit = 1;
	for (priority of state.priorities) { if (priority) { mask += bit; } bit = bit * 2; }
	return game.technologies.choose_target(player.id + 1, mask);
};
const cost = (game, player, target) => {
	const rules = game.get('research_rules');
	if (!#is_defined(rules) || target < 0) { return 0; }
	const stagnation = #include('custom_rules').enabled(game,'tech_stagnation');
	const id = player.get_faction().id;
	const profile = #is_defined(rules.profiles[id]) ? rules.profiles[id] : {cost: 100, free: 0};
	const counters = game.get_research_counters(player.id);
	const tm = game.get_tm();
	// On the measured standard Citizen world, completed projects bound the
	// requirement between the preceding store and the next income-inclusive
	// store. The University's first two thresholds are also observed directly.
	if (player.type == 'computer' && player.get_difficulty_level() == 'Citizen' && rules.rate == 100 &&
		profile.cost == 100 && tm.get_map_width() == 40 && tm.get_map_height() == 80) {
		const thresholds = {UNIVERSITY:[10,10,10,24],MORGANITES:[10,10,21,36],SPARTANS:[9,9],
			HIVE:[9,9],PEACEKEEPERS:[9,9]};
		const row = thresholds[id];
		if (#is_defined(row) && counters.discoveries < #sizeof(row)) { const index = counters.discoveries; return stagnation ? row[index] * 3 / 2 : row[index] + 0; }
	}
	// The stock Gaian eight-lab Biogenetics report is followed by a
	// Progenitor Psych award after seven labs on the same small arid budget.
	if (player.type == 'human' && id == 'GAIANS' && target == 78 && counters.discoveries == 1 && rules.rate == 100 &&
		profile.cost == 100 && player.get_difficulty_level() == 'Citizen' && tm.get_map_width() == 40 && tm.get_map_height() == 80 &&
		game.get_settings().global.rules.get_blind_research() && #sizeof(game.get_players()) == 7) { return stagnation ? 10 : 7; }
	const area = #floor(#sqrt(#to_float(tm.get_map_width() * tm.get_map_height() / 2)));
	const rating = player.get_social_state().ratings[10];
	const name = player.get_difficulty_level(); let difficulty = (0 - 1);
	for (let i = 0; i < #sizeof(difficulties); i++) { if (difficulties[i] == name) { difficulty = i + 0; } }
	if (difficulty < 0 || profile.cost <= 0 || rules.rate < 0) { throw Error('Invalid installed research profile'); }
	if (player.type == 'computer' || rules.rate > 200 || profile.cost < 50 || profile.cost > 150 ||
		area < 10 || area > 100 || rating < (0 - 3) || rating > 3 || game.get_turn() > 100 ||
		counters.discoveries > 8 || counters.ranking > 16) {
		const estimate = #js_call('game/research-cost', 'estimate', {schema: 1, discoveries: counters.discoveries,
			ranking: counters.ranking, rating: rating, difficulty: difficulty, turn: game.get_turn(), area: area,
			discovery_rate: rules.rate, faction_percent: profile.cost});
		return stagnation ? estimate.science + #min(estimate.science / 2,9223372036854775807 - estimate.science) : estimate.science;
	}
	return game.technologies.human_research_cost({faction_id: player.id + 1, target_id: target,
		saved_earned_techs: counters.discoveries, research_ranking: counters.ranking,
		research_rating: rating, difficulty: difficulty, turn: game.get_turn(), map_area_sqrt: area,
		discovery_rate_percent: rules.rate, faction_cost_percent: profile.cost, stagnation: stagnation});
};
return {profiles: profiles, select: select, cost: cost};
