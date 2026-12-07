const combat = #include('../combat');
const attack = #include('attack_unit');
const friendly = #include('../pact').friendly;
const battery = (u) => { return u.def == 'SporeLauncher' || combat.has(u,32768); };
const range = (src, dst) => {
	if (src == dst) { return 0; }
	if (src.is_adjactent_to(dst)) { return 1; }
	for (tile of src.get_surrounding_tiles()) { if (tile.is_adjactent_to(dst)) { return 2; } }
	return 0;
};
const targets = (e) => {
	const gun = e.data.attacker; const tile = e.data.tile;
	const units = []; let duel = null;
	for (unit of tile.get_units()) {
		if (unit.health > 0.0 && !friendly(e.game,gun.owner,unit.owner) && (!unit.is_air || tile.get_base() != null)) {
			units :+ unit;
			if (battery(unit) && (duel == null || unit.id < duel.id)) { duel = unit; }
		}
	}
	const result = {}; result.units = units; result.duel = duel; return result;
};
const validate = (e) => {
	const gun = e.data.attacker; const tile = e.data.tile;
	if (gun.owner != e.caller || !battery(gun) || gun.health <= 0.0 || gun.movement <= 0.0 ||
		gun.get_tile().is_locked() || tile.is_locked() || range(gun.get_tile(),tile) == 0) { return 'Battery or target unavailable'; }
	if (#sizeof(targets(e).units) == 0) { return 'No bombardment target'; }
};
const battle = (e, defender) => {
	const args = {caller:e.caller,data:{}}; args.data.attacker = e.data.attacker; args.data.defender = defender; args.game = e.game;
	return args;
};
return {
	range:range, battery:battery, validate:validate,
	resolve:(e) => {
		const group = targets(e);
		if (group.duel != null) {
			return {duel:group.duel.id + 0,battle:attack.resolve_duel(battle(e,group.duel))};
		}
		const hits = []; const gun = e.data.attacker; const dst = e.data.tile;
		const cover = dst.get_base() != null || dst.terraforming.bunker == true;
		for (unit of group.units) {
			const model = unit.get_def().combat; const pool = model.reactor * 10;
			const damage = #js_call('game/combat','bombard',{weapon:gun.get_def().combat.offense,armor:model.defense,
				reactor:model.reactor,hp:#round(unit.health * #to_float(pool)),sheltered:cover,roll:e.game.random.get_int(0,99)});
			hits :+ {id:unit.id + 0,damage:#to_float(damage) / #to_float(pool)};
		}
		return {duel:0,hits:hits};
	},
	apply:(e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		if (e.resolved.duel > 0) {
			const args = battle(e,e.game.um.get_unit(e.resolved.duel)); args.data.present=true; args.resolved = e.resolved.battle; args.on_finished = e.on_finished;
			const receipt = {}; receipt.battle = attack.apply(args); receipt.args = args; return receipt;
		}
		const gun = e.data.attacker; const receipt = {move:gun.movement + 0.0,moved:gun.moved_this_turn == true,hits:[]};
		for (hit of e.resolved.hits) {
			const victim = e.game.um.get_unit(hit.id);
			if (victim.get_tile() != e.data.tile || friendly(e.game,gun.owner,victim.owner)) { throw Error('Bombardment target changed'); }
			receipt.hits :+ {id:hit.id + 0,before:victim.health + 0.0,after:#max(0.0,victim.health - hit.damage)};
		}
		for (hit of receipt.hits) { const victim = e.game.um.get_unit(hit.id); victim.health = hit.after; }
		gun.movement = 0.0; gun.moved_this_turn = true;
		e.game.trigger('combat_presentation',{kind:'bombard',stage:'volley',x:e.data.tile.x + 0,y:e.data.tile.y + 0,attacker:gun.get_def().name + '',defender:'',sound:'artillery'});
		return receipt;
	},
	rollback:(e) => {
		const r = e.applied;
		if (#is_defined(r.battle)) { const args = r.args; args.applied = r.battle; attack.rollback(args); return; }
		const gun = e.data.attacker;
		if (gun.movement != 0.0 || !gun.moved_this_turn) { throw Error('Artillery receipt is stale'); }
		for (hit of r.hits) {
			const victim = e.game.um.get_unit(hit.id);
			if (victim.get_tile() != e.data.tile || victim.health != hit.after) { throw Error('Artillery target changed'); }
		}
		for (hit of r.hits) { const victim = e.game.um.get_unit(hit.id); victim.health = hit.before; }
		gun.movement = r.move; gun.moved_this_turn = r.moved;
	},
};
