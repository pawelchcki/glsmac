return (base) => {
	let drones = 0; let talents = 0; let workers = 0;
	for (pop of base.get_pops()) {
		const role = pop.get_type();
		if (role == 'DRONE' || role == 'DRONEPLUS') { drones++; }
		if (role == 'TALENT') { talents++; }
		if (role == 'WORKER') { workers++; }
	}
	const owner = base.get_owner();
	const genome = #typeof(owner.has_project) == 'Callable' && owner.has_project('HUMAN_GENOME_PROJECT');
	const transit = #typeof(owner.has_project) == 'Callable' && owner.has_project('PLANETARY_TRANSIT_SYSTEM');
	const police = #typeof(base.get_unit_support) == 'Callable' ? base.get_unit_support().suppression : 0;
	let pacified = base.has_facility('RECREATION_COMMONS') ? 2 : 0;
	if (transit && base.get_size() <= 3) { pacified++; }
	const remaining = #max(0,drones - police - pacified);
	if (genome && workers + drones - remaining > 0) { talents++; }
	return {talents:talents,drones:remaining,police:police,facilities:pacified};
};
