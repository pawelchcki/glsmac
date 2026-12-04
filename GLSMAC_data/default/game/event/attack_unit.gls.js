const MIN_DAMAGE_VALUE = 0.1;
const MAX_DAMAGE_VALUE = 0.3;

const get_spawn_descriptor = (unit) => {
	const descriptor = {
		id: unit.id,
		type: unit.get_def().id,
		owner: unit.planet_owned == true ? null : unit.owner,
		tile: unit.get_tile(),
		// Mutable native properties are pointer-backed. Detach living values
		// before damage or despawning changes their targets.
		morale: unit.morale + 0,
		health: unit.health + 0.0,
		movement: unit.movement + 0.0,
		moved_this_turn: unit.moved_this_turn == true,
	};
	const order = unit.get_order();
	// Ordinary orders need no additional work/automation payload. Those
	// separate lifecycles are not reconstructed by this casualty descriptor.
	if (order == 'NO_ORDERS' || order == 'HOLD' || order == 'SENTRY' || #include('../crawler').resource_for(order) != null) { descriptor.order = order; }
	if (#typeof(unit.get_home_base_id) == 'Callable' && unit.get_home_base_id() > 0) { descriptor.home = unit.get_home_base_id(); }
	return descriptor;
};

const is_psi = (unit, component) => {
	const def = unit.get_def();
	if (!#is_defined(def.combat) || def.combat.kind == 'psi') { return true; }
	return def.combat[component] < 0;
};

// Native health is a fraction of the full reactor hit point pool.
const health_scale = (unit, psi) => {
	if (psi) { return 1.0; }
	const combat = unit.get_def().combat;
	return #is_defined(combat.reactor) ? #to_float(combat.reactor) : 1.0;
};

const get_unit_attack_power = (unit, psi) => {
	if (psi) {
		// TODO: proper logic
		let power = #to_float(unit.morale + 1) / 7.0;
		if (unit.is_land) {
			power *= 3.0;
		}
		return power;
	}
	// Conventional strength now comes from the actual unit definition. The
	// existing roll/damage and morale policies still need original combat probes.
	const def = unit.get_def();
	return #to_float(def.combat.offense) * #to_float(unit.morale + 1) / 7.0;
};

const get_unit_defence_power = (unit, psi) => {
	if (psi) {
		// TODO: proper logic
		let power = #to_float(unit.morale + 1) / 7.0;
		if (unit.is_land) {
			power *= 2.0;
		}
		return power;
	}
	const def = unit.get_def();
	return #to_float(def.combat.defense) * #to_float(unit.morale + 1) / 7.0;
};

return {

	validate: (e) => {
		if (e.data.attacker.owner != e.caller) {
			return 'Unit can only be ordered to attack by it\'s owner';
		}

		const attacker_tile = e.data.attacker.get_tile();
		const defender_tile = e.data.defender.get_tile();

		if (attacker_tile == defender_tile) {
			return 'Attacker tile is same as defender tile';
		}

		if (attacker_tile.is_locked()) {
			return 'Attacker tile is locked';
		}
		if (defender_tile.is_locked()) {
			return 'Defender tile is locked';
		}

		if (e.data.attacker.is_immovable) {
			return 'Attacker is immovable';
		}
		if (e.data.attacker.movement <= 0.0) {
			return 'Attacker is out of moves';
		}
		if (attacker_tile == defender_tile) {
			return 'Defender tile is same as attacker tile';
		}
		if (!attacker_tile.is_adjactent_to(defender_tile)) {
			return 'Defender tile is not adjactent to attacker tile';
		}
		if (e.data.attacker.is_land && defender_tile.is_water) {
			// TODO: marine
			return 'Land units can\'t attack water tiles';
		}
		if (e.data.attacker.is_water && defender_tile.is_land) {
			// TODO: marine
			return 'Water units can\'t attack land tiles';
		}

		let attacker_def = e.data.attacker.get_def();
		if (attacker_def.id == 'ColonyPod') {
			return 'Civilian colony pods can\'t attack';
		}
		if (#is_defined(attacker_def.combat) && attacker_def.combat.kind == 'civilian') {
			return 'Civilian units can\'t attack';
		}
		if (attacker_def.id == 'SporeLauncher') {
			// TODO: bombardments
			return 'Artillery units can\'t attack directly';
		}

	},

	resolve: (e) => {
		const attacker = e.data.attacker;
		const defender = e.data.defender;

		const psi = is_psi(attacker, 'offense') || is_psi(defender, 'defense');
		let attack_power = get_unit_attack_power(attacker, psi);
		let defence_power = get_unit_defence_power(defender, psi);
		const tile = defender.get_tile();
		if (!psi && attacker.is_land == true && #typeof(tile.get_base) == 'Callable') {
			const city = tile.get_base();
			if (city != null && city.get_owner().id == defender.owner && city.has_facility('PERIMETER_DEFENSE')) { defence_power = defence_power * 2.0; }
		}
		// Declared application stacking multiplies the two documented bonuses.
		// Exact original terrain/psi/stacking odds require independent probes.
		const support = #include('../terraforming_support').defense(e.game,defender);
		defence_power = defence_power * (100.0 + #to_float(support.bunker_percent)) / 100.0;
		defence_power = defence_power * (100.0 + #to_float(support.sensor_percent)) / 100.0;

		let attacker_health = attacker.health;
		let defender_health = defender.health;

		const attacker_scale = health_scale(attacker, psi);
		const defender_scale = health_scale(defender, psi);
		let damage_sequence = [];
		while (attacker_health > 0.0 && defender_health > 0.0) {
			let attack_roll = e.game.random.get_float(0.0, attack_power);
			let defence_roll = e.game.random.get_float(0.0, defence_power);
			if (attack_roll >= defence_roll) {
				let damage = #min(defender_health, e.game.random.get_float(MIN_DAMAGE_VALUE, MAX_DAMAGE_VALUE) / defender_scale);
				damage_sequence [] = [true, damage];
				defender_health -= damage;
			}
			if (defence_roll >= attack_roll) {
				let damage = #min(attacker_health, e.game.random.get_float(MIN_DAMAGE_VALUE, MAX_DAMAGE_VALUE) / attacker_scale);
				damage_sequence [] = [false, damage];
				attacker_health -= damage;
			}
		}
		return {
			sequence: damage_sequence,
			attacker_dead: attacker_health <= 0.0,
			defender_dead: defender_health <= 0.0,
		};
	},

	apply: (e) => {
		const attacker = e.data.attacker;
		const defender = e.data.defender;
		let attacker_tile = attacker.get_tile();
		let defender_tile = defender.get_tile();

		let applied = {
			backup: {
				attacker_health: attacker.health + 0.0,
				defender_health: defender.health + 0.0,
				attacker_movement: attacker.movement + 0.0,
			},
		};

		if (#is_defined(e.game.diplomacy) && attacker.owner >= 0 && attacker.owner < 7 &&
			defender.owner >= 0 && defender.owner < 7 && attacker.owner != defender.owner) {
			applied.diplomacy = e.game.diplomacy.engage(attacker.owner, defender.owner);
		}
		attacker.movement = 0.0; // TODO: rovers etc

		let animations = [];
		// Capture living units before animation damage and despawning invalidate
		// their wrappers. Store the descriptor only when the casualty completes.
		let attacker_spawn = undefined;
		let defender_spawn = undefined;
		if (e.resolved.attacker_dead) {
			attacker_spawn = get_spawn_descriptor(attacker);
			attacker_spawn.movement = applied.backup.attacker_movement;
		}
		if (e.resolved.defender_dead) {
			defender_spawn = get_spawn_descriptor(defender);
		}
		for (side of ['attacker', 'defender']) {
			const unit = e.data[side];
			const order = unit.get_order();
			if (#include('../crawler').resource_for(order) != null) {
				applied.backup[side + '_convoy'] = order; unit.set_order('NO_ORDERS');
			}
		}
		for (step of e.resolved.sequence) {
			const s = step;
			if (step[0]) {
				animations :+{
					id: 'ATTACK_PSI',
					tile: defender_tile,
					oncomplete: () => {
						defender.health = defender.health - s[1];
					}
				};
			}
			else {
				const s = step;
				animations :+{
					id: 'ATTACK_PSI',
					tile: attacker_tile,
					oncomplete: () => {
						attacker.health = attacker.health - s[1];
					}
				};
			}
		}
		if (e.resolved.attacker_dead) {
			animations :+{
				id: 'DEATH_PSI',
				tile: attacker_tile,
				oncomplete: () => {
					applied.backup.attacker = attacker_spawn;
					e.game.event('despawn_unit', {unit: attacker});
				}
			};
		}
		if (e.resolved.defender_dead) {
			animations :+{
				id: 'DEATH_PSI',
				tile: defender_tile,
				oncomplete: () => {
					applied.backup.defender = defender_spawn;
					e.game.event('despawn_unit', {unit: defender});
				}
			};
		}

		applied.animations_id = e.game.am.show_animations(animations);

		return applied;
	},

	rollback: (e) => {
		// TODO: test in multiplayer
		const a = e.applied;
		if (#is_defined(a.diplomacy) && a.diplomacy > 0) { e.game.diplomacy.rollback(a.diplomacy); }
		e.game.am.stop_animations(a.animations_id);
		if (#is_defined(a.backup.attacker)) {
			if (a.backup.attacker.owner != null) { a.backup.attacker.owner = e.game.get_player(a.backup.attacker.owner); }
			e.game.event('spawn_unit', a.backup.attacker);
		}
		else {
			if (#is_defined(a.backup.attacker_convoy)) { e.data.attacker.set_order(a.backup.attacker_convoy); }
			e.data.attacker.movement = a.backup.attacker_movement;
			e.data.attacker.health = a.backup.attacker_health;
		}
		if (#is_defined(a.backup.defender)) {
			if (a.backup.defender.owner != null) { a.backup.defender.owner = e.game.get_player(a.backup.defender.owner); }
			e.game.event('spawn_unit', a.backup.defender);
		}
		else {
			if (#is_defined(a.backup.defender_convoy)) { e.data.defender.set_order(a.backup.defender_convoy); }
			e.data.defender.health = a.backup.defender_health;
		}
	},

};
