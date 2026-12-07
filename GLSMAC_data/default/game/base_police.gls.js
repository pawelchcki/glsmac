return (base) => {
	const owner = base.get_owner(); let workers = 0; let drones = 0;
	for (pop of base.get_pops()) {
		const role = pop.get_type();
		if (role == 'WORKER') { workers++; }
		if (role == 'DRONE' || role == 'DRONEPLUS') { workers++; drones++; }
	}
	if (owner.get_difficulty_level() == 'Citizen') { drones = #max(drones,workers - 6); }
	const suppression = #typeof(base.get_unit_support) == 'Callable' ? base.get_unit_support().suppression : 0;
	return {workers:workers,drones:drones,after:#max(0,drones - suppression),suppression:suppression};
};
