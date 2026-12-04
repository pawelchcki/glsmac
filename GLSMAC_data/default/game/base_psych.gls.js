return (base) => {
	const citizens = #include('base_police')(base); let talents = 0;
	for (pop of base.get_pops()) {
		const role = pop.get_type();
		if (role == 'TALENT') { talents++; }
	}
	const owner = base.get_owner();
	const genome = #typeof(owner.has_project) == 'Callable' && owner.has_project('HUMAN_GENOME_PROJECT');
	const transit = #typeof(owner.has_project) == 'Callable' && owner.has_project('PLANETARY_TRANSIT_SYSTEM');
	let pacified = base.has_facility('RECREATION_COMMONS') ? 2 : 0;
	if (transit && base.get_size() <= 3) { pacified++; }
	const remaining = #max(0,citizens.after - pacified);
	if (genome && citizens.workers - remaining > 0) { talents++; }
	return {talents:talents,drones:remaining,unmodified:citizens.drones,after_police:citizens.after,workers:citizens.workers,police:citizens.suppression,facilities:pacified};
};
