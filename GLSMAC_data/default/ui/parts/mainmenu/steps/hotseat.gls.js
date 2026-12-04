return (i) => {
	i.sliding.show({title: 'Hotseat/Email Game', entries: [
		['New Multiplayer Game', () => { i.steps.start_game(i); }],
		['Multiplayer Scenario', () => { #include('dogpile')(i); }],
		['Load Multiplayer Game', () => { #include('hotseat_load')(i); }],
	]});
};
