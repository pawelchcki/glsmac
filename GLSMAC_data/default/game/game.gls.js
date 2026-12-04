return (glsmac) => {

	// TODO: refactor these into modules
	const factions = #include('../factions');
	const resources = #include('../resources');
	const units = #include('../units');
	const nutrient_rules = #include('nutrient_rules');
	const mineral_rules = #include('mineral_rules');
	const world_sizes = #include('world_sizes');
	const unit_rules = #include('unit_rules');
	const technology_rules = #include('technology_rules');
	const land_resource_rules = #include('land_resource_rules');
	const terraforming_rules = #include('terraforming_rules');
	const movement_rules = #include('movement_rules');
	const energy_rules = #include('energy_rules');

	// Native asset initialization supplies the parsed document on both ordinary
	// and command-line Quick Start paths. Return a validated scalar; native code
	// commits it only after this complete parse succeeds.
	glsmac.on('configure_rules', (e) => { return nutrient_rules.parse(e.document); });
	glsmac.on('configure_mineral_rules', (e) => { return mineral_rules.parse(e.document); });
	glsmac.on('configure_world_sizes', (e) => { return world_sizes.parse(e.document); });

	const modules = ['bases'];
	let m = {};
	for (module of modules) {
		m[module] = #include(module);
	}

	let research_profiles = {};
	let starting_units = {pods:{},probes:{},crawlers:{},facilities:{}};
	glsmac.on('configure_state', (e) => {
		starting_units = factions.configure(e.fm, glsmac);
		research_profiles = #include('research_policy').profiles(glsmac);
	});

	#include('events')(glsmac.game);

	glsmac.on('configure_game', (e) => {

		const game = e.game;

		game.on('configure', (e) => {

			const um = game.get_um();

			um.on('unit_spawn', (e) => {
				//
			});

			um.on('unit_despawn', (e) => {
				//
			});

			units.configure(game);
			game.set('computer_combat_enabled', true);
			game.set('faction_combat_morale',#is_defined(starting_units.morale) ? starting_units.morale : {});
			const document = glsmac.load_smac_text('alphax.txt', 'rules');
			const components = {chassis: document.rows('CHASSIS'), weapon: document.rows('WEAPONS'),
				armor: document.rows('DEFENSES'), reactor: document.rows('REACTORS')};
			// Section enumeration is optional for compact, rows-only rules providers.
			if (#is_defined(document.ids)) {
				for (id of document.ids()) { if (id == 'ABILITIES') { components.ability = document.rows(id); } }
			}
			game.set('workshop_rules', components);
			game.set('technology_rules', technology_rules.parse(document));
			if (#is_defined(starting_units.leader_genders)) { game.set('leader_genders',starting_units.leader_genders); }
			const has_catalog = #include('facilities').configure_ecology(game,document,starting_units.facilities);
			for (module of m) { module(game, has_catalog); }
			const discovery_rate = #include('research').discovery_percent(document);
			game.set('research_discovery_percent', discovery_rate);
			game.set('research_rules', {rate: discovery_rate, profiles: research_profiles});
			game.set('energy_rules', energy_rules.parse(document));
			#include('energy_income').configure(game);
			game.set('terraforming_support_rules', #include('./terraforming_support').parse(document));
			game.set('terraforming_rules', terraforming_rules.parse(document));
			game.set('movement_rules', movement_rules.parse(document));
			#include('terraforming').configure(game);
			resources.configure(game, land_resource_rules.parse(document));
			#include('research').configure(game);
			#include('ecology').configure(game);
			#include('computer_production').configure(game);
			#include('computer_colony').configure(game);
			#include('domain_upkeep').configure(game);
			#include('computer_land_orders').configure(game);
			#include('event/computer_social_policy').configure(game);

			resources.define(game);
			const starting_rules = unit_rules.parse(document);
			if (#is_defined(starting_units.domains)) { game.set('domain_starting_units',starting_units.domains); }
			#include('./probe_rules').configure(game, starting_units, starting_rules.probe_team);
			game.set('starting_unit_rules', unit_rules.materialize(um, starting_rules));
			#include('./computer_crawler').configure(game, starting_units.crawlers, starting_rules.crawler);
			game.set('sea_former_rule', unit_rules.materialize_sea_former(um, starting_rules));
			units.define(game, starting_rules);

			const worldscript = #is_defined(glsmac.config.worldscript) ? glsmac.config.worldscript : 'default';
			game.on('create_world', (e) => {
				// Resolve every faction TECH before any world events are queued.
				// Peers receive this complete host plan rather than local asset data.
				const rows = technology_rules.plan(game.get('technology_rules'), game.get_players());
				game.technologies.validate_replacement(rows);
				game.event('initialize_technologies', {rows: rows});
				const stock = #typeof(game.get_stock_scenario) == 'Callable' ? game.get_stock_scenario() : '';
				if (stock != '') { #include('world/stock_scenario').prepare(game,stock); }
				else { #include('world/' + worldscript)(e.game); }
			});

			game.on('error', (e) => {
				glsmac.ui.error(e.error, () => {
					if (
						#is_defined(glsmac.config.quickstart) ||
						#is_defined(glsmac.config.host) ||
						#is_defined(glsmac.config.join)
					) {
						glsmac.exit();
					} else {
						glsmac.reset();
					}
				});
			});

		});

	});

};
