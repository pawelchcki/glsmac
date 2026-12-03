return (p, base, offers, current, on_close) => {
	const old = base.get_production_queue(); let queue = #clone(old);
	const owner = p.game.get_player().id; const turn = p.game.get_turn();
	const frame = p.ui.root.window({class: 'default-panel', align: 'center', width: 580, height: 340,
		header_height: 0, zindex: 0.96, blocker: 'rgba(0,0,0,120)'});
	if (#is_defined(frame.presentation_role)) { frame.presentation_role('dialog', 'game.production_queue'); }
	const panel = frame.panel({left: 0, right: 0, top: 0, bottom: 0});
	let closed = false; let choice = ''; let waiting = #min(7, #sizeof(queue));
	for (row of offers) { if (choice == '' || row.id == 'COLONY_POD') { choice = row.id; } }
	const valid = () => { return !closed && current() && p.game.get_player().id == owner && base.get_owner().id == owner && p.game.get_turn() == turn; };
	const close = () => { if (!closed) { closed = true; frame.remove(); on_close(); } };
	const commit = () => {
		const submit = valid() && old != queue && base.get_production_queue() == old;
		close();
		if (submit) { p.game.event('set_base_production_queue', {base: base, previous: old, queue: queue, turn_id: turn}); }
	};
	let draw = null;
	const insert = () => {
		if (#sizeof(queue) >= 8 || choice == '') { return; }
		const next = [];
		for (let i = 0; i <= #sizeof(queue); i++) {
			if (i == waiting) { next :+ (choice + ''); }
			if (i < #sizeof(queue)) { next :+ (queue[i] + ''); }
		}
		queue = next; waiting = #min(7, waiting + 1); draw();
	};
	const remove = () => {
		const next = [];
		for (let i = 0; i < #sizeof(queue); i++) { if (i != waiting) { next :+ (queue[i] + ''); } }
		queue = next; waiting = #min(#sizeof(queue), waiting); draw();
	};
	draw = () => {
		panel.clear();
		panel.text({class: 'base-screen-frame-title', align: 'top center', top: 8, text: 'PRODUCTION QUEUE'});
		const button = (label, left, top, width, cb) => {
			const b = panel.button({class: 'game-popup-button', align: 'top left', left: left, top: top, width: width, height: 22, text: label});
			b.on('click', () => { if (valid()) { cb(); } return true; }); return b;
		};
		const items = []; for (row of offers) { items :+ [row.id, row.name]; }
		if (#sizeof(items) > 0) {
			const pane = panel.scrollview({left: 12, width: 265, top: 38, height: 211, has_hscroll: false, vscroll_class: 'default-scroll-v'});
			const list = pane.choicelist({left: 0, right: 0, top: 0, height: #sizeof(items) * 25, items: items, value: choice,
				itemclass: 'popup-list-button', itemheight: 23, itempadding: 2, keyboard: false});
			list.on('select', () => { if (valid()) { choice = list.value + ''; } return true; });
		}
		for (let i = 0; i < 8; i++) {
			let name = '(Empty)'; const index = i + 0;
			if (i < #sizeof(queue)) {
				name = queue[i] + '';
				for (row of offers) { if (row.id == queue[i]) { name = row.name; } }
			}
			const b = button(name, 292, 38 + i * 25, 270, () => { waiting = #min(index, #sizeof(queue)); draw(); }); b.active = i == waiting;
		}
		button('INSERT', 12, 264, 133, insert); button('REMOVE', 149, 264, 133, remove);
		button('OK', 292, 302, 132, commit); button('CANCEL', 430, 302, 132, close);
	};
	frame.on('keydown', (e) => {
		if (!valid()) { close(); return true; }
		if (e.modifiers == {}) {
			if (e.code == 'ESCAPE') { close(); } else if (e.code == 'ENTER') { commit(); }
			else if (e.code == 'INSERT') { insert(); } else if (e.code == 'DELETE') { remove(); }
		}
		return true;
	});
	draw(); return close;
};
