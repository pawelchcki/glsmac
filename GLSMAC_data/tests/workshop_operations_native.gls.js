const behavior = #include('./_behavior');
const queue_event = #include('../default/game/event/set_base_production_queue');

const reject = (fn) => {
	let rejected = false; try { fn(); } catch { : (err) => { rejected = true; } }
	test.assert(rejected);
};
const spawn = (f, id, player, base) => {
	return f.game.um.spawn_unit({def: id, owner: player, tile: base.get_tile(), morale: 3, health: 0.75});
};
const setup = (credits, second) => {
	const f = test.founding_fixture();
	f.enable_economy();
	const rival = f.game.get_player(0);
	f.with_write(() => {
		for (spec of [['ScoutPatrol', 1, 1, 1], ['LaserInfantry', 2, 1, 2], ['LaserSquad', 2, 2, 3]]) {
			const model = {kind: 'conventional', offense: spec[1], defense: spec[2], reactor: 1};
			f.game.um.define_unit(spec[0], {name: spec[0], morale: 'SYNTHETIC', type: 'static', movement_type: 'land',
				movement_per_turn: 1, combat: model, render: {type: 'sprite', file: 'synthetic.pcx', x: 0, y: 0, w: 1, h: 1, cx: 0, cy: 0}});
			const recipe = {type: 'unit', id: spec[0] + '', cost: spec[3] * 10, cost_rows: spec[3] + 0, population_cost: 0};
			f.owner.add_production_choice(spec[0], recipe);
			rival.add_production_choice(spec[0], recipe);
		}
		f.owner.change_energy(credits, 0, 1);
		f.foreign = f.game.bm.spawn_base(rival, f.tile_at(2, 0), {name: 'Rival City', facilities: []});
		f.foreign.select_production('LaserInfantry');
		f.enemy = spawn(f, 'LaserInfantry', rival, f.foreign);
		f.foreign.set_production_queue(rival.id, 1, [], ['LaserInfantry']);
		f.base.select_production('LaserInfantry');
		f.base.set_production_queue(f.owner.id, 1, [], ['LaserInfantry', 'ScoutPatrol', 'LaserInfantry']);
		f.first = spawn(f, 'LaserInfantry', f.owner, f.base);
		if (second) {
			f.second = f.game.bm.spawn_base(f.owner, f.tile_at(0, 2), {name: 'Second City', facilities: []});
			f.second.select_production('LaserInfantry');
			f.second.set_production_queue(f.owner.id, 1, [], ['ScoutPatrol', 'LaserInfantry', 'LaserSquad']);
			f.other = spawn(f, 'LaserInfantry', f.owner, f.second);
		}
	});
	return f;
};
const quote = (f, to, unit) => { return f.game.workshop_quote(f.owner.id, 1, 'LaserInfantry', to, unit); };
const apply = (f, to, unit, cost, credits) => {
	let token = 0;
	f.with_write(() => { token = f.game.workshop_apply(f.owner.id, 1, 'LaserInfantry', to, unit, cost, credits); });
	return token;
};
const undo = (f, token) => { f.with_write(() => { f.game.workshop_undo(token); }); };
const check_rival = (f) => {
	test.assert(f.game.um.has_unit(f.enemy.id) && f.enemy.get_def().id == 'LaserInfantry');
	test.assert(f.foreign.get_production().choice_id == 'LaserInfantry' && f.foreign.get_production_queue() == ['LaserInfantry']);
	test.assert(f.foreign.get_owner().get_energy_state().credits == 0);
};

