const behavior = #include('./_behavior');
const replay = #include('./_media_replay');
behavior.scenario('Map audio and local Scout movement use live preferences', () => {
	replay.audio('individual',['open-preferences','music-off','voice-off','apply-sfx-setting','stationary','scout-move']);
});
behavior.scenario('Enabled and disabled startup movie requests', () => {
	test.assert(test.opening_movie_events(true,true) != test.opening_movie_events(false,true));
	test.assert(test.opening_movie_events(false,true) != test.opening_movie_events(false,false));
});
behavior.scenario('Mixer counts full silence, a short step and a repeating background', () => {
	const window = (main,music,step) => {
		const pcm = test.map_audio_window('sounds/map-ambience.wav','sounds/scout-step.wav',main,music,true,step);
		test.assert(pcm.samples == 22050);
		return pcm;
	};
	const silent = window(false,true,true); test.assert(silent.peak == 0 && silent.above_floor == 0);
	const step = window(true,false,true); test.assert(step.peak >= 128 && step.above_floor >= 512 && step.above_floor < 4410);
	const music = window(true,true,false); test.assert(music.peak >= 128 && music.above_floor >= 11025);
});
behavior.scenario('Research voice reaches two settled windows and stops', () => {
	const clip = 'sounds/applied-physics.wav';
	test.assert(test.voice_window_peak(clip,0) >= 128 && test.voice_window_peak(clip,1) >= 128);
	test.assert(test.voice_window_peak(clip,(0 - 1)) == 0);
});
