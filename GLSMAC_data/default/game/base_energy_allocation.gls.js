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
		return result;
	},
};
