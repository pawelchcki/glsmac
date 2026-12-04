// One offline Operations Director interaction can be pending at a time.
// The donor retains its inventory. The grant occurs only at acknowledgement.
const transfer = #include('event/transfer_research');
const offline = #include('computer_production').offline;
const resolve_base = #include('base_starvation').resolve;
const pending = (game) => {
	if (#typeof(game.get) != 'Callable') { return null; }
	const state = game.get('probe_operation');
	return #typeof(state) == 'Object' ? state : null;
};
const tech = (game, actor, donor) => {
	// Only a single eligible file is covered by the recorded operations.
	let choice = (0 - 1);
	for (let id = 0; id < 88; id++) {
		if (game.technologies.has_tech(id, donor + 1) && !game.technologies.has_tech(id, actor + 1)) {
			if (choice >= 0) { return (0 - 1); }
			choice = id;
		}
	}
	return choice;
};
const target = (game, id, base_id) => {
	if (!game.um.has_unit(id)) { return null; }
	const unit = game.um.get_unit(id);
	if (unit.def != 'ProbeTeam' || unit.health <= 0.0 || unit.movement <= 0.0 || !unit.needs_orders()) { return null; }
	const base = resolve_base(game, base_id);
	if (base != null && #typeof(base.get_owner().has_project) == 'Callable' && base.get_owner().has_project('HUNTER_SEEKER_ALGORITHM')) { return null; }
	if (base == null || base.get_owner().id == unit.owner || unit.get_tile().is_locked() ||
		base.get_tile().is_locked() || !unit.get_tile().is_adjactent_to(base.get_tile())) { return null; }
	const result = {}; result.unit = unit; result.base = base; return result;
};
const sabotage_target = (base) => {
	if (!base.has_facility('HEADQUARTERS')) { return null; }
	const project = base.get_production().choice_id;
	let label = null;
	for (choice of base.get_owner().get_production_choices()) { if (choice.id == project && choice.type != 'custom') { label = choice.name + ''; } }
	if (label == null) { return null; }
	const facilities = base.get_facilities(true); const targets = [];
	for (id in facilities) { if (id != 'HEADQUARTERS' && facilities[id].project != true) { targets :+ (facilities[id].name + ''); } }
	return {project:project + '',production:label,facilities:targets,faction:base.get_owner().get_faction().name + ''};
};
const proposal = (game, unit, base, home) => {
	const donor = base.get_owner().id;
	const id = tech(game, unit.owner, donor);
	const sabotage = home == 0 ? sabotage_target(base) : null;
	if (id < 0 && sabotage == null) { return null; }
	let name = #to_string(id);
	if (#is_defined(game.get('technology_rules'))) {
		for (entry of game.get('technology_rules')) { if (entry.id == id) { name = entry.name + ''; } }
	}
	return {unit_id:unit.id + 0, owner:unit.owner + 0, base_id:base.id + 0, donor:donor + 0,
		turn:game.get_turn() + 0, sabotage:sabotage, tech:id, name:name, city:base.name + '', home_id:home,
		stage:home == 0 ? 'mission' : 'download'};
};
const rival = (game) => {
	if (#typeof(game.get) != 'Callable' || game.get('probe_enabled') != true || !offline(game) || pending(game) != null) { return null; }
	const human = game.get_player();
	for (base of game.bm.get_bases()) {
		if (base.get_owner().id == human.id && #sizeof(base.get_tile().get_units()) == 0) {
			for (tile of base.get_tile().get_surrounding_tiles()) {
				for (unit of tile.get_units()) {
					if (unit.def == 'ProbeTeam' && unit.owner != human.id && unit.owner < 7 &&
						(game.get_relationship(unit.owner, human.id) / 16) % 2 == 1 &&
						(game.get_relationship(human.id, unit.owner) / 16) % 2 == 1) {
						const owner = #include('energy_income').resolve(game,unit.owner);
						if (owner != null && owner.type == 'computer' && owner.get_faction().id == 'HIVE' &&
							target(game,unit.id,base.id) != null) {
							for (home of game.bm.get_bases()) {
								if (home.get_owner().id == unit.owner && home.has_facility('HEADQUARTERS') && !home.get_tile().is_locked()) {
									const plan = proposal(game,unit,base,home.id);
									if (plan != null) { return plan; }
								}
							}
						}
					}
				}
			}
		}
	}
	return null;
};
const grants = (game, state) => {
	const grant = {caller:0, data:{from_player:state.donor, to_player:state.owner, technology:state.tech, reciprocal:(0 - 1)}};
	grant.game = game; return grant;
};
const validate = (e) => {
	const game = e.game; const d = e.data;
	if (e.caller != 0 || !game.is_started() || !offline(game) || #typeof(d.unit_id) != 'Int' || d.unit_id <= 0 ||
		#typeof(d.base_id) != 'Int' || d.base_id <= 0 || #typeof(d.turn) != 'Int' || d.turn != game.get_turn() || d.turn < 1) { return 'Invalid probe operation'; }
	const state = pending(game);
	if (d.action == 'begin') {
		if (state != null || game.is_turn_complete(e.caller)) { return 'Operations Director is unavailable'; }
		const encounter = target(game,d.unit_id,d.base_id);
		if (encounter == null || encounter.unit.owner != e.caller || proposal(game,encounter.unit,encounter.base,0) == null) { return 'No research files available at this adjacent base'; }
		return;
	}
	if (state == null || state.unit_id != d.unit_id || state.base_id != d.base_id || state.turn != d.turn) { return 'Stale probe report'; }
	if (d.action == 'close' && (state.stage == 'loss' || state.stage == 'mission' || state.stage == 'scope' || state.stage == 'target' || state.stage == 'security')) { return; }
	if (d.action != state.stage && !(d.action == 'sabotage' && state.stage == 'mission')) { return 'Stale probe acknowledgement'; }
	const encounter = target(game,d.unit_id,d.base_id);
	if (encounter == null || encounter.base.get_owner().id != state.donor || encounter.unit.owner != state.owner) { return 'Probe encounter changed'; }
	if (d.action == 'sabotage' || state.stage == 'scope' || state.stage == 'target' || state.stage == 'security' || state.stage == 'compromised') {
		if (state.sabotage == null || state.sabotage != sabotage_target(encounter.base)) { return 'Headquarters or production target changed'; }
		if (state.stage == 'compromised') { return game.validate_unit_disband(d.unit_id,state.owner,state.turn); }
		return;
	}
	if (state.stage == 'mission' || state.stage == 'extraction' || state.stage == 'download') {
		if (state.tech < 0) { return 'No research file available'; }
		const error = transfer.validate(grants(game,state)); if (#is_defined(error)) { return error; }
	}
	if (state.stage == 'acquisition') { return game.validate_unit_disband(d.unit_id,state.owner,state.turn); }
	if (state.stage == 'download') {
		const base = resolve_base(game,state.home_id);
		if (base == null || base.get_owner().id != state.owner || base.get_tile().is_locked()) { return 'Probe return base changed'; }
	}
};
const finish_turn = (game) => {
	#include('energy_income').enqueue(game);
	game.event('advance_turn', {turn_id: game.get_turn() + 1});
};
return {
	pending:pending, rival:rival, finish_turn:finish_turn, validate:validate,
	apply:(e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		const game = e.game; const d = e.data; const prior = pending(game);
		const receipt = {}; receipt.prior = prior;
		let next = prior == null ? null : #clone(prior);
		switch (d.action) {
			case 'begin': {
				const encounter = target(game,d.unit_id,d.base_id);
				next = proposal(game,encounter.unit,encounter.base,0); break;
			}
			case 'sabotage': { next.stage = 'scope'; break; }
			case 'scope': { next.stage = 'target'; break; }
			case 'target': { next.stage = 'security'; break; }
			case 'security': { next.stage = 'compromised'; break; }
			case 'compromised': {
				receipt.disband = game.retire_probe_team(d.unit_id, prior.owner, prior.turn); next = null; break;
			}
			case 'mission': {
				const key = 'probe_thefts_' + #to_string(prior.donor) + '_' + #to_string(prior.owner);
				receipt.key = key; receipt.old_count = game.get(key);
				game.set(key, #is_defined(receipt.old_count) ? receipt.old_count + 1 : 1);
				next.stage = 'extraction'; break;
			}
			case 'extraction': {
				const grant = grants(game,prior); receipt.transfer = transfer.apply(grant);
				next.stage = 'acquisition'; break;
			}
			case 'acquisition': {
				const base = resolve_base(game,prior.base_id);
				receipt.was_targeted = base.get('probe_research_targeted');
				receipt.disband = game.retire_probe_team(d.unit_id, prior.owner, prior.turn);
				base.set('probe_research_targeted', true); next.stage = 'loss'; break;
			}
			case 'download': {
				const grant = grants(game,prior); receipt.transfer = transfer.apply(grant);
				const unit = game.um.get_unit(prior.unit_id);
				try { receipt.retreat = unit.return_probe(prior.base_id, prior.home_id); }
				catch { : (err) => { grant.applied = receipt.transfer; transfer.rollback(grant); throw err; } }
				next = null; break;
			}
			case 'close': { next = null; break; }
			default: { throw Error('Unsupported probe operation'); }
		}
		game.set('probe_operation', next); receipt.expected = next;
		return receipt;
	},
	rollback:(e) => {
		const r = e.applied; const game = e.game;
		if (pending(game) != r.expected) { throw Error('Probe receipt is stale'); }
		if (#is_defined(r.transfer) && !game.is_research_receipt_current(r.transfer.forward)) { throw Error('Probe transfer is stale'); }
		if (#is_defined(r.retreat)) { game.um.get_unit(r.prior.unit_id).undo_probe_return(r.retreat); }
		if (#is_defined(r.transfer)) { const grant = grants(game,r.prior); grant.applied = r.transfer; transfer.rollback(grant); }
		if (#is_defined(r.disband)) {
			const base = resolve_base(game,r.prior.base_id);
			if (base == null) { throw Error('Target base no longer exists'); }
			game.rollback_unit_disband(r.disband);
			if (r.prior.stage == 'acquisition') {
				if (#is_defined(r.was_targeted)) { base.set('probe_research_targeted',r.was_targeted); } else { base.unset('probe_research_targeted'); }
			}
		}
		if (#is_defined(r.key)) {
			if (#is_defined(r.old_count)) { game.set(r.key,r.old_count); } else { game.unset(r.key); }
		}
		game.set('probe_operation',r.prior);
	},
};
