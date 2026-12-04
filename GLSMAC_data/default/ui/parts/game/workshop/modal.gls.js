// Each nested window owns its handlers. Replacing it invalidates stale
// callbacks, including callbacks saved by a preceding focused input.
return (s) => {
	const close = () => {
		const window = s.modal;
		s.modal = null;
		if (window != null) { window.remove(); }
	};
	const create = (width, height, title) => {
		close();
		const w = s.ui.root.window({class: 'default-panel', align: 'center', width: width, height: height,
			header_height: 0, zindex: 0.99, blocker: 'rgba(0,0,0,90)'});
		s.modal = w;
		if (#is_defined(w.presentation_role)) { w.presentation_role('dialog', 'game.design_workshop.modal'); }
		w.text({class: 'base-screen-frame-title', align: 'top center', top: 10, text: title});
		return w;
	};
	const valid = (w) => { return s.live() && s.modal == w; };
	const add = (w, label, left, top, width, cb) => {
		const b = w.button({class: 'game-popup-button', text: label, align: 'top left', left: left, top: top, width: width, height: 20});
		b.on('click', () => { if (valid(w)) { cb(); } return true; });
		return b;
	};
	const key = (w, cb) => {
		w.on('keydown', (e) => {
			if (valid(w) && e.modifiers == {}) {
				if (e.code == 'ESCAPE') { close(); }
				else { cb(e.code); }
			}
			return true;
		});
	};
	const notice = (title, lines, next, compact_shortfall) => {
		const compact = compact_shortfall == true && s.ui.get_width() <= 800;
		const w = create(compact ? 534 : 520, compact ? 209 : 196, title);
		let top = 60;
		for (line of lines) {
			w.text({class: 'base-screen-frame-text-important', text: line, align: 'top center', top: top}); top += 20;
		}
		const finish = () => { close(); if (#is_defined(next)) { next(); } };
		add(w, 'OK', compact ? 19 : 12, compact ? 174 : 166, compact ? 494 : 496, finish);
		w.on('keydown', (e) => {
			if (valid(w) && e.modifiers == {} && (e.code == 'ESCAPE' || e.code == 'ENTER')) { finish(); }
			return true;
		});
	};
	const confirm = (title, lines, yes, cb, no, decline_text, upgrade) => {
		const compact = upgrade == true && s.ui.get_width() <= 800;
		const w = create(compact ? 531 : 695, compact ? 257 : 261, title);
		const row_width = compact ? 491 : 655;
		let top = 55;
		for (line of lines) {
			w.text({class: 'base-screen-frame-text-important', text: line, align: 'top center', top: top}); top += 20;
		}
		let selected = false; let decline = null; let accept = null;
		const set = (value) => { selected = value; decline.active = !value; accept.active = value; };
		decline = add(w, #typeof(decline_text) == 'String' ? decline_text : 'Never mind.', 19, compact ? 172 : 174, row_width, () => { set(false); });
		accept = add(w, yes, 19, compact ? 194 : 196, row_width, () => { set(true); }); set(false);
		const finish = () => { close(); if (selected) { cb(); } else if (#is_defined(no)) { no(); } };
		add(w, 'OK', 19, compact ? 222 : 226, row_width, finish);
		w.on('keydown', (e) => {
			if (valid(w) && e.modifiers == {}) {
				if (e.code == 'ESCAPE') { set(false); finish(); }
				else if (e.code == 'DOWN' || e.code == 'UP') { set(e.code == 'DOWN'); }
				else if (e.code == 'ENTER') { finish(); }
			}
			return true;
		});
	};
	const tour = () => {
		const compact = s.width <= 800;
		const w = create(compact ? 435 : 640, compact ? 193 : 189, 'DESIGN WORKSHOP');
		w.align = 'top left'; w.left = compact ? 7 : 4; w.top = s.height - (compact ? 206 : 194);
		w.text({class: 'base-screen-frame-text-important', text: 'Design new units by selecting their components.',
			align: 'top left', left: 18, top: 50});
		add(w, 'TOUR', compact ? 17 : 20, compact ? 163 : 151, compact ? 198 : 297, () => {
			close(); notice('DESIGN WORKSHOP', ['Select a card to change a component. Apply saves your design.',
				'The roster lets you inspect, rename or retire existing designs.']);
		});
		add(w, 'CONTINUE', compact ? 219 : 323, compact ? 163 : 151, compact ? 198 : 297, close);
		key(w, (code) => { if (code == 'ENTER') { close(); } });
	};
	const rename = (name, cb) => {
		const w = create(466, 104, 'RENAME UNIT');
		w.text({class: 'base-screen-frame-text', text: 'Name:', left: 12, top: 42});
		const input = w.input({class: 'popup-input', left: 56, top: 37, width: 398, height: 29, value: name, max_length: 31});
		const finish = () => { const name = input.value; close(); cb(name); };
		add(w, 'OK', 12, 74, 218, finish); add(w, 'Cancel', 234, 74, 218, close);
		input.on('input', () => { if (valid(w)) { finish(); } return true; });
		key(w, (code) => { if (code == 'ENTER') { finish(); } });
	};
	const options = (field, rows, current, cb) => {
		if (field == 'ability1' || field == 'ability2') {
			if (#sizeof(rows) == 0) {
				notice('CHIEF ENGINEER', ['We cannot design units with two special abilities until we have', 'researched Neural Grafting.']); return;
			}
			const visible = #min(#sizeof(rows), #max(1, (s.height - 110) / 19));
			const h = 83 + 19 * visible;
			const w = create(626, h, 'SELECT SPECIAL ABILITY');
			const list = w.panel({align: 'top left', left: 12, top: 38, width: 600, height: visible * 19});
			let selected = 0; let first = 0;
			for (let i = 0; i < #sizeof(rows); i++) { if (rows[i].id == current) { selected = i; } }
			let set = null;
			set = (index) => {
				selected = index;
				if (index < first) { first = index; }
				if (index >= first + visible) { first = index - visible + 1; }
				list.clear();
				for (let pos = 0; pos < visible; pos++) {
					const ix = first + pos; const row = rows[ix];
					const b = list.button({class: 'game-popup-button', text: row.name, align: 'top left',
						left: 0, top: pos * 19, width: 600, height: 19});
					b.active = ix == selected; b.on('click', () => { if (valid(w)) { set(ix); } return true; });
					if (#typeof(row.cost) == 'Int' && row.id >= 0) {
						list.text({class: 'base-screen-frame-text-important', align: 'top left', left: 516, top: pos * 19, text: #to_string(row.cost)});
					}
				}
			};
			set(selected);
			list.on('scroll', (e) => {
				if (valid(w)) { set(#max(0, #min(#sizeof(rows) - 1, selected + (e.scroll_y > 0 ? (0 - 1) : 1)))); } return true;
			});
			const finish = () => { const value = rows[selected].id; close(); cb(value); };
			add(w, 'OK', 12, h - 28, 298, finish); add(w, 'Cancel', 314, h - 28, 298, close);
			key(w, (code) => {
				if (code == 'UP' && selected > 0) { set(selected - 1); }
				if (code == 'DOWN' && selected + 1 < #sizeof(rows)) { set(selected + 1); }
				if (code == 'ENTER') { finish(); }
			});
			return;
		}
		const counts = {chassis: 9, weapon: 20, armor: 14, reactor: 4};
		let count = counts[field]; const base_id = field == 'reactor' ? 1 : 0;
		for (row of rows) { count = #max(count, row.id - base_id + 1); }
		const w = create(545, count > 20 ? 408 : 378, '');
		w.align = 'top left'; w.left = s.layout.x - 4; w.top = s.layout.y;
		const grid = w.panel({align: 'top left', left: 0, top: 0, width: 545, height: 378});
		let page = #max(0, (current - base_id) / 20);
		const show = () => {
			grid.clear(); const cells = [];
			for (let index = 0; index < #min(20, count - page * 20); index++) {
				const id = index + page * 20 + base_id; let name = '';
				for (row of rows) { if (row.id == id) { name = row.name; } }
				const available = name != '';
				const cell = grid.button({class: 'game-popup-button', text: #uppercase(name), font: 'arialnb.ttf:12',
					align: 'top left', left: 4 + (index % 5) * 108, top: 4 + (index / 5) * 94, width: 105, height: 91});
				cell.active = current == id; cells :+ cell;
				cell.on('mouseover', () => { if (valid(w)) { for (b of cells) { b.active = b == cell; } } });
				cell.on('click', () => { if (valid(w)) { close(); if (available) { cb(id); } } return true; });
			}
		};
		show();
		if (count > 20) {
			add(w, '<', 4, 382, 105, () => { if (page > 0) { page--; show(); } });
			add(w, '>', 436, 382, 105, () => { if ((page + 1) * 20 < count) { page++; show(); } });
		}
		key(w, (code) => {});
	};
	return {tour: tour, close: close, notice: notice, confirm: confirm, options: options, rename: rename};
};