behavior.scenario('Workshop converts all active and waiting orders at two friendly cities and charges only built units', () => {
	const f = setup(115, true);
	const before = f.snapshot();
	test.assert(quote(f, 'LaserSquad', 0) == {error: '', active: 2, in_production: 5, cost: 80, credits: 115});
	const token = apply(f, 'LaserSquad', 0, 80, 115);
	test.assert(f.owner.get_energy_state().credits == 35 && f.first.get_def().id == 'LaserSquad' && f.other.get_def().id == 'LaserSquad');
	test.assert(f.first.health == 0.75 && f.first.morale == 3 && f.first.movement == 1.0 && !f.first.moved_this_turn);
	test.assert(f.base.get_production().choice_id == 'LaserSquad' && f.second.get_production().choice_id == 'LaserSquad');
	test.assert(f.base.get_production_queue() == ['LaserSquad', 'ScoutPatrol', 'LaserSquad']);
	test.assert(f.second.get_production_queue() == ['ScoutPatrol', 'LaserSquad', 'LaserSquad']);
	check_rival(f); undo(f, token); test.assert(f.snapshot() == before);
});

behavior.scenario('Workshop Retire frees both built units, reassigns active projects, and compacts matching waiting rows', () => {
	const f = setup(115, true); const before = f.snapshot(); const first = f.first.id + 0; const second = f.other.id + 0;
	const token = apply(f, '', 0, 0, 115);
	test.assert(!f.game.um.has_unit(first) && !f.game.um.has_unit(second) && f.owner.get_energy_state().credits == 115);
	test.assert(f.base.get_production().choice_id == 'STOCKPILE_ENERGY' && f.second.get_production().choice_id == 'STOCKPILE_ENERGY');
	test.assert(f.base.get_production_queue() == ['ScoutPatrol'] && f.second.get_production_queue() == ['ScoutPatrol', 'LaserSquad']);
	check_rival(f); undo(f, token); test.assert(f.snapshot() == before);
});

behavior.scenario('individual upgrade spends movement at home without changing another unit, project or queued order', () => {
	const f = setup(114, true); const before = f.snapshot(); const city = f.base.get_production();
	test.assert(quote(f, 'LaserSquad', f.first.id).cost == 40);
	const token = apply(f, 'LaserSquad', f.first.id, 40, 114);
	test.assert(f.first.get_def().id == 'LaserSquad' && f.first.movement == 0.0 && f.first.moved_this_turn);
	test.assert(f.owner.get_energy_state().credits == 74 && f.other.get_def().id == 'LaserInfantry' && f.base.get_production() == city);
	check_rival(f); undo(f, token); test.assert(f.snapshot() == before);
});

behavior.scenario('a shortfall, stale quote, or duplicate acceptance leaves the entire world intact', () => {
	const f = setup(14, false); const before = f.snapshot();
	for (unit of [0, f.first.id]) {
		const q = quote(f, 'LaserSquad', unit); test.assert(q.cost == 40 && q.credits == 14 && q.error == '');
		reject(() => { apply(f, 'LaserSquad', unit, q.cost, q.credits); });
	}
	test.assert(f.snapshot() == before);
	f.with_write(() => { f.owner.change_energy(100, 14, 1); });
	reject(() => { apply(f, 'LaserSquad', 0, 40, 14); });
	const token = apply(f, 'LaserSquad', 0, 40, 114); const after = f.snapshot();
	reject(() => { apply(f, 'LaserSquad', 0, 40, 114); });
	test.assert(f.snapshot() == after); undo(f, token);
});

behavior.scenario('Classic Scout bulk price doubles the 30-credit individual quote and the intrinsic offer survives', () => {
	const f = setup(100, false);
	f.with_write(() => {
		f.scout = spawn(f, 'ScoutPatrol', f.owner, f.base); spawn(f, 'ScoutPatrol', f.owner, f.base);
		f.base.select_production('ScoutPatrol');
	});
	test.assert(f.game.workshop_quote(f.owner.id, 1, 'ScoutPatrol', 'LaserInfantry', f.scout.id).cost == 30);
	const q = f.game.workshop_quote(f.owner.id, 1, 'ScoutPatrol', 'LaserInfantry', 0);
	test.assert(q.cost == 60 && q.active == 2);
	f.with_write(() => { f.game.workshop_apply(f.owner.id, 1, 'ScoutPatrol', 'LaserInfantry', 0, q.cost, q.credits); });
	test.assert(f.owner.get_energy_state().credits == 40 && f.base.get_production().choice_id == 'LaserInfantry');
	let available = false; for (choice of f.owner.get_production_choices()) { if (choice.id == 'ScoutPatrol') { available = true; } }
	test.assert(available); check_rival(f);
});

