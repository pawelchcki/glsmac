return (base) => {
	const owner = base.get_owner(); let workers = 0; let drones = 0;
	for (pop of base.get_pops()) {
		const role = pop.get_type();
		if (role == 'WORKER') { workers++; }
		if (role == 'DRONE' || role == 'DRONEPLUS') { workers++; drones++; }
	}
	if (owner.get_difficulty_level() == 'Citizen') { drones = #max(drones,workers - 6); }
	const garrison = [];
	for (unit of base.get_tile().get_units()) {
		const def = unit.get_def();
		if (unit.owner == owner.id && unit.is_land && unit.health > 0.0 && def.combat.kind != 'civilian') { garrison :+ (def.abilities + 0); }
	}
	const after = #js_call('game/unit-abilities','police',{rating:owner.get_social_state().ratings[5],garrison:garrison,drones:drones});
	return {workers:workers,drones:drones,after:after};
};
