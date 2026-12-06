const behavior = #include('./_behavior');
const service = #include('../default/game/workshop');
const command = #include('../default/game/event/workshop_design');
const build = #include('../default/game/event/process_base_production');

const setup_with_rules = (rules) => {
	const f = test.founding_fixture();
	if (rules != null) { f.game.set('workshop_rules', rules); }
	f.enable_economy(); f.set_turn(1);
	const defs = #include('./_technology_rules_fixture').parse();
	f.game.set('technology_rules', defs); f.game.set('technologies_initialized', true);
	f.apply_faction_starting_technologies(['Physic']);
	f.with_write(() => {
		f.game.technologies.replace(#include('../default/game/technology_rules').plan(defs, f.game.get_players()));
		const morale = []; for (let i = 0; i < 7; i++) { morale :+ {name: 'Level ' + #to_string(i)}; }
		f.game.um.define_moraleset('STANDARD', morale);
	});
	f.add_worker(0);
	f.current = () => { return service.state(f.game, f.owner); };
	f.action = (action, data) => {
		const e = {caller: f.owner.id + 0}; e.game = f.game;
		e.data = data + {action: action, expected: f.current()};
		const reason = command.validate(e); test.assert(!#is_defined(reason), #is_defined(reason) ? reason : '');
		f.with_write(() => { e.applied = command.apply(e); });
		return e;
	};
	const draft = service.policy(f.game, 'open', {state: f.current(), technologies: ['Physic']});
	f.slot = draft.slot + 0; f.project = service.choice(f.slot);
	f.commit = f.action('apply', {draft: draft});
	return f;
};

const setup = () => { return setup_with_rules(null); };

behavior.scenario('Workshop QuickJS policy executes through the WASM bridge', () => {
	test.assert(#js_call('tests/workshop','run',null));
});

behavior.scenario('committed Laser recipe and faction catalog survive the native Player codec and retire rollback', () => {
	const f = setup(); const initial = f.current(); const laser = service.find(initial, f.slot);
	test.assert(laser.name == 'Laser Squad' && laser.weapon == 1 && laser.rows == 2 && !laser.prototyped);
	const production = f.owner.get_production_choices();
	let cost = 0; for (offer of production) { if (offer.id == f.project) { cost = offer.cost + 0; } }
	test.assert(cost == f.owner.get_mineral_row_cost() * 2);
	const archived = f.player_roundtrip();
	test.assert(archived == initial);
	const retired = f.action('retire', {slot: f.slot});
	test.assert(service.find(f.current(), f.slot) == null && f.game.get_player(0).get_workshop() == null);
	f.with_write(() => { command.rollback(retired); });
	test.assert(f.current() == initial && f.owner.get_production_choices() == production);
});

behavior.scenario('first Laser production links unit and home, promotes prototype faction-wide and preserves repeat project', () => {
	const f = setup(); const before = f.current(); const cost = f.owner.get_mineral_row_cost() * 2;
	f.with_write(() => { f.base.select_production(f.project); });
	const e = {caller: 0, data: {turn_id: 2, minerals: cost - 1}}; e.game = f.game; e.data.base = f.base;
	f.set_turn(2); f.with_write(() => { build.apply(e); });
	test.assert(f.base.get_production().minerals == cost - 1 && f.current() == before);
	f.set_turn(3); e.data.turn_id = 3; e.data.minerals = 1;
	f.with_write(() => { e.applied = build.apply(e); });
	const unit = f.game.um.get_unit(e.applied.unit_id);
	test.assert(e.applied.first_prototype && unit.morale == 2 && unit.get_home_base_id() == f.base.id);
	test.assert(unit.get_def().name == 'Laser Squad' && unit.get_def().combat.offense == 2);
	test.assert(f.base.get_production().choice_id == f.project && f.base.get_production().minerals == 0);
	test.assert(service.find(f.current(), f.slot).prototyped && f.player_roundtrip() == f.current());
	f.with_write(() => { build.rollback(e); });
	test.assert(f.current() == before && f.base.get_production().minerals == cost - 1);
});

behavior.scenario('obsolete active design is absent from new orders while the city retains its project', () => {
	const f = setup();
	f.with_write(() => { f.base.select_production(f.project); });
	f.action('obsolete', {slot: f.slot});
	for (offer of f.owner.get_production_choices()) { test.assert(offer.id != f.project); }
	test.assert(f.base.get_production().choice_id == f.project && service.find(f.current(), f.slot).obsolete);
	f.action('obsolete', {slot: f.slot});
	let found = false;
	for (offer of f.owner.get_production_choices()) { if (offer.id == f.project) { found = true; } }
	test.assert(found);
});

behavior.scenario('paying the recreated unit full hurry price funds the project without creating the unit until turn processing', () => {
	const f = setup(); const handler = #include('../default/game/event/workshop_hurry');
	f.with_write(() => {
		f.owner.change_energy(115, 0, 1); f.base.select_production(f.project);
		const accumulated = f.base.get_production(); accumulated.minerals = f.owner.get_mineral_row_cost() * 2 - 15;
		f.base.restore_production(accumulated, '');
	});
	const quote = f.base.workshop_hurry_quote();
	test.assert(quote.cost == 82 && quote.minerals == 15 && quote.credits == 115);
	const event = {caller: f.owner.id + 0, data: {turn_id: 1, expected: quote}};
	event.game = f.game; event.data.base = f.base;
	f.with_write(() => { event.applied = handler.apply(event); });
	test.assert(f.owner.get_energy_state().credits == 33 && f.base.workshop_hurry_quote() == null);
	test.assert(f.base.get_tile().get_units() == [] && f.base.get_production().choice_id == f.project);
	f.with_write(() => { handler.rollback(event); });
	test.assert(f.base.workshop_hurry_quote() == quote);
});

behavior.scenario('Workshop reopen returns a built obsolete current project to service', () => {
	const f = setup();
	f.with_write(() => { f.base.select_production(f.project); });
	f.action('obsolete', {slot: f.slot}); f.action('reopen', {});
	test.assert(service.find(f.current(), f.slot).obsolete);
	f.action('obsolete', {slot: f.slot});
	const cost = f.owner.get_mineral_row_cost() * 2; f.set_turn(2);
	f.with_write(() => { f.base.process_production(2, cost); });
	f.action('obsolete', {slot: f.slot}); const reopened = f.action('reopen', {});
	test.assert(!service.find(f.current(), f.slot).obsolete);
	f.with_write(() => { command.rollback(reopened); });
	test.assert(service.find(f.current(), f.slot).obsolete);
});

behavior.scenario('a Fusion defender has twice the conventional hit point pool at equal damage rolls', () => {
	const resolve = #include('../default/game/event/attack_unit').resolve;
	const combatant = (power, reactor) => {
		const def = {combat: {kind: 'conventional', offense: power, defense: power, reactor: reactor}};
		return {health: 1.0, morale: 1, get_def: () => { return def; }};
	};
	const game = {random: {get_float: (low, high) => { if (low > 0.0) { return 0.25; } return high; }}};
	const hits = (reactor) => {
		const result = resolve({game: game, data: {attacker: combatant(3, 1), defender: combatant(1, reactor)}});
		test.assert(result.defender_dead && !result.attacker_dead);
		return result.sequence;
	};
	const fission = hits(1); const fusion = hits(2);
	test.assert(#sizeof(fission) == 4 && #sizeof(fusion) == 8);
	test.assert(fission[0][1] == 0.25 && fusion[0][1] == 0.125);
});

behavior.scenario('renaming a built design updates its live unit and production name and supports undo', () => {
	const f = setup(); f.with_write(() => { f.base.select_production(f.project); });
	f.set_turn(2); let id = 0;
	f.with_write(() => { id = f.base.process_production(2, f.owner.get_mineral_row_cost() * 2).unit_id; });
	const unit = f.game.get_um().get_unit(id);
	const draft = service.policy(f.game, 'select', {state: f.current(), slot: f.slot});
	const renamed = service.policy(f.game, 'rename', {draft: draft, name: 'Ridge Guard'});
	const e = f.action('apply', {draft: renamed});
	test.assert(unit.get_def().name == 'Ridge Guard' && unit.get_home_base_id() == f.base.id);
	let label = ''; for (offer of f.base.get_production_choices(true)) { if (offer.id == f.project) { label = offer.name + ''; } }
	test.assert(label == 'Ridge Guard' && service.find(f.player_roundtrip(), f.slot).name == label);
	f.with_write(() => { command.rollback(e); });
	test.assert(unit.get_def().name == 'Laser Squad');
});

behavior.scenario('Workshop authors, builds and transfers a Fusion design with installed psi equipment', () => {
	const document = test.parse_smac_text(#include('./_startup_unit_rules_fixture').source, 'rules');
	const rules = {chassis: document.rows('CHASSIS'), armor: document.rows('DEFENSES'),
		weapon: document.rows('WEAPONS'), reactor: document.rows('REACTORS')};
	rules.weapon :+ ['Synthetic Psi Emitter', 'Psi', '-1', '0', '6', '-1', 'Physic'];
	rules.armor :+ ['Synthetic Psi Shield', 'Psi', '-1', '0', '3', 'Physic'];
	rules.reactor :+ ['Synthetic Fusion', 'Fusion', '2', 'Physic'];
	const f = setup_with_rules(rules);
	const args = {state: f.current(), technologies: ['Physic']};
	args.draft = service.policy(f.game, 'open', args);
	for (pick of [['weapon', 3], ['armor', 1], ['reactor', 2]]) {
		args.field = pick[0]; args.value = pick[1];
		args.draft = service.policy(f.game, 'change', args);
	}
	f.action('apply', {draft: args.draft});
	const design = service.find(f.current(), args.draft.slot);
	test.assert(design != null && design.weapon == 3 && design.armor == 1 && design.reactor == 2);
	f.with_write(() => { f.base.select_production(service.choice(design.slot)); });
	f.set_turn(2); let id = 0;
	f.with_write(() => { id = f.base.process_production(2, f.owner.get_mineral_row_cost() * design.rows).unit_id; });
	const unit = f.game.get_um().get_unit(id); const def = unit.get_def();
	test.assert(def.combat == {kind: 'mixed', offense: (0 - 1), defense: (0 - 1), reactor: 2});
	const codec = f.unit_definition_codec_probe(def.id);
	test.assert(codec.roundtrip && codec.invalid_rejected && codec.legacy_default);
});

behavior.scenario('the attacking weapon and defending armor determine psi combat and reactor damage scaling', () => {
	const resolve = #include('../default/game/event/attack_unit').resolve;
	const combatant = (offense, defense) => {
		const def = {combat: {kind: 'mixed', offense: offense, defense: defense, reactor: 2}};
		return {health: 1.0, morale: 1, is_land: true, get_def: () => { return def; }};
	};
	const game = {random: {get_float: (low, high) => { if (low > 0.0) { return 0.25; } return high; }}};
	const psi_gun = combatant((0 - 1), 1); const psi_shield = combatant(3, (0 - 1));
	const first_hit = (a, d) => { const fight = resolve({game: game, data: {attacker: a, defender: d}}); return fight.sequence[0][1]; };
	// The same pair fights conventionally when the signed components are idle.
	test.assert(first_hit(psi_shield, psi_gun) == 0.125);
	test.assert(first_hit(psi_gun, psi_gun) == 0.25);
	test.assert(first_hit(psi_shield, psi_shield) == 0.25);
	test.assert(first_hit(psi_gun, psi_shield) == 0.25);
});

behavior.scenario('normal difficulty charges the first prototype across cities and Skunkworks waives its surcharge locally', () => {
	const f = test.natural_startup_fixture(40, 80, 'flat-arid'); const game = f.game;
	const sources = #include('./_startup_faction_sources_fixture')({profile: 'gaian-physics'});
	#include('./_natural_startup_mechanics')(f, sources);
	f.initialize_isolated_player('GAIANS', 'Librarian'); f.start_world();
	const owner = game.get_player(); const cities = game.bm.get_bases(); const city = cities[0];
	const definitions = #include('./_technology_rules_fixture').parse();
	game.set('technology_rules', definitions);
	const declared = test.parse_smac_text('#FACILITIES\nCommand Center,4,0,Token4\nSkunkworks,6,0,Physic\n#END\n', 'rules');
	#include('../default/game/facilities').workshop(game, declared); f.process_events();
	game.event('initialize_technologies', {rows: #include('../default/game/technology_rules').plan(definitions, game.get_players())}); f.process_events();
	f.with_write(() => { service.initialize(game, owner); });
	let unlocked = false; let unavailable = true;
	for (facility of owner.get_production_choices()) {
		if (facility.id == 'SKUNKWORKS') { unlocked = true; }
		if (facility.id == 'COMMAND_CENTER') { unavailable = false; }
	}
	test.assert(unlocked && unavailable);
	const state = service.state(game, owner); const technologies = service.technologies(game, owner);
	const draft = service.policy(game, 'open', {state: state, technologies: technologies});
	game.event('workshop_design', {action: 'apply', expected: state, draft: draft}); f.process_events();
	const project = service.choice(draft.slot); const normal = owner.get_mineral_row_cost() * 2;
	let second = null;
	f.with_write(() => { second = game.bm.spawn_base(owner, city.get_tile().get_E(), {name: 'Prototype Works', facilities: ['SKUNKWORKS']}); });
	const cost = (base) => {
		for (offer of base.get_production_choices(true)) { if (offer.id == project) { return offer.cost + 0; } }
		return 0;
	};
	test.assert(cost(second) == normal && cost(city) == normal + normal / 2);
	f.with_write(() => {
		city.select_production(project);
		const stored = city.get_production(); stored.minerals = normal + normal / 2 - 1; city.restore_production(stored, '');
	});
	const notices = []; game.on('workshop_built', (e) => { notices :+ (e.first_prototype == true); });
	game.event('complete_turn', {}); f.process_events();
	test.assert(service.find(owner.get_workshop(), draft.slot).prototyped && notices == [true]);
	test.assert(cost(city) == normal && cost(second) == normal);
});
