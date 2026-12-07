return {

	validate: (e) => {
		if (e.caller != 0) {
			return 'Only host can process base production';
		}
		if (#typeof(e.data.turn_id) != 'Int' || e.data.turn_id < 1) {
			return 'Production turn must be a positive integer';
		}
		if (e.data.turn_id != e.game.get_turn()) {
			return 'Production turn does not match current turn';
		}
		if (#typeof(e.data.minerals) != 'Int' || e.data.minerals < 0) {
			return 'Production minerals must be a nonnegative integer';
		}
		const production = e.data.base.get_production();
		if (e.data.turn_id <= production.last_processed_turn) {
			return 'Base production already processed for this turn';
		}
	},

	apply: (e) => {
		const base = e.data.base;
		const receipt = base.process_production(e.data.turn_id, e.data.minerals);
		receipt.expected = base.get_production();
		if (receipt.previous.choice_id == 'STOCKPILE_ENERGY') {
			const key = 'stockpile_income_' + #to_string(base.id);
			const amount = base.in_drone_riots() ? 0 : #include('../stockpile').income(e.data.minerals);
			const owner = base.get_owner(); const balance = owner.get_energy_state().credits;
			try {
				if (amount > 0) { receipt.credit = owner.change_energy(amount,balance,e.data.turn_id); }
			} catch { : (err) => { base.restore_production(receipt.previous,''); throw Error(err.reason); } }
			receipt.old_income = e.game.get(key);
			e.game.set(key,[e.data.turn_id + 0,amount + 0,owner.id + 0]);
		}
		if (receipt.added_facility != '' || #is_defined(receipt.unit_receipt)) {
			const completed = receipt.previous.choice_id;
			let name = completed;
			for (choice of base.get_owner().get_production_choices()) { if (choice.id == completed) { name = choice.name + ''; } }
			let waiting = #sizeof(base.get_production_queue());
			if (#is_defined(receipt.previous.waiting) && base.get_production().choice_id != '') { waiting++; }
			let project = false;
			if (receipt.added_facility != '') {
				const facilities = base.get_facilities(true); const facility = facilities[receipt.added_facility];
				name = facility.name + ''; project = facility.project == true;
			}
			receipt.notice = {player_id:base.get_owner().id + 0,base_id:base.id + 0,base_name:base.name + '',
				city_item:completed, governor:base.get_governor().flags >= 128, name:name, project:project, facility:receipt.added_facility, waiting:waiting, year:e.game.get_year()};
		}
		if (#is_defined(receipt.unit_id)) {
			const player = base.get_owner();
			const unit = e.game.get_um().get_unit(receipt.unit_id);
			receipt.notice = {player_id: player.id + 0, base_id: base.id + 0, base_name: base.name + '',
				unit_id: receipt.unit_id + 0, name: unit.get_def().name + '', first_prototype: receipt.first_prototype};
		}
		return receipt;
	},

	rollback: (e) => {
		if (#is_defined(e.applied.expected) && #typeof(e.data.base.get_production) == 'Callable' && e.data.base.get_production() != e.applied.expected) {
			throw Error('Base production receipt is stale');
		}
		if (#is_defined(e.applied.previous) && e.applied.previous.choice_id == 'STOCKPILE_ENERGY') {
			const owner = e.data.base.get_owner();
			if (#is_defined(e.applied.credit)) { owner.rollback_energy(e.applied.credit); }
			e.game.set('stockpile_income_' + #to_string(e.data.base.id),e.applied.old_income);
		}
		if (#is_defined(e.applied.unit_receipt)) {
			e.data.base.rollback_unit_production(e.applied.unit_receipt);
		} else {
			e.data.base.restore_production(e.applied.previous, e.applied.added_facility);
		}
	},

};
