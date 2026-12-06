return (i) => {
	i.sliding.show({
		smac_dialog: 'SCENARIOMENU', cancel_scope:'scenario_menu',
		title: 'Scenario',
		entries: [
			['Play Scenario', () => { #include('play_scenario')(i,false); }],
			['Create Scenario', () => {
				i.glsmac.init(); i.settings.local.game_mode = 'single'; i.settings.local.network_type = 'none';
				i.settings.global.map.type = 'random'; i.randomize_map();
				i.set_editor_on_start(true); i.glsmac.start_game();
			}],
			['Load Map File', () => {
				i.glsmac.init();
				i.settings.local.game_mode = 'single'; i.settings.local.network_type = 'none';
				i.steps.select_map_file(i);
			}],
			['Edit Scenario', () => { #include('play_scenario')(i,true); }],
		],
	});
};
