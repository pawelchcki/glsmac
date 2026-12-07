const points = (tile, worked) => {
	if (!tile.is_land) { return 0; }
	const items = tile.terraforming;
	let count = 0;
	for (key of ['farm','mine','solar','road','mag_tube','soil_enricher','condenser','mirror','borehole','sensor','airbase','bunker']) {
		if (items[key] == true) { count++; }
	}
	if (worked) { count = count * 2; }
	if (items.borehole == true) { count += 8; }
	if (items.condenser == true) { count += 4; }
	if (items.mirror == true) { count += 4; }
	if (items.forest == true) { count--; }
	return count;
};

// The ranked editor grant and the unranked stock opening are observed. Ordinary
// lab discoveries currently expose an earned count and no measured rank.
// Two points per completed breakthrough is a provisional ecology input.
const research_pressure = (counters) => {
	return counters.ranking > 0 ? counters.ranking : counters.discoveries * 2;
};

const damage = (game, base, minerals, known_ranking) => {
	const owner = base.get_owner();
	const ranking = #is_defined(known_ranking) ? known_ranking : research_pressure(game.get_research_counters(owner.id));
	if (ranking == 0) { return 0; }
	const center = base.get_tile();
	let load = points(center,true);
	for (tile of base.get_workable_tiles()) {
		const worker = tile.get('working_pop');
		load += points(tile,#is_defined(worker) && worker.get_base() == base);
	}
	const history = game.get_tm().get_ecology_history(owner.id);
	return #js_call('game/ecology','compute',{
		schema:1, raw_minerals:minerals, terrain_load:load, clean_minerals_modifier:history.clean,
		tech_ranking:ranking, planet:owner.get_social_state().ratings[7], genejack:base.has_facility('GENEJACK_FACTORY'),
		tree_farm:base.has_facility('TREE_FARM'), hybrid_forest:base.has_facility('HYBRID_FOREST'),
		preserve:base.has_facility('CENTAURI_PRESERVE'),
	}).damage;
};

// The scoped captures do not measure random flare frequency or duration.
// Ordinary campaigns use a late-opening eligibility window and a host roll.
const solar_upkeep = (game) => {
	if (game.get_turn() < 25 || #include('custom_rules').enabled(game,'no_random_events')) { return; }
	const tm = game.get_tm(); const climate = tm.get_climate();
	if (climate.sunspots != 0 || game.random.get_int(1,100) != 1) { return; }
	game.event('schedule_climate',{pending:climate.pending,progress:climate.progress,threshold:climate.threshold,
		increment:climate.increment,sunspots:game.random.get_int(10,20)});
};

return {
	research_pressure:research_pressure,solar_upkeep:solar_upkeep,
	points: points,
	damage: damage,
	configure: (game) => {
		game.set('city_eco_damage',damage);
		game.on('turn',(e) => {
			if (!game.is_master()) { return; }
			solar_upkeep(game);
			for (base of game.get_bm().get_bases()) {
				const ranking = research_pressure(game.get_research_counters(base.get_owner().id));
				const value = ranking == 0 ? 0 : damage(game,base,base.get_intake().MINERALS,ranking);
				if (value > 0) {
					const request = {base:base,turn:game.get_turn(),damage:value,roll:game.random.get_int(0,99)};
					if (request.roll < value) {
						const sites = [];
						const origin = base.get_tile();
						const tm = game.get_tm();
						const width = tm.get_map_width(); const height = tm.get_map_height();
						for (let dy = (0-5); dy <= 5; dy++) {
							for (let dx = (0-5); dx <= 5; dx++) {
								const y = origin.y + dy; const x = (origin.x + dx + width * 6) % width;
								if (y >= 0 && y < height && x % 2 == y % 2 && dx * dx + dy * dy <= 26) {
									const tile = tm.get_tile(x,y);
									if (tile.is_land && !tile.features.xenofungus && tile.get_base() == null) { sites :+ tile; }
								}
							}
						}
						if (#sizeof(sites) > 0) { const i = game.random.get_int(0,#sizeof(sites)-1); const site = sites[i]; request.x = site.x; request.y = site.y; }
					}
					game.event('respond_to_ecology',request);
				}
			}
		});
	},
};
