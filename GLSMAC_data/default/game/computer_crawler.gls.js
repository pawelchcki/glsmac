const movement = #include('./event/move_unit');
const convoy = #include('./event/unit_convoy');
const policy = #include('./crawler');
const offline = #include('./computer_production').offline;

// Evaluate unworked resource tiles within two legal land moves. On equal
// payouts keep the nearer tile. Crawler utility depends on a single yield.
const offer = (tile, owner) => {
	if (tile.get_base() != null || tile.has('working_pop')) { return null; }
	for (unit of tile.get_units()) { if (policy.resource_for(unit.get_order()) != null) { return null; } }
	const yields = tile.get_resources(owner);
	let best = null;
	for (resource of policy.resources) {
		const value = yields[resource];
		if (value > 0 && (best == null || value > best.value)) { best = {resource: resource + '', value: value + 0}; }
	}
	return best;
};
const plan = (game, unit) => {
	const source = unit.get_tile(); const owner = game.get_player(unit.owner);
	if (owner.type != 'computer' || !unit.needs_orders() || source.is_locked() || unit.moved_this_turn) { return null; }
	const here = offer(source, owner);
	let best = here == null ? null : {resource: here.resource, value: here.value, distance: 0, x:source.x + 0, y:source.y + 0};
	const compare = (tile, first, distance) => {
		const candidate = offer(tile, owner);
		if (candidate != null && (best == null || candidate.value > best.value || (candidate.value == best.value && distance < best.distance))) {
			best = {resource:'', value:candidate.value, distance:distance, x:first.x + 0, y:first.y + 0};
		}
	};
	for (first of source.get_surrounding_tiles()) {
		if (!#is_defined(movement.validate_at(game, unit, source, first))) {
			compare(first, first, 1);
			for (second of first.get_surrounding_tiles()) {
				if (second != source && !#is_defined(movement.validate_at(game, unit, first, second))) { compare(second, first, 2); }
			}
		}
	}
	return best;
};
const request = (e) => {
	const unit = e.game.get_um().get_unit(e.data.unit_id);
	const request = {caller:unit.owner + 0};
	request.game = e.game;
	if (e.data.resource == '') {
		request.data = {}; request.data.unit = unit; request.data.tile = e.game.get_tm().get_tile(e.data.x, e.data.y);
	} else { request.data = e.data; }
	return request;
};
const validate = (e) => {
	if (e.caller != 0 || !offline(e.game) || !e.game.is_started() || e.data.turn != e.game.get_turn() ||
		e.data.turn <= 1 || !e.game.get_um().has_unit(e.data.unit_id)) { return 'Crawler upkeep requires the current offline host'; }
	const unit = e.game.get_um().get_unit(e.data.unit_id);
	if (!unit.can_convoy) { return 'Crawler action requires a Supply Crawler'; }
	const selected = plan(e.game, unit);
	if (selected == null || selected.x != e.data.x || selected.y != e.data.y || selected.resource != e.data.resource) { return 'Crawler order changed'; }
	const args = request(e);
	return selected.resource == '' ? movement.validate(args) : convoy.validate_site(args);
};
return {
	configure: (game, grants, rule) => {
		if (rule == null || !#is_defined(rule)) { return; }
		rule.rows = rule.declared_rows > 0 ? rule.declared_rows : game.get_um().get_prototype_base_cost(rule.chassis_cost, 0, false, 0, rule.weapon_mode, rule.weapon_cost, rule.armor_cost, 1);
		game.set('supply_crawler_rule', rule);
		game.set('starting_supply_crawlers', grants);
		game.on('start', (e) => {
			game.on('turn', (turn) => {
				if (!game.is_master() || !offline(game) || game.get_turn() <= 1) { return; }
				for (unit of game.get_um().get_units_of_type('SupplyCrawler')) {
					const selected = plan(game, unit);
					if (selected != null) {
						game.event('computer_crawler_action', {unit_id:unit.id + 0, turn:game.get_turn() + 0, resource:selected.resource, x:selected.x, y:selected.y});
					}
				}
			});
		});
	},
	plan: plan, validate: validate,
	resolve: (e) => { if (e.data.resource == '') { return movement.resolve(request(e)); } },
	apply: (e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		const args = request(e);
		if (e.data.resource != '') { return convoy.commit(args); }
		args.resolved = e.resolved; return movement.apply(args);
	},
	rollback: (e) => {
		const args = request(e); args.applied = e.applied;
		if (e.data.resource != '') { convoy.rollback(args); } else { movement.rollback(args); }
	},
};
