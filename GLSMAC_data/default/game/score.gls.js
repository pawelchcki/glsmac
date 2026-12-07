const difficulty_index = (name) => {
	const key = #lowercase(name);
	if (key == 'citizen') { return 0; }
	if (key == 'specialist') { return 1; }
	if (key == 'talent') { return 2; }
	if (key == 'librarian') { return 3; }
	if (key == 'thinker') { return 4; }
	if (key == 'transcend') { return 5; }
	return (0 - 1);
};
// Take one snapshot before opening the first modal. Score, Archives and the
// ranking board must describe the same completed game even after continuation.
return (game, kind, details) => {
	const player = game.get_player();
	const faction = player.get_faction();
	let population = 0; let technology = 0; let projects = 0;
	for (base of game.get_bm().get_bases()) {
		if (base.get_owner().id == player.id) {
			population += base.get_size();
			const facilities = base.get_facilities(true);
			for (id in facilities) { if (facilities[id].project) { projects++; } }
		}
	}
	for (let id = 0; id < 88; id++) {
		if (game.technologies.has_tech(id, player.id + 1)) { technology++; }
	}
	const life = game.get_settings().global.map.native_lifeforms;
	const input = {ending:kind, turn:game.get_turn(), population:population, technologies:technology, projects:projects,
		lifePercent:life <= 0.25 ? (0 - 25) : (life >= 0.75 ? 25 : 0), difficulty:player.get_difficulty_level(),
		objectives:#is_defined(details.objectives) ? details.objectives : 0,
		pointsPerObjective:#is_defined(details.points_per_objective) ? details.points_per_objective : 0,
		victoryBonus:#is_defined(details.victory_bonus) ? details.victory_bonus : 0};
	const score = #js_call('game/score','calculate',input);
	const diff = difficulty_index(input.difficulty);
	const rating = diff >= 0
		? TracedRules.diplomacy.endgame_rating_percent({
			faction_id: player.id + 1,
			difficulty: diff,
			intense_rivalry: false,
			score_points: score.total + 0,
		})
		: score.rating;
	const identity = faction.identity;
	const record = {faction:faction.id, people:identity[2], leader:#trim(identity[4] + ' ' + identity[0]),
		difficulty:input.difficulty, ending:kind, year:game.get_year(), score:score.total, rating:rating,
		energy:player.get_energy_state().credits, population:population, technologies:technology, projects:projects};
	return {record:record, rows:score.rows, adjective:identity[3]};
};
