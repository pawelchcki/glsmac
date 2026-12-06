const behavior = #include('./_behavior');
behavior.scenario('directed research through live host turns', () => {
	const f = test.natural_startup_fixture(40, 80, 'flat-arid'); const game = f.game;
	#include('./_natural_startup_mechanics')(f);
	const research = #include('../default/game/research'); research.configure(game);
	f.initialize_isolated_player(faction, difficulty); game.get_settings().global.rules.set_blind_research(false);
	f.start_world();
	const absent = 0 - 1; const player = game.get_player();
	f.with_write(() => {
		for (let id = 0; id < 89; id++) { game.technologies.set(id, [absent, absent], id == starting ? 2 : 0, [0,0,0,0]); }
	});
	const profiles = {}; profiles[faction] = {cost: 100, free: 0};
	game.set('research_rules', {rate: 100, profiles: profiles}); game.set('technologies_initialized', true);
	game.event('set_research_target', {target_id: target}); f.process_events();
	let awards = 0; game.on('research_breakthrough', (e) => { test.assert(e.technology_id == target); awards++; });
	const sequence = [];
	const policy = #include('../default/game/research_policy');
	for (let turn = 1; turn <= 6; turn++) {
		test.assert(game.get_turn() == turn);
		const selection = game.get_research_state(player.id); const science = game.get_research_science(player.id);
		const state = {turn: turn + 0, goal_id: selection.target_id + 0, accumulated: science.accumulated + 0,
			per_turn: research.income(game, player.id), owned_ids: []};
		for (let id = 0; id < 88; id++) { if (game.technologies.has_tech(id, player.id + 1)) { state.owned_ids :+ (id + 0); } }
		if (compare_cost) { state.cost = policy.cost(game, player, target); }
		sequence :+ state;
		if (turn < 6) { game.event('complete_turn', {}); f.process_events(); }
	}
	for (let next_turn = 6; awards == 0 && next_turn < 26; next_turn++) {
		game.event('complete_turn', {}); f.process_events();
	}
	test.assert(awards == 1 && game.technologies.has_tech(target, player.id + 1));
	test.assert(game.get_research_state(player.id).target_id < 0 && game.get_research_science(player.id).accumulated > 0);
	test.assert(game.get_research_report(player.id).stage == 1 && game.has_pending_actions(player.id));
	const step = (from,to) => { game.event('advance_research_report',{technology_id:target,stage:from,destination:to}); f.process_events(); };
	step(1,2);
	const successor = game.technologies.choose_target(player.id + 1,1);
	if (successor >= 0) { game.event('set_research_target',{target_id:successor}); f.process_events(); }
	step(2,3); step(3,4); step(4,0);
	test.assert(game.get_research_report(player.id).stage == 0 && game.get_research_science(player.id).accumulated == 0);
	#print('DISCOVERY_STATE|' + #json_text_exact(sequence));
});

// Additional campaign invariant for a modified faction rule with two grants.
if (faction == 'HIVE') {
behavior.scenario('configured free grants advance the installed prerequisite chain',() => {
	const f = test.natural_startup_fixture(16,16,'flat-arid'); const g = f.game;
	#include('./_natural_startup_mechanics')(f); #include('../default/game/research').configure(g);
	f.initialize_isolated_player('UNIVERSITY','Citizen'); f.start_world();
	const none = 0-1; const disabled = 0-2;
	f.with_write(() => { for (let id=0; id<89; id++) {
		const prereqs = id == 3 ? [none,none] : (id == 32 ? [3,none] : [disabled,disabled]);
		g.technologies.set(id,prereqs,0,[0,0,0,0]);
	} });
	g.set('research_rules',{rate:100,profiles:{UNIVERSITY:{free:2,cost:100}}}); g.set('technologies_initialized',true);
	g.event('complete_turn',{}); f.process_events(); f.process_events();
	test.assert(g.technologies.has_tech(3,1) && g.technologies.has_tech(32,1));
	test.assert(g.get_research_state(0).target_id == none && g.get_research_counters(0).discoveries == 0);
});
}
