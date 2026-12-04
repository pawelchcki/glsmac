return (body, prefs, top) => {
	let i = 0;
	for (channel of ['MAIN', 'VOICE', 'SFX', 'MUSIC']) {
		const name = channel + '';
		const y = top + i * 22;
		const button = body.button({class: 'game-popup-button', left: 259, top: y + 2, width: 120, height: 20});
		const paint = () => { button.active = prefs.audio[name]; button.text = name + (prefs.audio[name] ? ' ON' : ' OFF'); };
		prefs.paint_audio[name] = paint; paint();
		button.on('click', () => {
			const enabled = !prefs.audio[name];
			prefs.audio[name] = enabled;
			if (name == 'MAIN') { for (child of ['SFX','VOICE','MUSIC']) { prefs.audio[child] = enabled; } }
			else if (enabled) { prefs.audio.MAIN = true; }
			prefs.apply_audio();
			for (draw of prefs.paint_audio) { draw(); }
			return true;
		});
		const bar = body.scrollbar({scroll_type: 'horizontal', left: 382, top: y, width: 328, height: 20,
			class_slider: 'default-scroll-slider', class_from: 'default-scroll-from', class_to: 'default-scroll-to',
			fromto_size: 20, slider_size: 20, min: 0.0, max: 127.0, speed: 0.3937, value: #to_float(prefs.volumes[name])});
		bar.on('change', (e) => { prefs.volumes[name] = #round(e.value); prefs.apply_audio(); });
		i++;
	}
};
