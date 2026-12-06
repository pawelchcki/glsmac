const attack = #include('event/attack_unit');
const rules = #include('combat');
const pending = (game) => {
	if (#typeof(game.get) != 'Callable') { return null; }
	const s = game.get('combat_encounter'); return #typeof(s) == 'Object' ? s : null;
};
const signal = (game,data) => { game.trigger('combat_presentation',data); };
const quote = (e,state) => {
	const a = e.data.attacker; const d = e.data.defender;
	const psi = attack.is_psi(a,'offense') || attack.is_psi(d,'defense');
	const powers = rules.strength(e,psi,false,true);
	const citizen = psi ? (a.owner >= 0 && a.owner < 7 && e.game.get_player(a.owner).get_difficulty_level() == 'Citizen') : rules.citizen_attack(e);
	const forecast = {attack:powers.attack,defense:powers.defense,citizen:citizen,
		attacker_hp:#round(a.health * 10.0 * (psi ? 1.0 : #to_float(a.get_def().combat.reactor))),
		defender_hp:#round(d.health * 10.0 * (psi ? 1.0 : #to_float(d.get_def().combat.reactor)))};
	if (psi) {
		forecast.psi={land:a.is_land == true,empath:rules.has(a,2048) && !rules.has(d,33554432),
			trance:rules.has(d,262144) && !rules.has(a,33554432)};
	}
	const odds = #js_call('game/combat','forecast',forecast);
	state.odds = odds; state.modifiers = powers.modifiers; state.stage = 'odds'; a.movement = #max(0.0,state.move - 1.0);
};
const validate = (e) => {
	if (pending(e.game) != null || e.game.is_turn_complete(e.caller)) { return 'Finish the pending encounter'; }
	const reason=attack.validate(e);
	if (reason=='Attacking from sea requires Amphibious Pods' || reason=='Targeting aircraft in flight requires Air Superiority') { return; }
	return reason;
};
const approach = (e) => {
	const a = e.data.attacker; const d = e.data.defender; const game = e.game;
	const state = {actor:a.id + 0,target:d.id + 0,owner:a.owner + 0,peer:d.owner + 0,turn:game.get_turn(),
		move:a.movement + 0.0,x:d.get_tile().x + 0,y:d.get_tile().y + 0,stage:'',attacker:a.get_def().name + '',defender:d.get_def().name + '',gas:false};
	const key = 'battle_spotted_' + #to_string(state.owner) + '_' + #to_string(state.target);
	const prev = game.get(key); const receipt = {key:key,spotted:prev,move:state.move};
	if (game.get('combat_odds') == true && prev != state.turn) {
		game.set(key,state.turn); state.stage = 'spotted'; signal(game,state); return receipt;
	}
	const refusal=attack.validate(e);
	if (#is_defined(refusal)) { state.stage='refused'; state.reason=refusal; signal(game,state); return receipt; }
	if (rules.has(a,1048576)) { state.stage = 'gas'; }
	else if (game.get('combat_odds') == true) { quote(e,state); }
	else { game.event('attack_unit',{attacker:a,defender:d,present:true}); return receipt; }
	game.set('combat_encounter',state); signal(game,state); return receipt;
};
const response_error = (e) => {
	const game = e.game; const d = e.data; const s = pending(game);
	if (d.action == 'preference') { if (e.caller != game.get_player().id || !#include('computer_production').offline(game)) { return 'Combat preference unavailable'; } if (#typeof(d.odds) == 'Bool') { return; } return 'Invalid combat preference'; }
	if (s == null || d.actor != s.actor || d.target != s.target || d.stage != s.stage || e.caller != game.get_player().id || s.turn != game.get_turn()) { return 'Stale combat decision'; }
	if (s.stage == 'odds' || s.stage == 'gas') {
		if (!game.um.has_unit(s.actor) || !game.um.has_unit(s.target)) { return 'Combatant unavailable'; }
		const a = game.um.get_unit(s.actor); const target = game.um.get_unit(s.target); const dst = target.get_tile();
		if (a.owner != e.caller || target.owner != s.peer || !a.get_tile().is_adjactent_to(dst) || dst.x != s.x || dst.y != s.y ||
			a.movement != (s.stage == 'odds' ? #max(0.0,s.move - 1.0) : s.move)) { return 'Combatants changed'; }
	}
	if ((s.stage == 'gas' && (d.action == 'armed' || d.action == 'plain')) ||
		(s.stage == 'odds' && (d.action == 'cancel' || d.action == 'proceed')) ||
		(s.stage == 'seizure' && d.action == 'ok') || ((s.stage == 'call' || s.stage == 'probe_call') && d.action == 'close') || (s.stage == 'promotion' && d.action == 'ok') ||
		(s.stage == 'milestone' && d.action == 'back') || (s.stage == 'gallery' && d.action == 'close')) { return; }
	return 'Unknown combat decision';
};
const response = (e) => {
	const game = e.game; const d = e.data; const before = pending(game);
	const r = {}; r.prior = before;
	if (d.action == 'preference') { r.old = game.get('combat_odds') == true; game.set('combat_odds',d.odds); return r; }
	let next = #clone(before);
	if (before.stage == 'gas' || before.stage == 'odds') {
		const a = game.um.get_unit(before.actor); const target = game.um.get_unit(before.target);
		r.move = a.movement + 0.0; a.movement = before.move;
		const battle = {caller:e.caller,data:{}}; battle.game = game; battle.data.attacker = a; battle.data.defender = target;
		if (before.stage == 'gas' && game.get('combat_odds') == true) {
			next.gas = d.action == 'armed'; battle.data.nerve_gas = next.gas; quote(battle,next);
		} else if (d.action == 'cancel') { next.stage = 'call'; game.select_unit(a); }
		else {
			game.event('attack_unit',{attacker:a,defender:target,present:true,nerve_gas:before.gas || d.action == 'armed'}); next = null;
		}
	} else if (before.stage == 'seizure') {
		let has_city=false; for (city of game.bm.get_bases()) { if (city.get_owner().id == before.owner) { has_city=true; } }
		if (!has_city) {
			r.restore_faction=game.confirm_capital_loss(before.owner);
			r.eliminated='eliminated_' + #to_string(before.owner); game.set(r.eliminated,true);
			for (unit of game.um.get_units()) { if (unit.owner==before.owner) { game.event('despawn_unit',{unit:unit}); } }
		}
		next=null;
	} else if (before.stage == 'promotion') {
		const dead = game.um.get_unit(before.dead);
		if (dead.health > 0.0) { throw Error('Battle casualty changed'); }
		game.event('despawn_unit',{unit:dead});
		if (game.get('first_battle') != true) { next.stage = 'milestone'; game.set('first_battle',true); r.first = true; }
		else { next = null; }
	} else if (before.stage == 'milestone') { next.stage = 'gallery'; }
	else { next = null; }
	game.set('combat_encounter',next);
	if (before.stage == 'probe_call') { r.move_probe = #include('probe_patrol').resume(e,before); }
		else if (next != null) { signal(game,next); }
	else if (before.computer == true && !#is_defined(r.eliminated) && game.is_master()) { #include('computer_combat').next(game); }
	return r;
};
return {pending:pending,validate:validate,approach:approach,response_error:response_error,response:response,
	undo_approach:(e) => {
		const r=e.applied; e.data.attacker.movement=r.move; e.game.set('combat_encounter',null);
		if (#is_defined(r.spotted)) { e.game.set(r.key,r.spotted); } else { e.game.unset(r.key); }
	},
	undo_response:(e) => {
		const r=e.applied;
		if (e.data.action == 'preference') { e.game.set('combat_odds',r.old); return; }
		if (#is_defined(r.move)) { const a=e.game.um.get_unit(r.prior.actor); a.movement=r.move; }
		if (#is_defined(r.move_probe) && r.move_probe != null) { #include('event/move_unit').rollback(r.move_probe); }
		if (#is_defined(r.eliminated)) { r.restore_faction(); e.game.unset(r.eliminated); }
		if (r.first == true) { e.game.unset('first_battle'); }
		e.game.set('combat_encounter',r.prior);
	},
};
