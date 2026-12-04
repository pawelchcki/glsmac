const shield=#include('probe_subversion').protected_owner;
const guard=(tile,owner) => {
	let best=null;
	for (unit of tile.get_units()) {
		if (unit.def=='ProbeTeam' && unit.owner==owner && unit.health>0.0 &&
			(best==null || unit.morale>best.morale || (unit.morale==best.morale && unit.id<best.id))) { best=unit; }
	}
	return best;
};
const field=(game,id,enemy) => {
	if (!game.um.has_unit(id) || !game.um.has_unit(enemy)) { return null; }
	const a=game.um.get_unit(id); const d=game.um.get_unit(enemy);
	if (a.def!='ProbeTeam' || d.def!='ProbeTeam' || a.owner!=game.get_player().id || d.owner==a.owner || d.owner>=7 ||
		!a.needs_orders() || d.health<=0.0 || a.get_tile().is_locked() || d.get_tile().is_locked() ||
		!a.get_tile().is_adjactent_to(d.get_tile()) || shield(game,d.owner)) { return null; }
	const base=d.get_tile().get_base();
	if (base!=null && (base.get_owner().id!=d.owner || guard(d.get_tile(),d.owner)!=d)) { return null; }
	return {stage:'defense',unit_id:a.id + 0,target_id:d.id + 0,base_id:base==null ? 0 : base.id + 0,
		owner:a.owner + 0,donor:d.owner + 0,turn:game.get_turn(),name:d.get_def().name + ''};
};
return {guard:guard,field:field,
	resolve:(game,s) => {
		const actor=game.um.get_unit(s.unit_id); const defender=game.um.get_unit(s.target_id);
		return #js_call('game/espionage','winsContest',{actor:actor.morale + 0,guard:defender.morale + 0,
			attack_rating:game.get_player(actor.owner).get_social_state().ratings[8] + 0,
			defense_rating:game.get_player(defender.owner).get_social_state().ratings[8] + 0,
			roll:game.random.get_int(0,99)});
	},
	apply:(game,s,won) => {
		const winner=game.um.get_unit(won ? s.unit_id : s.target_id); const casualty=game.um.get_unit(won ? s.target_id : s.unit_id);
		const r={id:winner.id + 0,morale:winner.morale + 0,movement:winner.movement + 0.0,moved:winner.moved_this_turn==true};
		r.restore=casualty.casualty_restorer(true); game.um.despawn_unit(casualty);
		winner.morale=#min(6,r.morale+1);
		if (won) { winner.movement=0.0; winner.moved_this_turn=true; }
		return r;
	},
	undo:(game,r) => {
		const winner=game.um.get_unit(r.id); r.restore();
		winner.morale=r.morale; winner.movement=r.movement; winner.moved_this_turn=r.moved;
	},
};
