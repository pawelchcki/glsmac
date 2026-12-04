// The first population in an arid city can be a Doctor solely because every
// vacant square yielded zero at landing. Terraforming and social changes
// can make a vacancy productive on a later round.
const tile_energy_bonus = (base) => {
	// The computer budget in base_energy_allocation models this bonus at HQ.
	if (#typeof(base.get_owner) != 'Callable') { return false; }
	const owner = base.get_owner();
	return owner.type == 'computer' && #typeof(owner.get_social_state) == 'Callable' &&
		#typeof(base.has_facility) == 'Callable' && base.has_facility('HEADQUARTERS') && owner.get_social_state().ratings[0] >= 2;
};
const reassign = (game,base) => {
	if (#typeof(base.get_owner) != 'Callable' || base.get_owner().type != 'computer' || base.get_size() != 1 || base.has('pending_starvation')) { return; }
	if (!tile_energy_bonus(base) && !base.has_nearby_resource_improvement()) { return; }
	const citizens = base.get_pops(); const pop = citizens[0];
	if (pop.get_type() != 'DOCTOR' || pop.has('worked_tile')) { return; }
	const assignment = game.get('f_base_choose_growth_assignment')(game,base);
	if (!#is_defined(assignment.worked_tile)) { return; }
	game.get('f_base_pop_work_tile')(base,pop,assignment.worked_tile);
	return {pop:pop,tile:assignment.worked_tile};
};
return {tile_energy_bonus:tile_energy_bonus,reassign:reassign};
