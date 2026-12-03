const behavior = #include('./_behavior');
const research = #include('../default/game/research');
const tech = #include('../default/game/technology_rules');
const imported = #include('./_technology_rules_fixture');

behavior.scenario('directed research grants native ownership at the three recorded years and publishes the committed designs', () => {
	const f = test.natural_startup_fixture(40, 80, 'flat-arid'); const game = f.game;
	const sources = #include('./_startup_faction_sources_fixture')({});
	const lines = #split(sources.sources['gaians.txt'], '\n'); lines[2] = lines[2] + ',RESEARCH,12';
	let edited = ''; for (line of lines) { edited += line + '\n'; }
	sources.sources['gaians.txt'] = edited; sources.reload();
	#include('./_natural_startup_mechanics')(f, sources);
	research.configure(game); f.initialize_isolated_player('GAIANS','Citizen');
	game.get_settings().global.rules.set_blind_research(false);
	f.start_world();
	const human = game.get_player(); test.assert(human.get_faction().research_per_base == 12);
	const rows = imported.rows(); rows[1][0] = 'Applied Physics'; rows[2][1] = 'Mobile'; rows[2][0] = 'Doctrine: Mobility';
	rows[9][1] = 'DocFlex'; rows[9][0] = 'Doctrine: Flexibility';
	const definitions = tech.parse(test.parse_smac_text(imported.source(rows), 'rules'));
	game.set('technology_rules', definitions); game.set('research_discovery_percent', 100);
	game.event('initialize_technologies', {rows: tech.plan(definitions, game.get_players())}); f.process_events();

	const notices = [];
	game.on('workshop_proposal', (e) => {
		const installed = [];
		for (entry of human.get_production_choices()) { if (entry.type == 'unit') { installed :+ (entry.name + ''); } }
		notices :+ {name: e.technology + '', slots: e.slots, installed: installed};
	});
	const select = (id) => { game.event('set_research_target', {target_id: id}); f.process_events(); };
	const advance = () => { game.event('complete_turn', {}); f.process_events(); };
	select(1); test.assert(research.income(game, 0) == 13);
	for (turn of [2,3,4]) {
		advance(); test.assert(game.get_turn() == turn && game.get_research_science(0).accumulated == 0 && !game.technologies.has_tech(1,1));
	}
	advance(); test.assert(game.get_turn() == 5 && game.get_research_state(0).target_id == (0 - 1) && game.technologies.has_tech(1, 1));
	test.assert(game.get_research_science(0).accumulated == 13 && notices[0].name == 'Applied Physics' && notices[0].slots == []);
	select(2); test.assert(game.get_research_science(0).accumulated == 0);
	advance(); test.assert(game.get_turn() == 6 && game.technologies.has_tech(2, 1) && notices[1].slots == [64,65]);
	let recon = false; for (name of notices[1].installed) { if (name == 'Recon Rover') { recon = true; } } test.assert(recon);
	select(9); advance();
	test.assert(!game.technologies.has_tech(9,1) && game.get_research_science(0).accumulated == 13);
	advance(); test.assert(game.get_turn() == 8 && game.technologies.has_tech(9,1) && game.get_research_science(0).accumulated == 26);
	test.assert(notices[2].name == 'Doctrine: Flexibility' && #sizeof(notices[2].slots) > 0);
	for (id of [1,2,9]) { test.assert(!game.technologies.has_tech(id,2)); }
});

behavior.scenario('a research report and its Workshop unlock share one reversible award', () => {
	const f = test.natural_startup_fixture(40,80,'flat-arid'); const game = f.game;
	#include('./_natural_startup_mechanics')(f);
	f.initialize_isolated_player('GAIANS','Citizen');
	game.get_settings().global.rules.set_blind_research(false);
	f.start_world();
	const document = test.parse_smac_text(#include('./_startup_unit_rules_fixture').source,'rules');
	game.set('workshop_rules',{chassis:document.rows('CHASSIS'),weapon:document.rows('WEAPONS'),
		armor:document.rows('DEFENSES'),reactor:document.rows('REACTORS')});
	const definitions = imported.parse();
	game.set('technology_rules',definitions);
	game.event('initialize_technologies',{rows:tech.plan(definitions,game.get_players())});
	game.event('set_research_target',{target_id:1}); f.process_events();
	const player = game.get_player(); const catalog = player.get_workshop();
	const advance = #include('../default/game/event/advance_research');
	const event = {caller:0,data:{player_id:0,turn_id:1,target_id:1,income:5,requirement:5}}; event.game = game;
	test.assert(!#is_defined(advance.validate(event)));
	f.with_write(() => { event.applied = advance.apply(event); });
	test.assert(game.technologies.has_tech(1,1) && game.get_research_report(0).stage == 1);
	test.assert(event.applied.notice.technology == definitions[1].name && event.applied.catalog.expected == player.get_workshop());
	f.with_write(() => { advance.rollback(event); });
	test.assert(!game.technologies.has_tech(1,1) && game.get_research_report(0).stage == 0);
	test.assert(player.get_workshop() == catalog && game.get_research_state(0).target_id == 1);
});
