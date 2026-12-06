const winner = (game) => {
	if (#typeof(game.get_players) != 'Callable') { return null; }
	for (player of game.get_players()) {
		if (#typeof(player.has_project) == 'Callable' && player.has_project('ASCENT_TO_TRANSCENDENCE')) { return player; }
	}
	return null;
};
const score = (game, player) => {
	let population = 0; let technology = 0; let projects = 0;
	for (base of game.get_bm().get_bases()) {
		if (base.get_owner().id == player.id) {
			population += base.get_size(); const facilities = base.get_facilities(true);
			for (id in facilities) { if (facilities[id].project) { projects += 25; } }
		}
	}
	for (let id = 0; id < 88; id++) { if (game.technologies.has_tech(id,player.id + 1)) { technology++; } }
	const objectives = #max(0,2000 - 2 * game.get_turn());
	const total = population + technology + projects + objectives;
	const life = game.get_settings().global.map.native_lifeforms;
	const adjustment = life <= 0.25 ? (0 - total / 4) : (life >= 0.75 ? total / 4 : 0);
	return {population:population,technology:technology,projects:projects,objectives:objectives,life:adjustment,total:total + adjustment};
};
return {winner:winner,score:score};
