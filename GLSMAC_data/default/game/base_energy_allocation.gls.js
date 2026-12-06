const specialists = #include('base_specialist_bonus');
return {
	get: (base, supplied_energy, owner_turn, next_policy) => {
		let total_energy = supplied_energy + 0;
		let first_budget = false;
		let rates = [50, 0, 50];
		if (#typeof(base.get_owner) == 'Callable') {
			const owner = base.get_owner();
			if (#typeof(owner.get_social_allocation) == 'Callable') { rates = owner.get_social_allocation(); }
			if (owner.type == 'computer' && #typeof(owner.get_social_state) == 'Callable' && #typeof(base.has_facility) == 'Callable') {
				const social = owner.get_social_state();
				let economy = next_policy == true ? social.pending_ratings[0] : social.ratings[0];
				if (owner_turn == 1 && #typeof(owner.get_faction) == 'Callable') {
					const base_rating = owner.get_faction().base_economy_rating;
					if (#typeof(base_rating) == 'Int' && base_rating < 0) { economy = base_rating + 0; }
				}
				if (economy > 0 && base.has_facility('HEADQUARTERS')) {
					// At the Morgan capital the first odd credit goes to the reserve.
					// The larger Free Market budget also covers worked squares.
					total_energy += economy < 2 ? 1 : (base.get_size() + 1 + #max(0,economy - 2) * 2);
					first_budget = owner_turn == 2 && rates == [50,0,50];
				} else if (economy < (0 - 1)) {
					// The low ECONOMY rating also consumes the lone energy
					// from an ordinary base square after conquest.
					total_energy = #max(0,total_energy - 1);
					first_budget = owner_turn == 2 && rates == [50,0,50];
				}
			}
		}
		const allocation_labs = #to_float(rates[2]) / 100.0;
		const allocation_psych = #to_float(rates[1]) / 100.0;
		const bonuses = specialists.get(base);
		const result = {
			labs: {allocation: allocation_labs, value: #round(#to_float(total_energy) * allocation_labs), bonus: bonuses.labs},
			psych: {allocation: allocation_psych, value: #round(#to_float(total_energy) * allocation_psych), bonus: bonuses.psych},
		};
		if (first_budget) { result.labs.value = total_energy / 2; }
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
