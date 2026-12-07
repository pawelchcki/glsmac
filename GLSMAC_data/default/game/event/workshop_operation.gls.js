const workshop = #include('../workshop');
const validate = (e) => {
	const d = e.data;
	if (#typeof(d.source) != 'String' || #typeof(d.target) != 'String' || d.target == '' || #typeof(d.unit_id) != 'Int' ||
		#typeof(d.turn_id) != 'Int' || #typeof(d.credits) != 'Int' || #typeof(d.cost) != 'Int') { return 'Upgrade requires a current design quote'; }
	const quote = e.game.workshop_quote(e.caller, d.turn_id, d.source, d.target, d.unit_id);
	if (quote.error != '') { return quote.error; }
	if (quote.cost != d.cost || quote.credits != d.credits || quote.cost > quote.credits) { return 'Workshop quote changed or exceeds available energy'; }
};
return {
	validate: validate,
	apply: (e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		const d = e.data;
		const world = e.game.workshop_apply(e.caller, d.turn_id, d.source, d.target, d.unit_id, d.cost, d.credits);
		let catalog = null;
		try {
			const parts = #split(d.source, '_');
			if (d.unit_id == 0 && #sizeof(parts) == 2 && parts[0] == 'WORKSHOP') {
				catalog = workshop.retire(e.game, e.game.get_player(e.caller), #to_int(parts[1]));
			}
		} catch { : (err) => { e.game.workshop_undo(world); throw err; } }
		return {world: world, catalog: catalog};
	},
	rollback: (e) => {
		if (e.applied.catalog != null) { workshop.undo(e.game, e.game.get_player(e.caller), e.applied.catalog); }
		e.game.workshop_undo(e.applied.world);
	},
};
