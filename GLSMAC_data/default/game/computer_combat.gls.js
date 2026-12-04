const attack = #include('event/attack_unit');
const guns = #include('event/bombard_tile');
const move = #include('event/move_unit');
const offline = #include('computer_production').offline;
const marker = (id) => { return 'computer_battle_turn_' + #to_string(id); };
const homeward = (game, actor) => {
	for (base of game.bm.get_bases()) {
		const tile = base.get_tile();
		if (base.get_owner().id == actor.owner && base.has_facility('HEADQUARTERS') &&
			!#is_defined(move.validate_at(game,actor,actor.get_tile(),tile))) { return tile; }
	}
	return null;
};
const proposal = (game, actor) => {
	if (actor.owner >= 7 || game.get_player(actor.owner).type != 'computer' || !actor.needs_orders() ||
		actor.health <= 0.0 || actor.get_tile().is_locked() || game.get(marker(actor.id)) == game.get_turn()) { return null; }
	const human = game.get_player().id;
	if ((game.get_relationship(actor.owner,human) / 16) % 2 == 0 || (game.get_relationship(human,actor.owner) / 16) % 2 == 0) { return null; }
	if (actor.def == 'ProbeTeam') { return #include('probe_patrol').proposal(game,actor,human); }
	const psi = actor.def == 'MindWorms'; const gun = guns.battery(actor);
	if (!psi && !gun && actor.def != 'ScoutPatrol') { return null; }
	const origin = actor.get_tile();
	if (actor.def == 'ScoutPatrol') {
		for (tile of origin.get_surrounding_tiles()) {
			const city=tile.get_base();
			if (#include('capital_seizure').eligible(game,actor,city)) {
				return {unit_id:actor.id + 0,target_id:0,x:tile.x + 0,y:tile.y + 0,order:'seize',turn:game.get_turn() + 0};
			}
		}
	} let best = null; let best_range = 3;
	const candidates = origin.get_surrounding_tiles(); const nearby = [];
	for (tile of candidates) { nearby :+ tile; if (gun) { for (other of tile.get_surrounding_tiles()) { nearby :+ other; } } }
	for (tile of nearby) {
		const distance = guns.range(origin,tile);
		if (distance > 0 && !tile.is_locked()) {
			for (unit of tile.get_units()) {
				if (unit.owner == human && unit.health > 0.0 && !unit.is_air &&
					(best == null || distance < best_range || (distance == best_range && unit.id < best.id))) {
					best = unit; best_range = distance;
				}
			}
		}
	}
	if (best == null) { return null; }
	const decision = #js_call('game/combat','computerOrder',{psi:psi,artillery:gun,distance:best_range,
		target_hp:#round(best.health * 10.0),attacker_hp:#round(actor.health * 10.0)});
	if (decision == 'hold') { return null; }
	const dest = decision == 'return' ? homeward(game,actor) : best.get_tile();
	if (dest == null) { return null; }
	return {unit_id:actor.id + 0, target_id:best.id + 0, x:dest.x + 0,y:dest.y + 0,order:decision,turn:game.get_turn() + 0};
};
const enqueue = (game) => {
	if (#typeof(game.get) != 'Callable' || game.get('computer_combat_enabled') != true || !offline(game)) { return false; }
	let first = null; let owner = 7;
	for (unit of game.um.get_units()) {
		// Vehicles enumerate by creation ID. A later reinforcement of an
		// earlier faction still has priority over the next faction's units.
		if (unit.owner < owner) {
			const order = proposal(game,unit);
			if (order != null) { first = order; owner = unit.owner + 0; }
		}
	}
	if (first == null) { return false; }
	game.event('computer_combat',first); return true;
};
const next = (game) => {
	if (!enqueue(game)) {
		#include('energy_income').enqueue(game);
		game.event('advance_turn',{turn_id:game.get_turn() + 1});
	}
};
const args = (e) => {
	const d = e.data; const actor = e.game.um.get_unit(d.unit_id);
	const result = {caller:actor.owner + 0,data:{}}; result.game = e.game;
	result.data.present = true; result.data.attacker = actor; if (d.target_id > 0) { result.data.defender = e.game.um.get_unit(d.target_id); }
	result.data.heading = d.heading; result.data.unit = actor; result.data.tile = e.game.tm.get_tile(d.x,d.y);
	return result;
};
// The recorded AI battery returned without spending movement or inflicting
// damage on a healthy distant Scout. Keep evaluation apart from a live volley.
const range_only = {
	validate:guns.validate,
	resolve:(e) => { return {target:e.data.defender.id + 0}; },
	apply:(e) => {
		for (let attempt=0;attempt<6;attempt++) {
			if (#is_defined(guns.validate(e))) { break; }
			e.game.trigger('artillery_evaluation',{actor:e.data.attacker.id + 0,target:e.resolved.target,attempt:attempt+1,
				x:e.data.tile.x + 0,y:e.data.tile.y + 0});
		}
		e.on_finished();
	},
	rollback:(e) => {},
};
const handler = (order) => {
	if (order == 'range') { return range_only; }
	if (order == 'bypass') { return #include('probe_patrol'); }
	if (order == 'seize') { return #include('capital_seizure'); }
	if (order == 'return') { return move; }
	if (order == 'attack') { return attack; }
	return guns;
};
const validate = (e) => {
	const game = e.game; const d = e.data;
	if (e.caller != 0 || !offline(game) || !game.is_turn_complete(0) || game.get('computer_combat_enabled') != true ||
		#typeof(d.unit_id) != 'Int' || !game.um.has_unit(d.unit_id) || proposal(game,game.um.get_unit(d.unit_id)) != d) { return 'Rival combat order changed'; }
	return handler(d.order).validate(args(e));
};
return {
	enqueue:enqueue, next:next, proposal:proposal,
	validate:validate,
	resolve:(e) => { return handler(e.data.order).resolve(args(e)); },
	apply:(e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		const child = args(e); child.resolved = e.resolved;
		const key = marker(e.data.unit_id); const prev = e.game.get(key); e.game.set(key,e.data.turn);
		const done = () => { if (e.game.is_master()) { next(e.game); } };
		child.on_finished = done;
		let r = null;
		try { r = handler(e.data.order).apply(child); }
		catch { : (err) => { if (#is_defined(prev)) { e.game.set(key,prev); } else { e.game.unset(key); } throw Error(err.reason); } }
		if (e.data.order == 'bombard' && e.resolved.duel == 0) { done(); }
		const receipt = {}; receipt.child = child; receipt.result = r; receipt.prior = prev; return receipt;
	},
	rollback:(e) => {
		const r = e.applied; const child = r.child; child.applied = r.result;
		handler(e.data.order).rollback(child);
		const key = marker(e.data.unit_id);
		if (#is_defined(r.prior)) { e.game.set(key,r.prior); } else { e.game.unset(key); }
	},
};
