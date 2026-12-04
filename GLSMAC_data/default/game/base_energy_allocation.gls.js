const specialists = #include('base_specialist_bonus');
return {
	get: (base, total_energy) => {
		let rates = [50, 0, 50];
		if (#typeof(base.get_owner) == 'Callable') {
			const owner = base.get_owner();
			if (#typeof(owner.get_social_allocation) == 'Callable') { rates = owner.get_social_allocation(); }
		}
		const allocation_labs = #to_float(rates[2]) / 100.0;
		const allocation_psych = #to_float(rates[1]) / 100.0;
		const bonuses = specialists.get(base);
		const result = {
			labs: {allocation: allocation_labs, value: #round(#to_float(total_energy) * allocation_labs), bonus: bonuses.labs},
			psych: {allocation: allocation_psych, value: #round(#to_float(total_energy) * allocation_psych), bonus: bonuses.psych},
		};
		// Two half-units may round up independently. Assign the last unit
		// only once, giving the existing Labs allocation precedence.
		if (total_energy >= 0) { result.psych.value = #min(result.psych.value, total_energy - result.labs.value); }
		result.economy = {
			allocation: #to_float(rates[0]) / 100.0,
			value: total_energy - result.labs.value - result.psych.value, bonus: bonuses.economy,
		};
		if (#typeof(base.has_facility) == 'Callable') {
			if (base.has_facility('NETWORK_NODE')) { result.labs.bonus = result.labs.bonus + (result.labs.value + result.labs.bonus + 1) / 2; }
			let commercial = 0;
			for (id of ['ENERGY_BANK','TREE_FARM','HYBRID_FOREST']) { if (base.has_facility(id)) { commercial++; } }
			result.economy.bonus = result.economy.bonus + ((result.economy.value + result.economy.bonus) * commercial + 1) / 2;
			let multiplier = 0;
			for (id of ['HOLOGRAM_THEATRE','TREE_FARM','HYBRID_FOREST']) { if (base.has_facility(id)) { multiplier++; } }
			result.psych.bonus = result.psych.bonus + ((result.psych.value + result.psych.bonus) * multiplier + 1) / 2;
		}
		return result;
	},
};
