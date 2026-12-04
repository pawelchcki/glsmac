return (p) => {
	// Both actors belong to this map and retire with it on a load or restart.
	const music = p.root.sound({sound: 'sounds/map-ambience.wav', repeat: true, volume: 0.6});
	music.play();
	const step = p.root.sound({sound: 'sounds/scout-step.wav', volume: 0.8});
	step.listen(p.game, 'scout_step', (e) => {
		if (e.owner == p.game.get_player().id) { step.play(); }
	});
};
