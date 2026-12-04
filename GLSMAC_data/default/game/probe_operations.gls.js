// One offline Operations Director interaction can be pending at a time.
// The donor retains its inventory. The grant occurs only at acknowledgement.
const defense = #include('probe_defense');
const subversion = #include('probe_subversion');
const transfer = #include('event/transfer_research');
const offline = #include('computer_production').offline;
const resolve_base = #include('base_starvation').resolve;
const pending = (game) => {
	if (#typeof(game.get) != 'Callable') { return null; }
	const state = game.get('probe_operation');
	return #typeof(state) == 'Object' ? state : null;
};
const tech = (game, actor, donor) => {
	// Recordings expose one eligible file. Use the first eligible catalog
	// entry when a mod or later game presents several.
	for (let id = 0; id < 88; id++) {
		if (game.technologies.has_tech(id,donor + 1) && !game.technologies.has_tech(id,actor + 1)) { return id; }
	}
	return (0 - 1);
};
const target = (game, id, base_id) => {
	if (!game.um.has_unit(id)) { return null; }
	const unit = game.um.get_unit(id);
	if (unit.def != 'ProbeTeam' || unit.health <= 0.0 || unit.movement <= 0.0 || !unit.needs_orders()) { return null; }
	const base = resolve_base(game, base_id);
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
	const id = tech(game, unit.owner, donor); if (home != 0 && id < 0) { return null; }
	const facilities = [];
	const installed = base.get_facilities(true);
	for (key in installed) { if (key != 'HEADQUARTERS' && installed[key].project != true) { facilities :+ (key + ''); } }
	const sabotage = home == 0 ? sabotage_target(base) : null;
	let name = #to_string(id);
	if (#is_defined(game.get('technology_rules'))) {
		for (entry of game.get('technology_rules')) { if (entry.id == id) { name = entry.name + ''; } }
	}
	return {unit_id:unit.id + 0, owner:unit.owner + 0, base_id:base.id + 0, donor:donor + 0,
		turn:game.get_turn() + 0, tech:id, name:name, city:base.name + '', home_id:home,
		sabotage:sabotage, price:subversion.base_price(base), research:id >= 0, production:base.get_production().choice_id + '', facilities:facilities,
		headquarters:base.has_facility('HEADQUARTERS'), stage:home == 0 ? 'mission' : 'download'};
};
const protected_base = (game, base) => {
	if (subversion.protected_owner(game,base.get_owner().id)) { return true; }
	for (guard of base.get_tile().get_units()) {
		if (guard.def == 'ProbeTeam' && guard.owner == base.get_owner().id && guard.health > 0.0) { return true; }
	}
	return false;
};
const report = (stage) => { return stage == 'intelligence' || stage == 'drained' || stage == 'disrupted' || stage == 'rioting' || stage == 'assassinated'; };
const choices = (state) => { return #js_call('game/espionage','choices',state); };
const rival = (game) => {
	if (#typeof(game.get) != 'Callable' || game.get('probe_enabled') != true || !offline(game) || pending(game) != null) { return null; }
	const human = game.get_player();
	for (base of game.bm.get_bases()) {
		if (base.get_owner().id == human.id && !protected_base(game,base)) {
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
		#typeof(d.base_id) != 'Int' || d.base_id < 0 || #typeof(d.turn) != 'Int' || d.turn != game.get_turn() || d.turn < 1) { return 'Invalid probe operation'; }
	const state = pending(game);
	if (d.action == 'field') {
		if (state != null || game.is_turn_complete(e.caller) || d.base_id != 0 || #typeof(d.target_id) != 'Int' ||
			(subversion.field(game,d.unit_id,d.target_id) == null && defense.field(game,d.unit_id,d.target_id) == null)) { return 'Field subversion unavailable'; }
		return;
	}
	if (d.action == 'begin') {
		if (state != null || game.is_turn_complete(e.caller)) { return 'Operations Director is unavailable'; }
		const encounter = target(game,d.unit_id,d.base_id);
		if (encounter == null || encounter.unit.owner != e.caller || subversion.protected_owner(game,encounter.base.get_owner().id)) { return 'Probe operation unavailable at this base'; }
		return;
	}
	if (state == null || state.unit_id != d.unit_id || state.base_id != d.base_id || state.turn != d.turn) { return 'Stale probe report'; }
	if (d.action == 'close' && (state.stage == 'covert_result' || state.stage == 'loss' || state.stage == 'mission' || state.stage == 'scope' ||
		state.stage == 'target' || state.stage == 'defense' || state.stage == 'survived' || state.stage == 'duel_result' || state.stage == 'security' || state.stage == 'warning' || state.stage == 'field' || state.stage == 'control')) { return; }
	const options = choices(state);
	let allowed = #sizeof(options) == 0 && state.stage != 'loss' && d.action == state.stage;
	for (option of options) { if (option.action != '' && option.action == d.action) { allowed = true; } }
	if (!allowed) { return 'Stale probe acknowledgement'; }
	if (state.stage == 'defense') {
		if (defense.field(game,state.unit_id,state.target_id)!=state) { return 'Defending Probe Team changed'; } return;
	}
	if (state.stage == 'field') { return subversion.validate(game,state); }
	const encounter = target(game,d.unit_id,d.base_id);
	if (encounter == null || encounter.base.get_owner().id != state.donor || encounter.unit.owner != state.owner) { return 'Probe encounter changed'; }
	if (d.action == 'capture') { const error = subversion.validate(game,state); if (#is_defined(error)) { return error; } }
	if (protected_base(game,encounter.base)) { return 'Probe defenses changed'; }
	if (state.sabotage != null && (d.action == 'sabotage' || state.stage == 'scope' || state.stage == 'target' || state.stage == 'security' || state.stage == 'compromised') && state.sabotage != sabotage_target(encounter.base)) { return 'Headquarters or production target changed'; }
	if (d.action == 'mission' || state.stage == 'extraction' || state.stage == 'download') {
		const error = transfer.validate(grants(game,state)); if (#is_defined(error)) { return error; }
	}
	if (state.stage == 'acquisition' || state.stage == 'compromised' || report(state.stage)) { return game.validate_unit_disband(d.unit_id,state.owner,state.turn); }
	if (state.stage == 'download') {
		const base = resolve_base(game,state.home_id);
		if (base == null || base.get_owner().id != state.owner || base.get_tile().is_locked()) { return 'Probe return base changed'; }
	}
};
const finish_turn = (game) => {
	#include('computer_combat').next(game);
};
return {
	choices:choices, pending:pending, rival:rival, finish_turn:finish_turn, validate:validate,
	resolve:(e) => {
		const d=e.data; const game=e.game; const s=pending(game);
		if (d.action == 'covert') {
			return {captured:#js_call('game/espionage','covertCapture',{roll:game.random.get_int(0,99)})};
		}
		if (d.action=='duel') { return {won:defense.resolve(game,s)}; }
		if (report(d.action) || d.action=='acquisition') {
			const team=game.um.get_unit(d.unit_id); const owner=game.get_player(team.owner); const rating=owner.get_social_state().ratings[8];
			const survived=#js_call('game/espionage','evadesDetection',{morale:team.morale + 0,rating:rating + 0,roll:game.random.get_int(0,99)});
			return {survived:survived};
		}
	},
	apply:(e) => {
		const error = validate(e); if (#is_defined(error)) { throw Error(error); }
		const game = e.game; const d = e.data; const prior = pending(game);
		const receipt = {}; receipt.prior = prior;
		let next = prior == null ? null : #clone(prior);
		if ((report(d.action) || d.action=='acquisition') &&
			#is_defined(e.resolved) && e.resolved.survived==true && subversion.headquarters(game,prior.owner)>0) {
			const team=game.um.get_unit(d.unit_id); receipt.retreat=team.return_probe(prior.base_id,subversion.headquarters(game,prior.owner)); next.stage='survived';
		} else if (report(d.action)) {
			receipt.disband = game.retire_probe_team(d.unit_id,prior.owner,prior.turn); next.stage = 'loss';
		} else if (prior != null && prior.stage == 'target' && d.action != 'close' && d.action != 'production') {
			next.selected_target = (d.action + '')[9::]; next.stage = prior.sabotage != null ? 'security' : 'warning';
		} else { switch (d.action) {
			case 'field': { next = defense.field(game,d.unit_id,d.target_id); if (next==null) { next=subversion.field(game,d.unit_id,d.target_id); } break; }
			case 'duel': { receipt.contest=defense.apply(game,prior,e.resolved.won); next.stage='duel_result'; next.won=e.resolved.won; break; }
			case 'mind': { next.stage = 'control'; break; }
			case 'riot': {
				receipt.riot = game.probe_disrupt_city(d.unit_id,d.base_id,'riot'); next.stage = 'rioting'; break;
			}
			case 'assassinate': {
				receipt.science = game.probe_disrupt_city(d.unit_id,d.base_id,'assassinate'); next.stage = 'assassinated'; break;
			}
			case 'covert': {
				const actor = game.get_player(prior.owner);
				const team = game.um.get_unit(d.unit_id);
				receipt.payment = actor.change_energy(0 - prior.price,actor.get_energy_state().credits,prior.turn);
				try {
					if (e.resolved.captured) { receipt.covert = team.subvert(prior.target_id,0,subversion.home(game,prior.owner),true); }
					receipt.disband = game.retire_probe_team(d.unit_id,prior.owner,prior.turn);
				} catch { : (err) => {
					if (#is_defined(receipt.covert)) { team.undo_subversion(receipt.covert,prior.target_id); }
					actor.rollback_energy(receipt.payment); throw Error(err.reason);
				} }
				next.captured = e.resolved.captured; next.stage = 'covert_result'; break;
			}
			case 'capture': { subversion.apply(game,prior,receipt); next = null; break; }
			case 'begin': {
				const encounter = target(game,d.unit_id,d.base_id);
				const guard=defense.guard(encounter.base.get_tile(),encounter.base.get_owner().id);
				next = guard==null ? proposal(game,encounter.unit,encounter.base,0) : defense.field(game,d.unit_id,guard.id); break;
			}
			case 'infiltrate': {
				const before = game.get_relationship(prior.owner,prior.donor);
				const after = (before / 4096) % 2 == 0 ? before + 4096 : before;
				game.set_relationship(prior.owner,prior.donor,before,after);
				receipt.relation = {before:before, after:after};
				next.stage = 'intelligence'; break;
			}
			case 'drain': {
				const donor = game.get_player(prior.donor); const actor = game.get_player(prior.owner);
				const balance = donor.get_energy_state().credits;
				const amount = #js_call('game/espionage','drain',{reserves:balance});
				if (amount > 0) {
					receipt.debit = donor.change_energy(0 - amount,balance,prior.turn);
					try { receipt.credit = actor.change_energy(amount,actor.get_energy_state().credits,prior.turn); }
					catch { : (err) => { donor.rollback_energy(receipt.debit); throw Error(err.reason); } }
				}
				next.amount = amount; next.stage = 'drained'; break;
			}
			case 'sabotage': { next.stage = 'scope'; break; }
			case 'specific': { next.stage = 'target'; break; }
			case 'widespread': {
				next.selected_target = #sizeof(prior.facilities) > 0 ? prior.facilities[0] + '' : 'production';
				next.stage = prior.sabotage != null ? 'security' : 'warning'; break;
			}
			case 'production': { next.selected_target = 'production'; next.stage = prior.sabotage != null ? 'security' : 'warning'; break; }
			case 'proceed': {
				const base = resolve_base(game,prior.base_id);
				if (base.has_facility('HEADQUARTERS')) { next.stage = 'compromised'; }
				else {
					receipt.sabotage = game.probe_sabotage(prior.unit_id, prior.base_id, prior.selected_target, prior.production);
					next.stage = 'disrupted';
				}
				break;
			}
			case 'compromised': {
				receipt.disband = game.retire_probe_team(d.unit_id,prior.owner,prior.turn); next = null; break;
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
		} }
		game.set('probe_operation', next); receipt.expected = next;
		return receipt;
	},
	rollback:(e) => {
		const r = e.applied; const game = e.game;
		if (pending(game) != r.expected) { throw Error('Probe receipt is stale'); }
		if (#is_defined(r.transfer) && !game.is_research_receipt_current(r.transfer.forward)) { throw Error('Probe transfer is stale'); }
		if (#is_defined(r.retreat)) { game.um.get_unit(r.prior.unit_id).undo_probe_return(r.retreat); }
		if (#is_defined(r.transfer)) { const grant = grants(game,r.prior); grant.applied = r.transfer; transfer.rollback(grant); }
		if (#is_defined(r.contest)) { defense.undo(game,r.contest); }
		if (#is_defined(r.capture)) { subversion.undo(game,r.prior,r); }
		if (#is_defined(r.science)) { game.rollback_research(r.science); }
		if (#is_defined(r.riot)) { game.undo_probe_riot(r.prior.base_id,r.prior.turn,r.riot); }
		if (#is_defined(r.sabotage)) { game.undo_probe_sabotage(r.prior.unit_id,r.prior.base_id,r.prior.selected_target,r.prior.production,r.sabotage); }
		if (#is_defined(r.relation)) { game.set_relationship(r.prior.owner,r.prior.donor,r.relation.after,r.relation.before); }
		if (#is_defined(r.debit)) {
			const donor = game.get_player(r.prior.donor); const actor = game.get_player(r.prior.owner);
			actor.validate_energy_rollback(r.credit); donor.validate_energy_rollback(r.debit);
			actor.rollback_energy(r.credit); donor.rollback_energy(r.debit);
		}
		if (#is_defined(r.disband)) {
			const base = resolve_base(game,r.prior.base_id);
			if (r.prior.base_id != 0 && base == null) { throw Error('Target base no longer exists'); }
			game.rollback_unit_disband(r.disband);
			if (r.prior.stage == 'acquisition') {
				if (#is_defined(r.was_targeted)) { base.set('probe_research_targeted',r.was_targeted); } else { base.unset('probe_research_targeted'); }
			}
		}
		if (r.prior != null && r.prior.stage == 'field' && #is_defined(r.payment) && !#is_defined(r.capture)) {
			if (#is_defined(r.covert)) { game.um.get_unit(r.prior.unit_id).undo_subversion(r.covert,r.prior.target_id); }
			game.get_player(r.prior.owner).rollback_energy(r.payment);
		}
		if (#is_defined(r.key)) {
			if (#is_defined(r.old_count)) { game.set(r.key,r.old_count); } else { game.unset(r.key); }
		}
		game.set('probe_operation',r.prior);
	},
};