behavior.scenario('waiting orders support owner-bound queue commits and undo and reject stale edits', () => {
	const f = setup(14, false); const before = f.snapshot();
	const e = {caller: f.owner.id, data: {turn_id: 1, previous: f.base.get_production_queue(), queue: ['ScoutPatrol', 'LaserSquad']}};
	e.game = f.game; e.data.base = f.base;
	test.assert(!#is_defined(queue_event.validate(e)));
	f.with_write(() => { e.applied = queue_event.apply(e); });
	test.assert(f.base.get_production_queue() == e.data.queue && #is_defined(queue_event.validate(e)));
	f.with_write(() => { queue_event.rollback(e); }); test.assert(f.snapshot() == before);
	e.caller = 0; test.assert(#is_defined(queue_event.validate(e)));
});

behavior.scenario('accepted Workshop Apply creates a producible Laser Infantry and bulk Upgrade removes its catalog and production recipe', () => {
	const service = #include('../default/game/workshop');
	const f = test.founding_fixture(); const game = f.game; const owner = f.owner;
	const definitions = #include('./_technology_rules_fixture').parse();
	const industry = definitions[2]; industry.token = 'Indust';
	game.set('technology_rules', definitions); game.set('technologies_initialized', true);
	f.apply_faction_starting_technologies(['Physic', 'Indust']);
	f.add_worker(0);
	f.with_write(() => {
		const morale = []; for (let i = 0; i < 7; i++) { morale :+ {name: 'Level ' + #to_string(i)}; }
		game.um.define_moraleset('STANDARD', morale);
		game.technologies.replace(#include('../default/game/technology_rules').plan(definitions, game.get_players()));
		owner.change_energy(114, 0, 1);
	});
	const results = [];
	for (name of ['workshop_design', 'workshop_operation']) { game.register_event(name, #include('../default/game/event/' + name)); }
	game.on('event_result', (e) => { results :+ (e.success == true); });
	const state = service.state(game, owner); const technologies = service.technologies(game, owner);
	const draft = service.policy(game, 'open', {state: state, technologies: technologies});
	const laser = service.policy(game, 'change', {state: state, draft: draft, technologies: technologies, field: 'weapon', value: 1});
	game.event('workshop_design', {action: 'apply', expected: state, draft: laser}); f.process_events();
	test.assert(results == [true] && service.find(owner.get_workshop(), laser.slot).name == 'Laser Infantry');
	const source = service.choice(laser.slot); let target = '';
	for (d of owner.get_workshop().designs) { if (d.name == 'Laser Squad') { target = service.choice(d.slot); } }
	test.assert(target != '' && source != target);
	f.with_write(() => { f.base.select_production(source); });
	f.set_turn(2); let id = 0;
	f.with_write(() => {
		const product = f.base.process_production(2, 2 * owner.get_mineral_row_cost()); id = product.unit_id + 0;
		f.base.set_production_queue(owner.id, 2, [], [source, target, source]);
	});
	const unit = game.um.get_unit(id); test.assert(unit.get_def().name == 'Laser Infantry' && unit.get_home_base_id() == f.base.id);
	const q = game.workshop_quote(owner.id, 2, source, target, 0);
	test.assert(q.error == '' && q.cost == 40 && q.active == 1 && q.in_production == 3);
	game.event('workshop_operation', {turn_id: 2, source: source, target: target, unit_id: 0, credits: q.credits, cost: q.cost}); f.process_events();
	test.assert(results == [true,true] && unit.get_def().name == 'Laser Squad' && unit.get_home_base_id() == f.base.id);
	test.assert(owner.get_energy_state().credits == 74 && f.base.get_production().choice_id == target && f.base.get_production_queue() == [target,target,target]);
	test.assert(service.find(owner.get_workshop(), laser.slot) == null);
	for (choice of owner.get_production_choices()) { test.assert(choice.id != source); }
});

behavior.scenario('a local save file restores the retired Laser design and previous Scout order for a seven-faction game', () => {
	const service = #include('../default/game/workshop');
	const f = test.natural_startup_fixture(40, 80, 'flat-arid');
	const sources = #include('./_startup_faction_sources_fixture')({profile: 'gaian-physics'});
	#include('./_natural_startup_mechanics')(f, sources);
	const human = f.initialize_single_player('GAIANS'); f.start_world();
	const game = f.game; const definitions = #include('./_technology_rules_fixture').parse();
	game.set('technology_rules', definitions); game.set('technologies_initialized', true);
	f.with_write(() => { game.technologies.replace(#include('../default/game/technology_rules').plan(definitions, game.get_players())); });
	const state = service.state(game, human); const technologies = service.technologies(game, human);
	const draft = service.policy(game, 'open', {state: state, technologies: technologies});
	game.event('workshop_design', {action: 'apply', expected: state, draft: draft}); f.process_events();
	const catalog = #clone(human.get_workshop()); const original = service.find(catalog, draft.slot);
	test.assert(original != null && original.name == 'Laser Squad' && !original.prototyped && original.rows == 2);
	let city = null; for (base of game.bm.get_bases()) { if (base.get_owner().id == human.id) { city = base; } }
	let scout = null; for (unit of city.get_tile().get_units()) { if (unit.get_def().id == 'ScoutPatrol') { scout = unit; } }
	test.assert(scout != null && scout.get_order() == 'NO_ORDERS');
	const scout_id = scout.id + 0; const city_id = city.id + 0; const project = city.get_production();
	const preview = service.policy(game, 'preview', {state: catalog, draft: original});
	const completed = []; for (player of game.get_players()) { completed :+ (game.is_turn_complete(player.id) == true); }
	const before = f.audit_snapshot();
	test.assert(!game.has_save('LASER'));
	const saved = game.save_game('LASER');
	test.assert(saved == 'LASER.SAV' && game.has_save(saved));
	reject(() => { game.save_game('../outside'); });
	reject(() => { game.save_game('invalid.txt'); });
	game.event('workshop_design', {action: 'retire', slot: draft.slot + 0, expected: catalog}); f.process_events();
	game.event('unit_hold', {unit_id: scout_id}); f.process_events();
	const held = f.audit_snapshot();
	test.assert(service.find(human.get_workshop(), draft.slot) == null && scout.get_order() == 'HOLD' && before != held);
	reject(() => { game.save_game(saved); });
	const selected = game.inspect_save(saved);
	test.assert(selected == {filename: 'LASER.SAV', difficulty: 'Citizen', turn: 1, year: 2101});
	test.assert(f.audit_snapshot() == held && scout.get_order() == 'HOLD');
	const reopened = game.inspect_save(saved);
	test.assert(reopened == selected && f.audit_snapshot() == held);
	f.load_playable_world(reopened.filename);
	const loaded = f.game;
	test.assert(f.audit_snapshot() == before && loaded.get_turn() == 1 && f.get_player_difficulty() == 'Citizen');
	test.assert(f.has_offline_single_player_roster() && #sizeof(loaded.get_players()) == 7 && #sizeof(loaded.bm.get_bases()) == 7);
	const restored_city = loaded.um.get_unit(scout_id).get_tile().get_base();
	test.assert(loaded.um.get_unit(scout_id).get_order() == 'NO_ORDERS' && restored_city.id == city_id && restored_city.get_production() == project);
	const restored = loaded.get_player().get_workshop();
	test.assert(restored == catalog && service.find(restored, draft.slot) == original);
	test.assert(service.policy(loaded, 'preview', {state: restored, draft: service.find(restored, draft.slot)}) == preview);
	for (player of loaded.get_players()) { test.assert(loaded.is_turn_complete(player.id) == completed[player.id]); }
	let found = false;
	for (offer of loaded.get_player().get_production_choices()) { if (offer.id == service.choice(draft.slot)) { found = true; } }
	test.assert(found);
});
