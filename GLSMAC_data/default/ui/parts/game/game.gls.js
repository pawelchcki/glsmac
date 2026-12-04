return (m) => {

	const modules = [
		'menu',
		'popup',
		'bottom_bar',
	];

	m.ui.class('default-panel').set({
		background: 'interface.pcx:crop(86, 665, 109, 688)',
		border: 'rgb(49, 78, 44),2',
	});

	m.ui.class('default-panel-inner').set({
		background: 'interface.pcx:crop(86, 548, 109, 571)',
		border: 'rgb(35, 59, 34),2',
		left: 3,
		top: 3,
		right: 3,
		bottom: 3,
	});

	m.glsmac.on('configure_game', (e) => {

		const game = e.game;

		let p = null;
		let messages_buffer = [];

		game.on('message', (e) => {
			if (p != null) {
				p.process_message(e.text);
			} else {
				messages_buffer :+e.text;
			}
		});

		game.on('start_ui', (e) => {

			m.root.clear();

			p = {
				game: game,
				glsmac: m.glsmac,
				map: game.get_map(),
				ui: m.ui,
				root: m.root,
				modules: {},
				process_message: (text) => {
					for (m of modules) {
						const module = p.modules[m];
						if (#is_defined(module.process_message)) {
							module.process_message(text);
						}
					}
				},
				maybe_quit: (full_quit) => {
					p.modules.popup.show('please_dont_go', (result) => {
						if (result) {
							if (full_quit) {
								m.glsmac.exit();
							} else {
								m.glsmac.reset();
							}
						}
					});
				},
			};
			for (m of modules) {
				p.modules[m] = #include(m + '/' + m);
			}
			for (m of modules) {
				p.modules[m].init(p);
			}
			p.set_editor_on_start = (enabled) => { m.open_scenario_editor = enabled; };
			p.modules.endgame = #include('endgame')(p);
			p.modules.opening = #include('opening');
			p.modules.opening.init(p);
			p.modules.research = #include('research');
			p.modules.research.init(p);
			p.modules.base_operations = #include('base_operations');
			p.modules.base_operations.init(p);
			if (#is_defined(p.game.diplomacy) && #is_defined(p.game.council)) { #include('commlink')(p); }
			if (m.open_scenario_editor == true) {
				if (p.modules.menu.faction_editor != null) { p.modules.menu.faction_editor.enable(true); }
				else { p.modules.menu.set_scenario_editor_enabled(true); }
				m.open_scenario_editor = false;
			}
			p.modules.workshop = #include('workshop/workshop');
			p.modules.workshop.init(p);
			#include('city_production_report')(p);

			if (#is_defined(game.victory)) { #include('victory')(p); }
			#include('map_audio')(p);
			#include('map_shortcuts')(p);
			#include('hotseat')(p);
			#include('menu/base_context')(p);
			p.modules.map_grid = #include('menu/map_grid')(p);

			for (m of messages_buffer) {
				p.process_message(m);
			}
			messages_buffer = [];
			// TODO

		});

	});

};
