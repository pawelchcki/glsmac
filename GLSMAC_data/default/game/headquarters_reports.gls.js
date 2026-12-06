const losses = #include('military_losses');
const allocation = #include('base_energy_allocation');
const energy = #include('energy_income');
return {
	budget: (game, player) => {
		const rows = [
			'Energy reserves: ' + #to_string(player.get_energy_state().credits),
			'Annual income: ' + #to_string(energy.income(game, player.id)),
		];
		let fees = 0;
		for (base of game.get_bm().get_bases()) {
			if (base.get_owner().id == player.id) {
				const net = base.get_intake().ENERGY - base.get_consumption().ENERGY; const split = allocation.get(base, net);
				rows :+ (base.name + '   Economy ' + #to_string(split.economy.value + split.economy.bonus) +
					'   Psych ' + #to_string(split.psych.value + split.psych.bonus) + '   Labs ' + #to_string(split.labs.value + split.labs.bonus));
				for (facility of base.get_facilities(true)) {
					rows :+ ('    ' + facility.name + '    Maintenance ' + #to_string(facility.maintenance));
					fees += facility.maintenance;
				}
			}
		}
		rows :+ ('Base expenditures: ' + #to_string(fees));
		return rows;
	},
	projects: (game, player) => {
		const rows = [];
		for (base of game.get_bm().get_bases()) {
			if (base.get_owner().id == player.id) {
				const production = base.get_production();
				for (choice of base.get_production_choices(true)) {
					if (choice.id == production.choice_id && #is_defined(choice.project) && choice.project == true) {
						rows :+ {base_id:base.id + 0, city: base.name + '', name: choice.name + '', status: 'Under Construction', description: choice.description + '', id: choice.id + ''};
					}
				}
				const facilities = base.get_facilities(true);
				for (id in facilities) {
					const item = facilities[id];
					if (item.project == true) { rows :+ {base_id:base.id + 0, city: base.name + '', name: item.name + '', status: 'Complete', description: item.description + '', id: id + ''}; }
				}
			}
		}
		return rows;
	},
	units: (game, player) => {
		const rows = []; const designs = game.get('starting_unit_rules');
		for (choice of player.get_production_choices()) {
			if (choice.type == 'unit') {
				const active = []; let pending = 0;
				let category = 'Land Units';
				if (choice.unit_id == 'Formers' || choice.unit_id == 'SeaFormers' || choice.unit_id == 'ColonyPod' || choice.unit_id == 'SupplyCrawler' || choice.unit_id == 'ProbeTeam') { category = 'Non-Combat Units'; }
				for (unit of game.get_um().get_units_of_type(choice.unit_id)) {
					if (unit.owner == player.id) {
						active :+ (unit.id + 0);
						if (category != 'Non-Combat Units') {
							if (unit.is_water) { category = 'Naval Units'; } else if (unit.get_def().is_air) { category = 'Air Units'; }
						}
					}
				}
				for (base of game.get_bm().get_bases()) {
					if (base.get_owner().id == player.id && base.get_production().choice_id == choice.id) { pending++; }
				}
				const lost = losses.count(game,player.id,choice.unit_id);
				if (#sizeof(active) > 0 || pending > 0 || lost > 0) {
					let role = category; let preview = null;
					if (#typeof(designs) == 'Array') {
						for (design of designs) {
							if (design.id == choice.unit_id) {
								preview = #include('../units/render')(design);
								if (design.weapon_mode == 9) { role = 'Planting/Terraforming'; }
								if (design.id == 'ScoutPatrol') {
									role = 'Explore/Defense, ' + #to_string(design.combat.offense) + '/' + #to_string(design.combat.defense) + '/' + #to_string(design.movement);
								}
							}
						}
					}
					rows :+ {id:choice.id + '',name:choice.name + '',category:category,units:active,pending:pending,lost:lost,role:role,preview:preview};
				}
			}
		}
		return rows;
	},
};
