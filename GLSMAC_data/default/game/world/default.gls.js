/*
	normal game start
 */

return (game, starting_sites) => {

	// variables
	const players = game.get_players();
	const players_count = #sizeof(players);
	const tm = game.get_tm();
	const starting_units = game.get('starting_unit_rules');
	if (!#is_defined(starting_units) || #sizeof(starting_units) != 3) { throw Error('Basic installed unit rules are required for startup'); }
	const map_width = tm.get_map_width();
	const map_height = tm.get_map_height();
	const optimal_base_distance = #max((map_width + map_height) / 2 / players_count, 2);
	let tiles_with_bases = [];

	// functions
	const get_good_starting_base_location = (is_naval_faction) => {
		// find a good tile for starting base
		// very simple for now, TODO: improve/optimize

		// to prevent infinite loop on tiny maps with lots of players
		const max_tries = 1000;
		let tries = 0;

		// will gradually decrease min base distance when struggling to find suitable tile
		let min_base_distance = optimal_base_distance;
		const decrease_min_base_distance_every = max_tries / players_count;

		let next_min_base_distance_decrease_at = decrease_min_base_distance_every;
		while (tries < max_tries) {
			const x = game.random.get_int(0, map_width - 1);
			const y = game.random.get_int(0, map_height - 1);
			if (x % 2 != y % 2) {
				// wrong oddity, try again
				tries++;
				continue;
			}
			const tile = tm.get_tile(x, y);
			if (tile.is_water == is_naval_faction) { // naval factions start in water, others on land
				// check that no existing bases are too close
				let is_ok = true;
				for (other of tiles_with_bases) {
					if (tm.get_distance(tile, other) < min_base_distance) {
						is_ok = false; // to close
						break;
					}
				}
				if (is_ok) {
					return tile;
				} else {
					if (tries >= next_min_base_distance_decrease_at) {
						// reduce base distance to increase chance of finding tile
						next_min_base_distance_decrease_at = tries + decrease_min_base_distance_every;
						if (min_base_distance > 2) {
							min_base_distance--;
						}
					}
				}
			}
			tries++;
		}
		throw Error('Failed to find good tile for base (try again, or try larger map or fewer players)');
	};

	// Find every starting tile before emitting events. A later placement failure
	// must not leave earlier players with partial production choices or spawns.
	if (#is_defined(starting_sites) && #sizeof(starting_sites) != players_count) {
		throw Error('Expected one starting site per player');
	}
	for (player of players) {
		const faction = player.get_faction();
		if (#is_defined(starting_sites)) {
			const index = #sizeof(tiles_with_bases);
			const site = starting_sites[index];
			const tile = tm.get_tile(site[0],site[1]);
			if (tile.is_water != faction.is_naval) { throw Error('Starting site has the wrong terrain for this faction'); }
			for (other of tiles_with_bases) { if (other == tile) { throw Error('Duplicate starting site'); } }
			tiles_with_bases :+ tile;
		} else { tiles_with_bases :+ get_good_starting_base_location(faction.is_naval); }
	}

	// initialize each player in game
	let player_index = 0;
	const extra_pods = [];
	for (player of players) {

		const faction = player.get_faction();

		const tile = tiles_with_bases[player_index];
		player_index++;

		const energy_rules = game.get('energy_rules');
		if (!#is_defined(energy_rules)) { throw Error('Installed initial energy rules are required for startup'); }
		const initial_credits = energy_rules.starting_credits + faction.economy_bonuses.starting_energy;
		// Explicit current-version new-world eligibility is distinct from an
		// unfunded legacy/received player. Never turn a load or retry into a grant.
		if (!#is_defined(player.validate_initial_energy(initial_credits))) {
			game.event('initialize_energy', {player_id:player.id + 0,credits:initial_credits});
		}

		// initial production choices (TODO: technologies)
		const catalog = #typeof(game.has) == 'Callable' && game.has('facility_catalog') ? game.get('facility_catalog') : undefined;
		if (#typeof(catalog) == 'Array') {
			for (entry of catalog) {
				let eligible = entry.token == 'None';
				for (tech of faction.starting_technologies) { if (tech == entry.token) { eligible = true; } }
				if (eligible) { game.event('add_production_choice', {player:player,id:entry.id,data:{type:'facility',id:entry.id}}); }
			}
		} else {
			game.event('add_production_choice', {player:player,id:'RECYCLING_TANKS',data:{type:'facility',id:'RECYCLING_TANKS'}});
		}
		game.event('add_production_choice', {
			player: player,
			id: 'STOCKPILE_ENERGY',
			data: {
				type: 'custom',
				render: {
					type: 'sprite',
					file: 'facs/fac038.pcx',
					x: 0,
					y: 0,
					w: 215,
					h: 215,
				},
				hint: 'Minerals to Energy',
			},
		});
		let initial_project = #undefined;
		let initial_rows = 0;
		if (faction.is_naval) {
			const scout = starting_units[2];
			game.event('add_production_choice',{player:player,id:scout.choice,data:{type:'unit',id:scout.id,
				cost:scout.rows * 10,cost_rows:scout.rows,population_cost:0}});
			initial_project = scout.choice + ''; initial_rows = scout.rows + 0;
		} else {
			for (unit of starting_units) {
				let available = unit.prerequisite == 'None';
				for (token of faction.starting_technologies) { if (token == unit.prerequisite) { available = true; } }
				if (available) {
					game.event('add_production_choice', {player: player, id: unit.choice,
						data: {type: 'unit', id: unit.id, cost: unit.rows * 10, cost_rows: unit.rows, population_cost: unit.population}});
					if (unit.id == 'ColonyPod' || unit.id == 'Formers') { initial_project = unit.choice + ''; initial_rows = unit.rows + 0; }
				}
			}
		}

		// User-requested technology waiver affects worker availability only. Keep
		// the original opening project calculation separate from these new choices.
		if (game.get_settings().global.rules.get_terraforming_policy().ignore_technologies) {
			for (unit of starting_units) {
				if (unit.weapon_mode == 9) {
					let already_available = !faction.is_naval && unit.prerequisite == 'None';
					if (!faction.is_naval) {
						for (token of faction.starting_technologies) { if (token == unit.prerequisite) { already_available = true; } }
					}
					if (!already_available) {
						game.event('add_production_choice', {player: player, id: unit.choice,
							data: {type: 'unit', id: unit.id, cost: unit.rows * 10, cost_rows: unit.rows, population_cost: unit.population}});
					}
				}
			}
			const sea_former = game.get('sea_former_rule');
			if (#is_defined(sea_former) && sea_former != null) {
				game.event('add_production_choice', {player: player, id: sea_former.choice,
					data: {type: 'unit', id: sea_former.id, cost: sea_former.rows * 10, cost_rows: sea_former.rows, population_cost: 0}});
			}
		}

		// spawn headquarters base
		const headquarters = {
			owner: player,
			tile: tile,
			facilities: [
				'HEADQUARTERS',
			],
		};
		if (#is_defined(initial_project)) {
			let bonus = #undefined;
			if (player.is_master) {
				bonus = game.get_initial_production_bonus(initial_rows);
			}
			if (player.type == 'computer' && !faction.is_naval) {
				headquarters.production_choice = 'SCOUT_PATROL';
				headquarters.opening_scout = true;
			} else if (#is_defined(bonus)) {
				// A creation plan precedes the first production tick. Ordinary
				// active-turn selections retain their existing processing epoch.
				headquarters.initial_production = {choice_id: initial_project + '', minerals: bonus + 0};
			} else {
				headquarters.production_choice = initial_project + '';
			}
		}
		if (faction.id == 'HIVE' && game.get('perimeter_available') == true) { headquarters.facilities :+ 'PERIMETER_DEFENSE'; }
		if (#include('../custom_rules').enabled(game,'look_first') && player.type == 'human') {
			game.event('spawn_unit',{owner:player,tile:tile,type:faction.is_naval ? 'SeaEscapePod' : 'ColonyPod',health:1.0,morale:1});
		} else { game.event('spawn_base', headquarters); }
		if (#include('../custom_rules').enabled(game,'time_warp') && tile.is_land) {
			game.event('spawn_unit',{owner:player,tile:tile,type:'ColonyPod',health:1.0,morale:1});
			game.event('spawn_unit',{owner:player,tile:tile,type:'Formers',health:1.0,morale:1});
		}

		const spawn_grants = () => {
			const grants = game.get('domain_starting_units');
			if (#is_defined(grants) && #is_defined(grants[faction.id])) {
				for (id of grants[faction.id]) {
					game.event('spawn_unit',{owner:player,tile:tile,type:id + '',health:1.0,morale:1});
				}
			}
		};
		if (faction.is_naval) { spawn_grants(); }
		// Naval openings use the installed Escape Pod and Unity Gunship.
		let type = 'ScoutPatrol';
		if (!faction.is_naval && #typeof(game.has) == 'Callable' && game.has('opening_rover_tech')) {
			for (token of faction.starting_technologies) {
				if (token == game.get('opening_rover_tech')) { type = 'ScoutRover'; }
			}
		}
		if (faction.is_naval) {
			type = game.get_um().has_unit_definition('UnityGunship') ? 'UnityGunship' : 'SeaLurk';
			if (game.get_um().has_unit_definition('SeaEscapePod')) { game.event('spawn_unit',{owner:player,tile:tile,type:'SeaEscapePod',health:1.0,morale:1}); }
		}
		game.event('spawn_unit', {
			owner: player,
			tile: tile,
			type: type,
			health: 1.0,
			morale: 1,
		});

		if (!faction.is_naval) { spawn_grants(); }
		const combat_grants = game.get('starting_combat_grants');
		if (tile.is_land && #is_defined(combat_grants) && #is_defined(combat_grants[faction.id])) {
			for (slot of combat_grants[faction.id]) {
				const id = slot == 8 ? 'MindWorms' : 'Artillery_' + #to_string(slot);
				if (game.um.has_unit_definition(id)) { game.event('spawn_unit',{owner:player,tile:tile,type:id,health:1.0,morale:1}); }
			}
		}
		const colony_grants = game.get('starting_colony_pods');
		if (tile.is_land && #is_defined(colony_grants) && #is_defined(colony_grants[faction.id])) {
			for (let i = 0; i < colony_grants[faction.id]; i++) {
				game.event('spawn_unit', {owner:player, tile:tile, type:'ColonyPod', health:1.0, morale:1});
			}
		}
		const crawler = game.get('supply_crawler_rule');
		if (tile.is_land && #is_defined(crawler)) {
			let available = crawler.prerequisite == 'None';
			for (token of faction.starting_technologies) { if (token == crawler.prerequisite) { available = true; } }
			if (available) { game.event('add_production_choice', {player:player, id:'SUPPLY_CRAWLER',
				data:#include('../crawler').recipe(crawler)}); }
			const grants = game.get('starting_supply_crawlers');
			if (#is_defined(grants) && #is_defined(grants[faction.id])) {
				for (let i = 0; i < grants[faction.id]; i++) {
					game.event('spawn_unit', {owner:player, tile:tile, type:'SupplyCrawler', health:1.0, morale:1});
				}
			}
		}
		const probe_grants = game.get('starting_probe_teams');
		if (tile.is_land && #is_defined(probe_grants) && #is_defined(probe_grants[faction.id])) {
			for (let i = 0; i < probe_grants[faction.id]; i++) {
				game.event('spawn_unit', {owner:player, tile:tile, type:'ProbeTeam', health:1.0, morale:1});
			}
		}

		if (!faction.is_naval && #typeof(player.get_difficulty_level) == 'Callable' && player.get_difficulty_level() == 'Transcend') {
			// Reserve these slots after every faction's first vehicle.
			extra_pods :+ {owner:player,tile:tile,type:'ColonyPod',health:1.0,morale:1};
		}
	}
	for (pod of extra_pods) { game.event('spawn_unit',pod); }

};
