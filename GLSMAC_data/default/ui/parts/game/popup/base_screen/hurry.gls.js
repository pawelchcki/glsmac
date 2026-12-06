return (ui, base, quote, project, live, finish, submit) => {
	let window = null;
	const close = () => { if (window != null) { window.remove(); window = null; } };
	const done = () => { close(); finish(); };
	const compact = ui.get_width() <= 800;
	const create = (width, height) => {
		close();
		window = ui.root.window({class:'default-panel', align:'center', width:width, height:height,
			header_height:0, zindex:0.99, blocker:'rgba(0,0,0,90)'});
		if (#is_defined(window.presentation_role)) { window.presentation_role('dialog','game.production_hurry'); }
		window.text({class:'base-screen-frame-title', align:'top center', top:8, text:'OPERATIONS DIRECTOR'});
		return window;
	};
	const button = (w, text, left, top, width, cb) => {
		const b = w.button({class:'game-popup-button', align:'top left', text:text, left:left, top:top, width:width, height:20});
		b.on('click', () => { if (w == window && live()) { cb(); } return true; }); return b;
	};
	const keys = (w, cb) => {
		w.on('keydown', (e) => {
			if (w == window && live() && e.modifiers == {}) {
				if (e.code == 'ESCAPE') { done(); } else { cb(e.code); }
			}
			return true;
		});
	};
	const amount = () => {
		const max = #min(quote.credits, quote.cost);
		const width = compact ? 440 : 626; const height = compact ? 116 : 111;
		const w = create(width,height);
		w.text({class:'base-screen-frame-text-important', align:'top left', left:15, top:30,
			text:'Make partial payment (0-' + #to_string(max) + '):'});
		const input = w.input({class:'popup-input', left:15, right:15, top:47, height:27, max_length:16, value:#to_string(max)});
		let selected = true;
		input.on('change',() => {
			if (selected && w == window && live()) {
				selected = false;
				const draft = input.value + '';
				for (let i = 0; i < 10; i++) {
					if (draft == #to_string(max) + #to_string(i)) { input.value = #to_string(i); break; }
				}
			}
		});
		const pay = () => {
			let value = (0 - 1);
			try { value = #to_int(input.value); }
			catch { : (err) => { value = (0 - 1); } }
			if (value >= 0) { done(); submit(value); }
		};
		input.on('input',() => { if (w == window && live()) { pay(); } return true; });
		const half = (width - 43) / 2;
		button(w, 'OK', 19, height - 35, half, pay);
		button(w, 'Cancel', 23 + half, height - 35, half, done);
		keys(w, (code) => { if (code == 'ENTER') { pay(); } });
	};
	const width = compact ? 437 : 623;
	const full = quote.credits >= quote.cost;
	const height = (compact ? 171 : 169) + (full ? 22 : 0);
	const w = create(width,height);
	const text = (top,line) => { w.text({class:'base-screen-frame-text-important',align:'top center',top:top,text:line}); };
	text(36, base.name + ' can complete ' + project + ' at a cost of ' + #to_string(quote.cost) + '.');
	text(55, 'We have ' + #to_string(quote.credits) + ' energy credits in reserve.');
	const rows = ['Never mind.'];
	if (full) { rows :+ 'Spend ' + #to_string(quote.cost) + ' energy credits.'; }
	rows :+ 'Make partial payment.';
	let selected = 0; const buttons = [];
	const set = (index) => {
		selected = #max(0,#min(index,#sizeof(rows) - 1));
		for (let i = 0; i < #sizeof(buttons); i++) { buttons[i].active = i == selected; }
	};
	for (let i = 0; i < #sizeof(rows); i++) {
		const index = i + 0;
		const b = button(w, rows[i], 19, 84 + 22 * i, width - 40, () => { set(index); }); buttons :+ b;
	}
	set(0);
	const accept = () => {
		if (selected == 0) { done(); return; }
		if (quote.paid == true) {
			const warning = create(width,118);
			warning.text({class:'base-screen-frame-text-important',align:'top center',top:48,text:'Only one payment per base per turn.'});
			button(warning,'OK',19,83,width - 40,done);
			keys(warning,(code) => { if (code == 'ENTER') { done(); } }); return;
		}
		if (full && selected == 1) { done(); submit(#undefined); } else { amount(); }
	};
	button(w,'OK',19,height - 35,width - 40,accept);
	keys(w,(code) => {
		if (code == 'DOWN') { set(selected + 1); } else if (code == 'UP') { set(selected - 1); }
		else if (code == 'ENTER') { accept(); }
	});
	return done;
};
