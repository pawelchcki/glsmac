const result = {

	define: (game) => {
		const animations = [
			{
				id: 'ATTACK_PSI',
				data: {
					type: 'frames_row',
					file: 'xi.pcx',
					row_x: 2, row_y: 394,
					frame_width: 43, frame_height: 47,
					frame_padding: 2,
					frames_count: 16,
					scale_x: 0.7,
					scale_y: 0.7,
					duration_ms: 250,
					sound: 'psi attack.wav',
				}
			},
			{
				id: 'DEATH_PSI',
				data: {
					type: 'frames_row',
					file: 'xf.pcx',
					row_x: 2, row_y: 914,
					frame_width: 100, frame_height: 150,
					frame_center_x: 50, frame_center_y: 125,
					frame_padding: 2,
					frames_count: 16,
					frames_per_row: 8,
					scale_x: 1.0,
					scale_y: 1.0,
					duration_ms: 750,
					sound: 'psi blow.wav',
				}
			},
		];

		// The non-psi cues use independently synthesized samples at the native mix rate.
		// They share the frame atlas with the existing battle animation.
		for (cue of [['ATTACK_CONVENTIONAL','conventional',0],['ATTACK_AMPHIBIOUS','amphibious',0],['DEATH_CONVENTIONAL','artillery',1]]) {
			const data=#clone(animations[cue[2]].data); data.sound='sounds/' + cue[1] + '.wav';
			animations :+ {id:cue[0],data:data};
		}
		for (animation of animations) {
			game.event('define_animation', animation);
		}

	},

};

return result;
