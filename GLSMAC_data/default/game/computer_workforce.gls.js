// The first population in an arid city can be a Doctor solely because every
// vacant square yielded zero at landing. A +2 ECONOMY makes those squares
// productive. Revisit this one-citizen assignment after ordinary city upkeep.
const tile_energy_bonus = (base) => {
	// The computer budget in base_energy_allocation models this bonus at HQ.
	const owner = base.get_owner();
	return owner.type == 'computer' && #typeof(owner.get_social_state) == 'Callable' &&
		#typeof(base.has_facility) == 'Callable' && base.has_facility('HEADQUARTERS') && owner.get_social_state().ratings[0] >= 2;
};
return {
	tile_energy_bonus:tile_energy_bonus,
	reassign:(game,base) => {
		if (base.get_size() != 1 || base.get_owner().type != 'computer') { return; }
		const citizens = base.get_pops(); const pop = citizens[0];
		if (pop.get_type() != 'DOCTOR' || pop.has('worked_tile')) { return; }
		const assignment = game.get('f_base_choose_growth_assignment')(game,base);
		if (!#is_defined(assignment.worked_tile)) { return; }
		game.get('f_base_pop_work_tile')(base,pop,assignment.worked_tile);
		return {pop:pop,tile:assignment.worked_tile};
	},
};
