const protected_owner = (game, owner) => {
	for (city of game.bm.get_bases()) {
		if (city.get_owner().id == owner && (city.has_facility('HUNTER_SEEKER') || city.has_facility('HUNTER_SEEKER_ALGORITHM'))) { return true; }
	}
	return false;
};
const field = (game, id, victim_id) => {
	if (!game.um.has_unit(id) || !game.um.has_unit(victim_id)) { return null; }
	const team = game.um.get_unit(id); const victim = game.um.get_unit(victim_id);
	const tile = victim.get_tile();
	if (team.def != 'ProbeTeam' || team.owner != game.get_player().id || victim.owner == team.owner || victim.owner >= 7 ||
		team.health <= 0.0 || !team.needs_orders() || team.movement <= 0.0 || victim.health <= 0.0 ||
		team.get_tile().is_locked() || tile.is_locked() || !team.get_tile().is_adjactent_to(tile) ||
		tile.get_base() != null || #sizeof(tile.get_units()) != 1 || protected_owner(game,victim.owner)) { return null; }
	const def = victim.get_def(); const stats = def.combat;
	const price = #js_call('game/espionage','price',{base:false,population:0,garrison:0,
		offense:stats.offense,defense:stats.defense,reactor:stats.reactor,encrypted:(def.ability_flags / 4096) % 2 == 1});
	return {stage:'field',unit_id:id + 0, target_id:victim_id + 0, base_id:0, donor:victim.owner + 0,
		owner:team.owner + 0, turn:game.get_turn() + 0, price:price, name:def.name + ''};
};
const base_price = (base) => {
	return #js_call('game/espionage','price',{base:true,population:base.get_size(),garrison:#sizeof(base.get_tile().get_units()),
		offense:0,defense:0,reactor:1,encrypted:false});
};
const home = (game, owner) => {
	let id = 0;
	for (city of game.bm.get_bases()) {
		if (city.get_owner().id == owner) {
			if (city.has_facility('HEADQUARTERS')) { return city.id + 0; }
			if (id == 0) { id = city.id + 0; }
		}
	}
	return id;
};
const mind_control_quote = (opts) => { return TracedRules.diplomacy.mind_control_quote(opts); };
const world_mind_control_cost = (opts) => { return TracedRules.diplomacy.world_mind_control_cost(opts); };
const traced_base_price = (game, base, extra) => {
	const tile = base.get_tile();
	const owner = base.get_owner();
	const garrison = [];
	for (u of tile.get_units()) {
		const def = u.get_def();
		const flags = #is_defined(def.ability_flags) ? def.ability_flags + 0 : 0;
		const encrypted = (flags / 4096) % 2 == 1;
		garrison :+ { plan: 1, encrypted: encrypted };
	}
	let hq_x = null;
	let hq_y = null;
	for (city of game.bm.get_bases()) {
		if (city.get_owner().id == owner.id && city.has_facility('HEADQUARTERS')) {
			const hq_tile = city.get_tile();
			hq_x = hq_tile.x + 0;
			hq_y = hq_tile.y + 0;
			break;
		}
	}
	const opts = {
		hq_x: hq_x,
		hq_y: hq_y,
		base_x: tile.x + 0,
		base_y: tile.y + 0,
		population: base.get_size() + 0,
		has_genejack: base.has_facility('GENEJACK_FACTORY'),
		has_creche: base.has_facility('CHILDRENS_CRECHE'),
		has_punishment: base.has_facility('PUNISHMENT_SPHERE'),
		target_credits: owner.get_energy_state().credits + 0,
		garrison: garrison,
	};
	if (#is_defined(extra) && #typeof(extra) == 'Object') {
		for (k in extra) {
			opts[k] = extra[k];
		}
	}
	return TracedRules.diplomacy.mind_control_quote(opts);
};
return {home:home, headquarters:(game,owner) => {
	for (city of game.bm.get_bases()) { if (city.get_owner().id==owner && city.has_facility('HEADQUARTERS')) { return city.id + 0; } }
	return 0;
}, field:field, base_price:base_price, mind_control_quote:mind_control_quote,
	world_mind_control_cost:world_mind_control_cost, traced_base_price:traced_base_price, protected_owner:protected_owner,
	validate:(game, state) => {
		const actor = game.get_player(state.owner);
		if (home(game,state.owner) == 0) { return 'Probe Team has no return base'; }
		if (actor.get_energy_state().credits < state.price) { return 'Insufficient energy for subversion'; }
		if (state.stage == 'field') {
			const offer = field(game,state.unit_id,state.target_id);
			if (offer == null || offer != state) { return 'Subversion target changed'; }
		} else {
			const base = #include('./base_starvation').resolve(game,state.base_id);
			if (base == null || base.has_facility('HEADQUARTERS') || base_price(base) != state.price) { return 'Mind Control quote changed'; }
		}
	},
	apply:(game,state,receipt) => {
		const actor = game.get_player(state.owner);
		const team = game.um.get_unit(state.unit_id);
		const victim = state.stage == 'field' ? state.target_id : 0;
		const home_id = home(game,state.owner);
		receipt.payment = actor.change_energy(0 - state.price,actor.get_energy_state().credits,state.turn);
		try { receipt.capture = team.subvert(victim,state.base_id,home_id); }
		catch { : (err) => { actor.rollback_energy(receipt.payment); throw Error(err.reason); } }
		if (victim > 0) { game.select_unit(game.um.get_unit(victim)); }
	},
	undo:(game,state,receipt) => {
		const actor = game.get_player(state.owner);
		actor.validate_energy_rollback(receipt.payment);
		game.um.get_unit(state.unit_id).undo_subversion(receipt.capture);
		actor.rollback_energy(receipt.payment);
	},
};
