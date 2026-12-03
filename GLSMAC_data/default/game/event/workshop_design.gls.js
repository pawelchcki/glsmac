const workshop = #include('../workshop');
const owners = #include('../energy_income');
const plan = (e) => {
	const player = owners.resolve(e.game, e.caller);
	if (player == null || !e.game.is_started() || e.game.is_turn_complete(e.caller)) { throw Error('Workshop requires its active player'); }
	const before = workshop.state(e.game, player);
	if (e.data.expected != before) { throw Error('Workshop design selection has changed'); }
	const action = e.data.action;
	if (action == 'reopen') { return workshop.reopen(e.game, player, before); }
	const args = {state: before, technologies: workshop.technologies(e.game, player)};
	if (action == 'apply') {
		args.draft = e.data.draft;
		return workshop.policy(e.game, 'apply', args).state;
	}
	if (action == 'obsolete' || action == 'retire') {
		args.slot = e.data.slot; return workshop.policy(e.game, action, args);
	}
	if (action == 'preferences' && #typeof(e.data.autoDesign) == 'Bool' && #typeof(e.data.autoPrune) == 'Bool') {
		args.autoDesign = e.data.autoDesign; args.autoPrune = e.data.autoPrune;
		return workshop.policy(e.game, action, args);
	}
	throw Error('Unknown Workshop action');
};
return {
	validate: (e) => {
		try { plan(e); }
		catch { : (err) => { return err.reason; } }
	},
	apply: (e) => {
		const next = plan(e); const player = owners.resolve(e.game, e.caller);
		let world = null;
		if (e.data.action == 'retire') {
			const source = workshop.choice(e.data.slot); const turn = e.game.get_turn();
			const quote = e.game.workshop_quote(e.caller, turn, source, '', 0);
			if (quote.error != '') { throw Error(quote.error); }
			world = e.game.workshop_apply(e.caller, turn, source, '', 0, quote.cost, quote.credits);
		}
		let catalog = null;
		try { catalog = workshop.sync(e.game, player, player.get_workshop(), next); }
		catch { : (err) => { if (world != null) { e.game.workshop_undo(world); } throw Error(err.reason); } }
		return {catalog: catalog, world: world};
	},
	rollback: (e) => {
		workshop.undo(e.game, owners.resolve(e.game, e.caller), e.applied.catalog);
		if (e.applied.world != null) { e.game.workshop_undo(e.applied.world); }
	},
};
