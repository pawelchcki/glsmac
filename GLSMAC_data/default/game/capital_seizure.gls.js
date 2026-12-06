const movement=#include('event/move_unit');
const eligible=(game,unit,city) => {
	return city != null && city.get_owner().id==game.get_player().id && city.has_facility('HEADQUARTERS') && city.get_size()==1 &&
		#sizeof(city.get_tile().get_units())==0 && !#is_defined(movement.validate_at(game,unit,unit.get_tile(),city.get_tile()));
};
return {eligible:eligible,
	validate:(e) => {
		if (!eligible(e.game,e.data.unit,e.data.tile.get_base())) { return 'Capital is defended'; }
		return movement.validate(e);
	},
	resolve:movement.resolve,
	apply:(e) => {
		const game=e.game; const unit=e.data.unit; const base=e.data.tile.get_base();
		const donor=base.get_owner(); const actor=game.get_player(unit.owner);
		const balance=donor.get_energy_state().credits; const amount=balance / 2;
		const state={stage:'seizure',actor:unit.id + 0,target:base.id + 0,city:base.name + '',peer:actor.id + 0,
			owner:donor.id + 0,amount:amount,turn:game.get_turn(),computer:true};
		const receipt={}; const child={caller:e.caller}; child.game=game; child.data=e.data; child.resolved=e.resolved;
		if (e.resolved.is_movement_successful) {
			if (amount>0) {
				receipt.debit=donor.change_energy(0-amount,balance,state.turn);
				try { receipt.credit=actor.change_energy(amount,actor.get_energy_state().credits,state.turn); }
				catch { : (err) => { donor.rollback_energy(receipt.debit); throw Error(err.reason); } }
			}
			try { receipt.city=game.seize_small_capital(unit.id,base.id); }
			catch { : (err) => { if (#is_defined(receipt.debit)) { actor.rollback_energy(receipt.credit); donor.rollback_energy(receipt.debit); } throw Error(err.reason); } }
			child.on_finished=() => { game.set('combat_encounter',state); game.trigger('combat_presentation',state); };
		} else { child.on_finished=e.on_finished; }
		try { receipt.move=movement.apply(child); }
		catch { : (err) => {
			if (#is_defined(receipt.city)) { receipt.city(); }
			if (#is_defined(receipt.debit)) { actor.rollback_energy(receipt.credit); donor.rollback_energy(receipt.debit); } throw Error(err.reason);
		} }
		receipt.child=child; receipt.state=state; return receipt;
	},
	rollback:(e) => {
		const r=e.applied; const game=e.game; const child=r.child; child.applied=r.move;
		const donor=game.get_player(r.state.owner); const actor=game.get_player(r.state.peer);
		movement.validate_rollback(child);
		if (#is_defined(r.debit)) { donor.validate_energy_rollback(r.debit); actor.validate_energy_rollback(r.credit); }
		if (#is_defined(r.city)) { r.city(); game.set('combat_encounter',null); }
		if (#is_defined(r.debit)) { actor.rollback_energy(r.credit); donor.rollback_energy(r.debit); }
		movement.rollback(child);
	},
};
