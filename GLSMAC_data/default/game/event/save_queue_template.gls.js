const validate = (e) => {
	const d = e.data; const base = d.base; const player = base.get_owner();
	if (e.caller != player.id || d.turn_id != e.game.get_turn() || e.game.is_turn_complete(e.caller)) { return 'Queue template owner or turn changed'; }
	if (#typeof(d.slot) != 'Int' || d.slot < 0 || d.slot > 7 || #typeof(d.name) != 'String' || d.name == '') { return 'Invalid queue template'; }
	if (d.previous != player.get_queue_template(d.slot) || d.production != base.get_production()) { return 'Queue template or source city changed'; }
};
return {
	validate:validate,
	apply:(e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		const d = e.data; const template = {name:d.name + '', active:d.production.choice_id + '', waiting:d.base.get_production_queue()};
		d.base.get_owner().set_queue_template(d.slot, template); return template;
	},
	rollback:(e) => {
		const d = e.data; const owner = d.base.get_owner();
		if (owner.id != e.caller || owner.get_queue_template(d.slot) != e.applied) { throw Error('Saved template has changed'); }
		owner.set_queue_template(d.slot, d.previous);
	},
};
