return (ui, value, close) => {
	const frame = ui.root.window({class: 'default-panel', align: 'center', width: 252, height: 150, header_height: 0,
		zindex: 0.99, blocker: 'rgba(0,0,0,128)'});
	let level = value + 0;
	const label = frame.text({align: 'top center', top: 32, font: 'arialnb.ttf:14', color: 'white'});
	const preview = frame.panel({left: 8, top: 59, width: 236, height: 33});
	const strips = []; let previous = [];
	const draw = () => {
		const state = #js_call('ui/preferences','gamma',level);
		label.text = state.label;
		let x = 0;
		for (shade of state.shades) {
			if (x == #sizeof(strips)) { strips :+ preview.surface({left:x,width:1,top:0,bottom:0}); }
			if (#sizeof(previous) == 0 || previous[x] != shade) {
				const c = #to_string(shade); strips[x].background = 'rgb(' + c + ',' + c + ',' + c + ')';
			}
			x++;
		}
		previous = state.shades;
	};
	const bar = frame.panel({left:8,top:98,width:236,height:24}).scrollbar({scroll_type: 'horizontal', left: 0, top: 0, width: 236, height: 24,
		min: 50.0, max: 250.0, speed: 0.25, fromto_size: 20, slider_size: 20,
		class_from: 'default-scroll-from', class_to: 'default-scroll-to', class_slider: 'default-scroll-slider', value: #to_float(level)});
	bar.on('change', (e) => { level = #round(e.value); draw(); });
	const finish = (apply) => { frame.remove(); close(apply ? level : value); return true; };
	frame.button({class: 'game-popup-button', text: 'OK', left: 9, top: 126, width: 114, height: 17}).on('click', () => { return finish(true); });
	frame.button({class: 'game-popup-button', text: 'CANCEL', left: 128, top: 126, width: 114, height: 17}).on('click', () => { return finish(false); });
	frame.on('keydown', (e) => { if (e.code == 'ESCAPE' || e.code == 'ENTER') { finish(e.code == 'ENTER'); } return true; });
	draw();
	return frame;
};
