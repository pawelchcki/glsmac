return (i) => {
	i.sliding.show({title: 'Hotseat/Play-by-Email', entries: [
		['New Multiplayer Game', () => { i.steps.start_game(i); }],
		['Multiplayer Scenario', () => { i.steps.scenario(i); }],
		['Load Multiplayer Game', () => { #include('hotseat_load')(i); }],
	]});
};
