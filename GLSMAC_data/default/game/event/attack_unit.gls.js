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
		const has = #include('../unit_abilities').has;
		if (e.data.attacker.owner == e.data.defender.owner) { return 'Units have the same owner'; }
		if (defender_tile.is_water == true && has(e.data.defender,64) && e.data.attacker.owner < 7 && e.data.defender.get_spotting_mask() == 0) {
			return 'Submerged unit is undetected';
		}
		if (e.data.defender.is_air == true && defender_tile.get_base() == null && !has(e.data.attacker,32)) {
			return 'Air Superiority required to attack aircraft in flight';
		}
		if (e.data.attacker.is_land && attacker_tile.is_water && defender_tile.is_land && !has(e.data.attacker,8)) {
			return 'Amphibious Pods required to attack from sea';
		}
		if (e.data.attacker.is_land && defender_tile.is_water && e.data.defender.is_air != true) {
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
		const bonuses = #include('../unit_combat_abilities')(e, psi);
		if (psi) {
			attack_power *= #to_float(bonuses.offense); defence_power *= #to_float(bonuses.defense);
		} else {
			// The roll API uses an Elite unit as its unit-strength scale.
			attack_power = #to_float(bonuses.attack) / 1.5; defence_power = #to_float(bonuses.defense) / 1.5;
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
			capture: defender_health <= 0.0 && attacker_health > 0.0 && defender.is_water == true && defender.owner >= 0 && defender.owner < 7 &&
				#include('../unit_abilities').has(attacker,67108864) && defender.can_be_boarded_by_marines == true &&
				defender.get_order() != 'AUTOMATE' && defender.get_order() != 'TERRAFORM' && e.game.random.get_int(0,1) == 1,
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
		attacker.movement = attacker.get_def().chassis == 6 ? #max(0.0, attacker.movement - 1.0) : 0.0;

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
		// A captured hull changes owner in the authoritative event transaction.
		// Its animation callbacks run after the transaction releases write access.
		const captured = e.resolved.capture == true;
		if (captured) {
			for (step of e.resolved.sequence) {
				if (step[0]) { defender.health = #max(0.1,defender.health - step[1]); }
				else { attacker.health = attacker.health - step[1]; }
			}
			applied.capture = attacker.capture_target(defender.id,true);
		}
		if (!e.resolved.attacker_dead && attacker.is_land == true && attacker_tile.is_water == true && defender_tile.is_land == true &&
			#include('../unit_abilities').has(attacker,8) && attacker.boarded != true && attacker.carrier >= 0) {
			applied.backup.order = attacker.get_order(); applied.backup.carrier = attacker.carrier + 0;
			attacker.set_order('SENTRY'); attacker.board_transport();
			if (!e.game.um.get_unit(attacker.id).boarded) { attacker.set_order(applied.backup.order); }
		}
		for (step of e.resolved.sequence) {
			const s = step;
			if (step[0]) {
				animations :+{
					id: 'ATTACK_PSI',
					tile: defender_tile,
					oncomplete: () => {
						if (!captured) { defender.health = defender.health - s[1]; }
					}
				};
			}
			else {
				const s = step;
				animations :+{
					id: 'ATTACK_PSI',
					tile: attacker_tile,
					oncomplete: () => {
						if (!captured) { attacker.health = attacker.health - s[1]; }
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
		if (!captured && e.resolved.defender_dead) {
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
		if (#is_defined(a.backup.order)) {
			e.data.attacker.set_order(a.backup.order); e.data.attacker.restore_cargo(a.backup.carrier,false);
		}
		if (#is_defined(a.capture)) { e.data.attacker.undo_capture(a.capture); }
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
