const pops = #include('pops');
const facilities = #include('facilities');
const base_work = #include('base_work');
const starvation = #include('base_starvation');

const globals = {};

const get_nutrient_factor = (base) => {
	if (#typeof(base.get_nutrient_factor) == 'Callable') {
		const factor = base.get_nutrient_factor();
		if (#is_defined(factor)) {
			return factor;
		}
	}
	return globals.map_growth_base;
};

const get_nutrients_for_growth = (game, base) => {
	// The row count is GLSMAC's existing growth policy, separate from the
	// bounded original-game no-base factor supplied by the optional native API.
	return get_nutrient_factor(base) * (base.get_size() + 1);
};

const get_pending_growth = (base) => {
	const intake = base.get_intake();
	const consumption = base.get_consumption();
	return intake.NUTRIENTS - consumption.NUTRIENTS;
};

const get_pending_production = (base) => {
	const intake = base.get_intake();
	const consumption = base.get_consumption();
	return #max(0, intake.MINERALS - consumption.MINERALS);
};

const process_production = (game, base) => {
	const production = base.get_production();
	if (production.choice_id != '' && production.last_processed_turn < game.get_turn()) {
		// Capture income before growth changes workers. The observed starvation
		// transfer covers projects that stay incomplete. Preserve the existing
		// native completion path, which can change population or resource intake
		// before queued growth decides whether the base is actually starving.
		let minerals = game.get_turn() == 1 && base.get('opening_scout') == true ? 0 : get_pending_production(base);
		let nutrients = base.get('accumulated_nutrients');
		if (!#is_defined(nutrients)) { nutrients = 0; }
		if (nutrients + get_pending_growth(base) < 0) {
			for (choice of base.get_owner().get_production_choices()) {
				if (choice.id == production.choice_id && production.minerals + minerals < choice.cost) {
					// A zero-credit receipt still marks this turn before growth.
					minerals = 0; break;
				}
			}
		}
		game.event('process_base_production', {
			base: base,
			turn_id: game.get_turn(),
			minerals: minerals,
		});
	}
};

const reset_nutrients = (game, base) => {
	const nfg = get_nutrients_for_growth(game, base);
	let accumulated = base.get('accumulated_nutrients');
	if (!#is_defined(accumulated)) {
		accumulated = 0;
	}
	let updated = accumulated - nfg;
	if (updated < 0) {
		updated = 0;
	}
	base.set('accumulated_nutrients', updated);
};

const get_tile_score = (base, tile) => {
	const resources = tile.get_resources(base.get_owner());
	// Keep the default assignment weights for open games and ungoverned cities.
	let food = 3; let minerals = 2; let energy = 1;
	if (#typeof(base.get_governor) == 'Callable') {
		const state = base.get_governor();
		const enabled = #include('base_governor').enabled;
		if (state.flags >= 128 && enabled(state.options, 3)) {
			if (enabled(state.flags, 0)) { food += 2; }
			if (enabled(state.flags, 1)) { energy += 3; }
			if (enabled(state.flags, 2) || enabled(state.flags, 3)) { minerals += 2; }
		}
	}
	return resources.NUTRIENTS * food + resources.MINERALS * minerals + resources.ENERGY * energy;
};

const find_best_or_worst_tiles = (base, tiles, count, modifier) => { // modifier 1 to find best tiles, -1 to find worst tiles
	let keys = {};
	let result = [];
	for (let i = 0; i < count; i++) {
		if (i >= #sizeof(tiles)) {
			break;
		}
		let best = null;
		for (tile of tiles) {
			const key = #to_string(tile.x) + '_' + #to_string(tile.y);
			if (#is_defined(keys[key])) {
				continue;
			}
			const score = get_tile_score(base, tile) * modifier;
			if (best == null || score > best.score) {
				best = {
					tile: tile,
					key: key,
					score: score,
				};
			}
		}
		if (best != null) {
			keys[best.key] = true;
			result :+best.tile;
		} else {
			break;
		}
	}
	return result;
};


// The proposal and the eventual queued population commit use the same live
// eligibility, stable ranking and positive-yield rule. A proposal reserves no
// tile: another city may commit its child before this one is applied.
const choose_growth_assignment = (game, base) => {
	const eligible = [];
	for (tile of base.get_unworked_tiles()) {
		if (base_work.workable_tile(game, base, tile) && !tile.has('working_pop') && !base.is_tile_worked(tile)) { eligible :+ tile; }
	}
	// The observed rival worker mask starts NE, then E. Keep these
	// priorities for tied rival vacancies without changing yield scores.
	let ordered = eligible;
	if (#typeof(base.get_owner) == 'Callable' && base.get_owner().type == 'computer') {
		const center = base.get_tile();
		const ne = center.get_NE(); const east = center.get_E(); ordered = [];
		for (tile of eligible) { if (tile == ne) { ordered :+ tile; } }
		for (tile of eligible) { if (tile == east && east != ne) { ordered :+ tile; } }
		for (tile of eligible) { if (tile != ne && tile != east) { ordered :+ tile; } }
	}
	const best_tile = (find_best_or_worst_tiles(base, ordered, 1, 1))[0];
	if (#is_defined(best_tile) && (get_tile_score(base, best_tile) > 0 || #include('computer_workforce').tile_energy_bonus(base))) {
		return {type: 'WORKER', worked_tile: best_tile};
	}
	return {type: 'DOCTOR'};
};

const process_growth = (game, base) => {
	if (base.has('pending_starvation')) { return; }
	let grow = false;

	let accumulated = base.get('accumulated_nutrients');
	if (!#is_defined(accumulated)) {
		accumulated = 0;
	}
	const entering_stock = accumulated;
	const owner = #typeof(base.get_owner) == 'Callable' ? base.get_owner() : null;
	const rival_growth = owner != null && owner.type == 'computer' && base.get_size() > 0;
	accumulated += get_pending_growth(base);
	if (accumulated < 0) {
		// The stage is replicated; only the actual host emits population events.
		if (!game.is_master()) { return; }
		let pop = null;
		// try to remove non-worker pop first
		for (p of base.get_pops()) {
			if (!p.has('worked_tile')) {
				pop = p;
				break;
			}
		}
		if (pop == null) {
			const worst_tile = (find_best_or_worst_tiles(base, base.get_worked_tiles(), 1, 0 - 1))[0];
			if (#is_defined(worst_tile)) {
				const p = worst_tile.get('working_pop');
				if (#is_defined(p)) {
					pop = p;
				} else {
					#print('bug: could not find pop of worked tile');
				}
			} else {
				#print('bug: could not find worst tile for depopulation');
			}
		}
		if (pop != null && starvation.offer(game, base, pop)) { return; }
		game.event('remove_base_pop', {
			base: base,
			pop: pop,
		});
		return;
	}
	base.set('accumulated_nutrients', accumulated);
	if (base.get_size() == 0) {
		grow = true; // always grow new bases to 1
	}

	if (!grow) {
		const threshold = get_nutrients_for_growth(game, base);
		if ((rival_growth ? entering_stock : accumulated) >= threshold) {
			grow = true; // growth from nutrients
		}
	}

	if (grow && #typeof(base.has_facility) == 'Callable') {
		const size = base.get_size();
		if ((size >= 7 && !base.has_facility('HAB_COMPLEX')) || (size >= 14 && !base.has_facility('HABITATION_DOME'))) { grow = false; }
	}
	if (grow && game.is_master()) {
		const assignment = choose_growth_assignment(game, base);
		const request = {base: base, type: assignment.type, automatic_growth: true};
		if (rival_growth) { request.recalculate_growth = true; }
		if (base.get_size() == 0 && game.get_turn() == 1 && owner != null && owner.id == 0) { request.landing = true; }
		if (#is_defined(assignment.worked_tile)) { request.worked_tile = assignment.worked_tile; }
		game.event('add_base_pop', request);
	}
};

const calculate_growth_base = (game) => {
	const tm = game.get_tm();
	let w = tm.get_map_width();
	let h = tm.get_map_height();

	let map_size = w * h;

	// rough approximations similar to SMAC's standard/small/tiny logic but using GLSMAC wider map ratio
	// used for base growth calculations
	let map_growth_base = 0;
	if (map_size > 5500) {
		map_growth_base = 15; // standard map
	} else if (map_size > 4000) {
		map_growth_base = 14; // between standard and small map, SMAC skips it but makes sense imo
	} else if (map_size > 3000) {
		map_growth_base = 13; // small map
	} else if (map_size > 1800) {
		map_growth_base = 12; // tiny map
	} else if (map_size > 1000) {
		map_growth_base = 11; // below tiny (SMAC doesn't have it but let's do)
	} else {
		map_growth_base = 10; // below tiny (SMAC doesn't have it but let's do)
	}
	globals.map_growth_base = map_growth_base;
	game.set('map_growth_base', map_growth_base);
};

const pop_work_tile = (base, pop, tile) => {
	pop_unwork(base, pop);
	pop.set_type('WORKER');
	pop.set('worked_tile', tile);
	tile.set('working_pop', pop);
	base.add_worked_tile(tile);
};

const pop_unwork = (base, pop, new_type) => {
	const tile = pop.get('worked_tile');
	if (#is_defined(tile)) {
		tile.unset('working_pop');
		pop.unset('worked_tile');
		base.remove_worked_tile(tile);
		if (#is_defined(new_type)) {
			pop.set_type(new_type);
		}
	}
};

return (game, has_facility_catalog) => {

	const bm = game.get_bm();

	bm.on('get_base_intake', (e) => {
		const owner = e.base.get_owner();
		let result = {
			NUTRIENTS: 0,
			MINERALS: 0,
			ENERGY: 0,
		};

		const f_add_tile = (tile) => {
			const r = tile.get_resources(owner);
			result.NUTRIENTS = result.NUTRIENTS + r.NUTRIENTS;
			result.MINERALS = result.MINERALS + r.MINERALS;
			result.ENERGY = result.ENERGY + r.ENERGY;
		};

		if (#is_defined(game.diplomacy)) { result.ENERGY = game.diplomacy.commerce(e.base.id); }
		f_add_tile(e.base.get_tile());
		for (tile of e.base.get_worked_tiles()) {
			f_add_tile(tile);
			if (#is_defined(tile.terraforming) && tile.terraforming.forest == true && #typeof(e.base.has_facility) == 'Callable') {
				if (e.base.has_facility('TREE_FARM')) { result.NUTRIENTS = result.NUTRIENTS + 1; }
				if (e.base.has_facility('HYBRID_FOREST')) {
					result.NUTRIENTS = result.NUTRIENTS + 1; result.ENERGY = result.ENERGY + 1;
				}
			}
		}

		if (#typeof(e.base.get_unit_support) == 'Callable') { #include('./crawler').intake(e.base, result); }
		return result;
	});

	bm.on('get_base_consumption', (e) => {
		let result = {
			NUTRIENTS: e.base.get_size() * 2, // 2 nutrients per pop
			MINERALS: 0,
			ENERGY: 0,
		};

		if (#typeof(e.base.get_unit_support) == 'Callable') { result.MINERALS = e.base.get_unit_support().minerals; }

		return result;
	});

	bm.on('get_base_workable_tiles', (e) => { return #include('./base_workable_tiles')(e.base); });

	pops.define(game);
	facilities.define(game, has_facility_catalog == true ? game.get('facility_catalog') : undefined);

	game.on('start', (e) => {

		calculate_growth_base(game);

		const bm = game.get_bm();

		// set bases-related globals
		// TODO: prettier way to do this? needs to be callable from events
		game.set('f_base_get_nutrient_factor', get_nutrient_factor);
		game.set('f_base_get_pending_growth', get_pending_growth);
		game.set('f_base_get_pending_production', get_pending_production);
		game.set('f_base_process_growth', process_growth);
		game.set('f_base_choose_growth_assignment', choose_growth_assignment);
		game.set('f_base_reset_nutrients', reset_nutrients);
		game.set('f_base_pop_work_tile', pop_work_tile);
		game.set('f_base_pop_unwork_tile', pop_unwork);
		game.set('f_base_find_best_or_worst_tiles', find_best_or_worst_tiles);

		const process_city = (base) => {
			process_production(game, base);
			// Growth must see the results of a completed production order.
			game.event('process_base_growth', {base:base,turn_id:game.get_turn()});
		};
		const round_city = (base) => {
			if (#typeof(game.get_hotseat_handoff) == 'Callable' && game.get_hotseat_handoff() != null && #typeof(base.get_owner) == 'Callable' && base.get_owner().type == 'human') {
				// Populate the landing site before its first covered handoff.
				// The recipient's annual production starts upon revealing the map.
				if (game.get_turn() == 1 && base.get_size() == 0) {
					game.event('add_base_pop',{base:base,type:'DOCTOR',automatic_growth:true});
				}
			} else { process_city(base); }
		};
		let faction_processed_turn = 0;
		game.on('local_city_turn', (e) => { process_city(e.base); });
		game.on('faction_base_turn', (e) => { faction_processed_turn = game.get_turn(); round_city(e.base); });
		game.on('turn', (e) => {
			if (e.factions_processed != true || faction_processed_turn != game.get_turn()) {
				for (base of bm.get_bases()) { round_city(base); }
			}
		});

	});
};
