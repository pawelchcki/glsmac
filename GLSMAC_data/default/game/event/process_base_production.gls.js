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
		if (#is_defined(receipt.unit_id)) {
			const player = base.get_owner();
			const unit = e.game.get_um().get_unit(receipt.unit_id);
			receipt.notice = {player_id: player.id + 0, base_id: base.id + 0, base_name: base.name + '',
				unit_id: receipt.unit_id + 0, name: unit.get_def().name + '', first_prototype: receipt.first_prototype};
		}
		return receipt;
	},

	rollback: (e) => {
		if (#is_defined(e.applied.unit_receipt)) {
			e.data.base.rollback_unit_production(e.applied.unit_receipt);
		} else {
			e.data.base.restore_production(e.applied.previous, e.applied.added_facility);
		}
	},

};
