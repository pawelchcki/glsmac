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
	if (#typeof(unit.casualty_restorer) == 'Callable') { const restore = unit.casualty_restorer(); if (#typeof(restore) == 'Callable') { descriptor.restore = restore; } }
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

const combat = #include('../combat');

const retreat_tile = (e) => {
	const a=e.data.attacker; const d=e.data.defender;
	const speed=d.get_def().movement_per_turn;
	if (d.is_land != true || a.is_land != true || !#is_defined(speed) || !#is_defined(a.get_def().movement_per_turn) ||
		speed<=a.get_def().movement_per_turn || d.get_tile().get_base()!=null || #sizeof(d.get_tile().get_units())!=1) { return null; }
	const tm=e.game.get_tm(); const origin=d.get_tile();
	for (tile of origin.get_surrounding_tiles()) {
		const city=tile.get_base();
		if (tm.get_distance(a.get_tile(),tile)>1 && (city==null || city.get_owner().id==d.owner) &&
			!#is_defined(#include('move_unit').validate_at(e.game,d,origin,tile))) { return tile; }
	}
	return null;
};
const damage_roll = (e,scale) => {
	const rolled=e.game.random.get_float(MIN_DAMAGE_VALUE,MAX_DAMAGE_VALUE);
	return rolled / scale;
};
const resolve = (e, duel) => {
		const attacker = e.data.attacker;
		const defender = e.data.defender;

		const psi = is_psi(attacker, 'offense') || is_psi(defender, 'defense');
		const powers = combat.strength(e, psi, duel);
		const attack_power = #to_float(powers.attack) * (!psi && !duel && combat.citizen_attack(e) ? 2.0 : 1.0); const defence_power = #to_float(powers.defense);

		let attacker_health = attacker.health;
		let defender_health = defender.health;

		const attacker_scale = health_scale(attacker, psi);
		const defender_scale = health_scale(defender, psi);
		let damage_sequence = []; let retreat = null;
		const escape = !psi && !duel ? retreat_tile(e) : null;
		while (attacker_health > 0.0 && defender_health > 0.0) {
			let attack_roll = e.game.random.get_float(0.0, attack_power);
			let defence_roll = e.game.random.get_float(0.0, defence_power);
			if (attack_roll >= defence_roll) {
				let damage = #min(defender_health, damage_roll(e,defender_scale));
				damage_sequence [] = [true, damage];
				defender_health -= damage;
			}
			if (defence_roll >= attack_roll) {
				let damage = #min(attacker_health, damage_roll(e,attacker_scale));
				damage_sequence [] = [false, damage];
				attacker_health -= damage;
			}
			if (escape != null && defender_health > 0.0 && defender_health <= 0.5 && attacker_health > defender_health) {
				retreat = {x:escape.x + 0,y:escape.y + 0}; break;
			}
		}
		return {
			capture: !duel && defender_health <= 0.0 && attacker_health > 0.0 && defender.is_water == true && defender.owner >= 0 && defender.owner < 7 &&
				combat.has(attacker,67108864) && defender.can_be_boarded_by_marines == true &&
				defender.get_order() != 'AUTOMATE' && defender.get_order() != 'TERRAFORM' && e.game.random.get_int(0,1) == 1,
			sequence: damage_sequence, retreat:retreat,
			attacker_dead: attacker_health <= 0.0,
			defender_dead: defender_health <= 0.0,
		};
	};

return {

	is_psi:is_psi,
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
		if (e.data.attacker.health <= 0.0 || e.data.defender.health <= 0.0) { return 'Combatant is a casualty'; }
		if (#include('../pact').friendly(e.game,e.data.attacker.owner,e.data.defender.owner)) { return 'Cannot attack a friendly unit'; }
		if (!attacker_tile.is_adjactent_to(defender_tile)) {
			return 'Defender tile is not adjactent to attacker tile';
		}
		const has = combat.has;
		if (defender_tile.is_water == true && has(e.data.defender,64) && e.data.attacker.owner < 7 && e.data.defender.get_spotting_mask() == 0) {
			return 'Submerged unit is undetected';
		}
		if (e.data.defender.is_air == true && defender_tile.get_base() == null && !has(e.data.attacker,32)) {
			return 'Targeting aircraft in flight requires Air Superiority';
		}
		if (e.data.attacker.is_land && attacker_tile.is_water && defender_tile.is_land && !has(e.data.attacker,8)) {
			return 'Attacking from sea requires Amphibious Pods';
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
		if (attacker_def.id == 'SporeLauncher' || combat.has(e.data.attacker,32768)) {
			return 'Artillery units can\'t attack directly';
		}

	},

	resolve:(e) => { return resolve(e,false); },
	resolve_duel:(e) => { return resolve(e,true); },

	apply: (e) => {
		const attacker = e.data.attacker;
		const defender = e.data.defender;
		let attacker_tile = attacker.get_tile();
		let defender_tile = defender.get_tile();

		let applied = {
			backup: {
				attacker_id:attacker.id + 0, defender_id:defender.id + 0,
				attacker_health: attacker.health + 0.0,
				defender_health: defender.health + 0.0,
				attacker_movement: attacker.movement + 0.0,
				attacker_moved: attacker.moved_this_turn == true,
			},
		};

		if (#is_defined(e.game.diplomacy) && attacker.owner >= 0 && attacker.owner < 7 &&
			defender.owner >= 0 && defender.owner < 7 && attacker.owner != defender.owner) {
			applied.diplomacy = e.game.diplomacy.engage(attacker.owner, defender.owner);
		}

		let animations = [];
		const psi = is_psi(attacker,'offense') || is_psi(defender,'defense');
		const hit = psi ? 'ATTACK_PSI' : (attacker_tile.is_water && defender_tile.is_land ? 'ATTACK_AMPHIBIOUS' : 'ATTACK_CONVENTIONAL');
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
		const mobile_attack = attacker.get_def().chassis == 6 || attacker.get_def().id == 'UnityRover';
		attacker.movement = mobile_attack ? #max(0.0,attacker.movement - 1.0) : 0.0; attacker.moved_this_turn = true;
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
			combat.has(attacker,8) && attacker.boarded != true && #typeof(attacker.carrier) == 'Int' && attacker.carrier >= 0) {
			applied.backup.order = attacker.get_order(); applied.backup.carrier = attacker.carrier + 0;
			attacker.set_order('SENTRY'); attacker.board_transport();
			if (!e.game.um.get_unit(attacker.id).boarded) { attacker.set_order(applied.backup.order); }
		}
		for (step of e.resolved.sequence) {
			const s = step;
			if (step[0]) {
				animations :+{
					id: hit,
					tile: defender_tile,
					oncomplete: () => {
						if (!captured) { defender.health = defender.health - s[1]; }
					}
				};
			}
			else {
				const s = step;
				animations :+{
					id: hit,
					tile: attacker_tile,
					oncomplete: () => {
						if (!captured) { attacker.health = attacker.health - s[1]; }
					}
				};
			}
		}
		const present = #typeof(e.game.trigger) == 'Callable' && e.data.present == true;
		let notice = null;
		const label = (unit) => { const def=unit.get_def(); return #is_defined(def.name) ? def.name + '' : def.id + ''; };
		const title_a=label(attacker); const title_d=label(defender);
		const aid=attacker.id + 0; const did=defender.id + 0; const land=attacker.is_land == true;
		const a_owner=attacker.owner + 0;
		const pool_a=health_scale(attacker,psi)*10.0; const pool_d=health_scale(defender,psi)*10.0;
		const strengths=present && psi ? #js_call('game/combat','psiCardStrength',combat.strength(e,true,false)) : {attacker:'',defender:''};
		const emit = (stage) => {
			if (present) {
				const hp_a=e.game.um.has_unit(aid) ? e.game.um.get_unit(aid).health : 0.0;
				const hp_d=e.game.um.has_unit(did) ? e.game.um.get_unit(did).health : 0.0;
				e.game.trigger('combat_presentation',{stage:stage,x:defender_tile.x + 0,y:defender_tile.y + 0,
					actor:aid,target:did,attacker_owner:a_owner,attacker:title_a,defender:title_d,
					attacker_strength:strengths.attacker,defender_strength:strengths.defender,
					attacker_power:#max(0,#round(hp_a*pool_a)),defender_power:#max(0,#round(hp_d*pool_d)),
					attacker_psi:psi ? (land ? 3 : 1) : 0,defender_psi:psi ? (land ? 2 : 1) : 0,
					sound:psi ? 'psi' : (attacker_tile.is_water && defender_tile.is_land ? 'amphibious' : 'conventional')});
			}
		};
		emit('battle');
		const casualty = (dead, survivor, descriptor, side) => {
			const both = e.resolved.attacker_dead && e.resolved.defender_dead;
			const finished = () => {
				emit('destroyed');
				if (!both && present && survivor.owner == e.game.get_player().id && survivor.morale < 6) {
					applied.promoted = survivor.id + 0; applied.morale = survivor.morale + 0;
					survivor.morale = applied.morale + 1;
					notice = {stage:'promotion',turn:e.game.get_turn(),actor:attacker.id + 0,target:defender.id + 0,dead:dead.id + 0,
						name:survivor.get_def().name + '',morale:survivor.morale + 0,computer:#typeof(e.on_finished) == 'Callable'};
					e.game.set('combat_encounter',notice); e.game.trigger('combat_presentation',notice);
				} else {
					applied.backup[side] = descriptor;
					e.game.event('despawn_unit',{unit:dead});
				}
			};
			animations :+ {id:psi ? 'DEATH_PSI' : 'DEATH_CONVENTIONAL',tile:dead.get_tile(),oncomplete:finished};
		};
		if (e.resolved.attacker_dead) { casualty(attacker,defender,attacker_spawn,'attacker'); }
		if (!captured && e.resolved.defender_dead) { casualty(defender,attacker,defender_spawn,'defender'); }
		let after = null;
		if (#is_defined(e.resolved.retreat) && e.resolved.retreat != null) {
			const dest=e.game.tm.get_tile(e.resolved.retreat.x,e.resolved.retreat.y);
			applied.retreat = {x:defender_tile.x + 0,y:defender_tile.y + 0,move:defender.movement + 0.0,moved:defender.moved_this_turn==true,started:false,complete:false};
			after=() => {
				applied.retreat.started=true;
				defender.move_to_tile(dest,() => {
					defender.movement=0.0; defender.moved_this_turn=true; applied.retreat.complete=true;
					if (#typeof(e.on_finished)=='Callable') { e.on_finished(); }
				});
			};
		} else if (#typeof(e.on_finished) == 'Callable') {
			after=() => { if (notice == null) { e.on_finished(); } };
		}
		applied.animations_id = after != null ? e.game.am.show_animations(animations,after) : e.game.am.show_animations(animations);

		return applied;
	},

	rollback: (e) => {
		// TODO: test in multiplayer
		const a = e.applied;
		if (#is_defined(a.retreat) && a.retreat.started && !a.retreat.complete) { throw Error('Wait for disengagement to finish'); }
		if (#is_defined(a.backup.order)) {
			e.data.attacker.set_order(a.backup.order); e.data.attacker.restore_cargo(a.backup.carrier,false);
		}
		if (#is_defined(a.capture)) { e.data.attacker.undo_capture(a.capture); }
		if (#is_defined(a.diplomacy) && a.diplomacy > 0) { e.game.diplomacy.rollback(a.diplomacy); }
		e.game.am.stop_animations(a.animations_id);
		if (#is_defined(a.promoted)) {
			const winner = e.game.um.get_unit(a.promoted); winner.morale = a.morale; e.game.set('combat_encounter',null);
		}
		// Nested despawn rollback may already have restored a casualty with
		// a fresh wrapper. Resolve both participants by their original IDs.
		const lookup = #is_defined(e.game.um) && #typeof(e.game.um.has_unit) == 'Callable';
		const living = (id) => { return lookup && e.game.um.has_unit(id); };
		const restore = (descriptor) => {
			if (#typeof(descriptor.restore) == 'Callable') { descriptor.restore(); }
			else {
				if (descriptor.owner != null) { descriptor.owner = e.game.get_player(descriptor.owner); }
				e.game.event('spawn_unit',descriptor);
			}
		};
		if (#is_defined(a.backup.attacker) && !living(a.backup.attacker_id)) { restore(a.backup.attacker); }
		else {
			const attacker = living(a.backup.attacker_id) ? e.game.um.get_unit(a.backup.attacker_id) : e.data.attacker;
			attacker.movement = a.backup.attacker_movement;
			attacker.moved_this_turn = a.backup.attacker_moved;
			if (#is_defined(a.backup.attacker_convoy)) { attacker.set_order(a.backup.attacker_convoy); }
			attacker.health = a.backup.attacker_health;
		}
		if (#is_defined(a.backup.defender) && !living(a.backup.defender_id)) { restore(a.backup.defender); }
		else {
			const defender = living(a.backup.defender_id) ? e.game.um.get_unit(a.backup.defender_id) : e.data.defender;
			if (#is_defined(a.backup.defender_convoy)) { defender.set_order(a.backup.defender_convoy); }
			defender.health = a.backup.defender_health;
			if (#is_defined(a.retreat) && a.retreat.complete) {
				defender.move_to_tile(e.game.tm.get_tile(a.retreat.x,a.retreat.y),() => {
					defender.movement=a.retreat.move; defender.moved_this_turn=a.retreat.moved;
				});
			}
		}
	},
};
