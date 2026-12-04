return (i) => {
	i.glsmac.deinit();
	i.sliding.show({
		smac_dialog: 'TOPMENU',
		entries: [
			['Start Game', () => {
				i.glsmac.init();
				i.settings.local.game_mode = 'single';
				i.settings.local.network_type = 'none';
				i.steps.start_game(i);
			}],
			['Quick Start', () => {
				i.glsmac.init();
				i.settings.local.game_mode = 'single';
				i.settings.local.network_type = 'none';
				i.settings.global.map.type = 'random';
				i.randomize_map();
				i.glsmac.start_game();
			}],
			['Scenario', () => {
				i.steps.scenario(i);
			}],
			['Load Game', () => {
				const previous = #typeof(i.last_load_filename) == 'String' ? i.last_load_filename : '';
				#include('../../game/load_game')(i.glsmac, previous,(name) => { i.last_load_filename = name; },false,true);
			}],
			['Multiplayer', () => {
				i.glsmac.init();
				i.settings.local.game_mode = 'multi';
				i.steps.multiplayer_type(i);
			}],
			['View Credits', () => {
				i.steps.credits(i);
			}],
			['Exit Game', () => {
				i.glsmac.exit();
			}],
		]
	});
};
