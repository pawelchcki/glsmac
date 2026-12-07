// Take two traversable edges around a protected capital. The incoming call
// separates the two moves. Keep both edges outside the city itself.
const move=#include('event/move_unit');
const protected_owner=#include('probe_subversion').protected_owner;
const ring=['N','NE','E','SE','S','SW','W','NW'];
const at=(game,unit,origin,dir) => {
	const where=game.tm.get_terrain_state(origin.x,origin.y).neighbors[dir];
	if (where==null) { return null; }
	const tile=game.tm.get_tile(where.x,where.y);
	if (tile.get_base()!=null || #is_defined(move.validate_at(game,unit,origin,tile))) { return null; }
	return tile;
};
const proposal=(game,unit,human) => {
	if (unit.def!='ProbeTeam' || !protected_owner(game,human)) { return null; }
	const src=unit.get_tile();
	const neighbors=game.tm.get_terrain_state(src.x,src.y).neighbors;
	for (let i=0;i<8;i++) {
		const dir=ring[i]; const where=neighbors[dir];
		if (where!=null) {
			const capital=game.tm.get_tile(where.x,where.y).get_base();
			if (capital!=null && capital.get_owner().id==human && capital.has_facility('HEADQUARTERS')) {
				const index=(i+7)%8; const heading=ring[index];
				const first=at(game,unit,src,heading);
				if (first!=null && at(game,unit,first,heading)!=null) {
					return {unit_id:unit.id + 0,target_id:0,order:'bypass',x:first.x + 0,y:first.y + 0,heading:heading,turn:game.get_turn()};
				}
			}
		}
	}
	return null;
};
return {proposal:proposal,validate:move.validate,resolve:move.resolve,
	apply:(e) => {
		const unit=e.data.unit; const game=e.game; const finish=e.on_finished;
		e.on_finished=() => {
			if (!e.resolved.is_movement_successful) { finish(); return; }
			const state={stage:'probe_call',turn:game.get_turn(),actor:unit.id + 0,target:0,peer:unit.owner + 0,
				heading:e.data.heading + '',owner:game.get_player().id + 0};
			game.set('combat_encounter',state); game.trigger('combat_presentation',state);
		};
		return move.apply(e);
	},rollback:move.rollback,
	resume:(e,state) => {
		const game=e.game; const unit=game.um.get_unit(state.actor); const tile=at(game,unit,unit.get_tile(),state.heading);
		if (tile==null || unit.movement<=0.0) { #include('computer_combat').next(game); return null; }
		const child={caller:unit.owner + 0,data:{}}; child.game=game; child.data.unit=unit; child.data.tile=tile;
		const error=move.validate(child); if (#is_defined(error)) { throw Error(error); }
		child.resolved=move.resolve(child); child.on_finished=() => { #include('computer_combat').next(game); };
		child.applied=move.apply(child); return child;
	},
};
