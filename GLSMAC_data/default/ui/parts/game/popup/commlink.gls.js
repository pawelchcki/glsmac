// One persistent modal. Selection is local until the player confirms a row.
// Every rebuilt frame invalidates its old row and footer callbacks.
return {
	init: (p) => {
		this.generation = 0; this.rows = []; this.active = false;
		const data = p.create(' ', 694, 420, (body, finish) => { this.body = body; });
		this.header = data.header_text; this.frame = data.el;
		data.on_keydown = (e) => {
			if (!this.active || e.modifiers != {}) { return true; }
			const count = #sizeof(this.rows);
			if (e.code == 'UP' && count > 0) { this.select((this.selected + count - 1) % count); }
			if (e.code == 'DOWN' && count > 0) { this.select((this.selected + 1) % count); }
			if ((e.code == 'UP' || e.code == 'DOWN') && #is_defined(this.model.choose)) { this.model.choose(this.selected); }
			if (e.code == 'ENTER' && #sizeof(this.model.buttons) > 0) { this.model.buttons[0].run(this.selected); }
			if (e.code == 'ESCAPE' && #is_defined(this.model.escape)) { this.model.escape(this.selected); }
			return true;
		};
		return data;
	},
	select: (index) => {
		this.selected = index; let ordinal = 0;
		for (row of this.rows) { row.active = ordinal == index; ordinal++; }
	},
	set: (model) => {
		this.generation = this.generation + 1; const generation = this.generation;
		this.frame.width = #is_defined(model.seats) ? 804 : 700;
		this.body.clear(); this.header.text = model.title; this.model = model; this.rows = [];
		if (#is_defined(this.frame.presentation_role)) { this.frame.presentation_role('dialog', 'commlink.' + model.id); }
		if (model.message != '') {
			const message_line = (y, line) => { return this.body.text({class: 'game-popup-text', left: 18, top: y, font: 'arialnb.ttf:18', text: line}); };
			let node = message_line(16, model.message);
			if (#typeof(node.get_width) == 'Callable' && node.get_width() > 650) {
				let line = ''; let y = 16;
				for (word of #split(model.message, ' ')) {
					const next = line == '' ? word : line + ' ' + word; node.text = next;
					if (line != '' && node.get_width() > 650) { node.text = line; y += 20; node = message_line(y, word); line = word; }
					else { line = next; }
				}
			}
		}
		if (#is_defined(model.field)) {
			const field = this.body.input({class: 'popup-input', left: 32, top: 72, width: 140, height: 24,
				value: model.field.value, max_length: 5});
			field.on('change', () => { if (this.active && generation == this.generation) { model.field.value = field.value + ''; } });
			field.on('input', () => { if (this.active && generation == this.generation) { model.field.value = field.value + ''; model.buttons[0].run(0); } return true; });
		}
		if (#is_defined(model.seats)) {
			const count = #sizeof(model.seats);
			const start = (796 - count * 103) / 2;
			let i = 0;
			for (seat of model.seats) {
				const offset = #is_defined(model.governor_seat) && model.governor_seat >= 0 ? #max(i - count / 2, count / 2 - i) * 8 : 0;
				const box = this.body.panel({class: 'default-panel-inner', left: start + i * 103, top: 54 + offset, width: 98, height: 265 - offset});
				box.text({class: 'game-popup-text', top: 22, align: 'top center', font: 'arialnb.ttf:16', text: seat.name});
				box.text({class: 'game-popup-text', bottom: 18, align: 'bottom center', font: 'arialnb.ttf:15', text: seat.weight});
				box.text({class: 'game-popup-text', bottom: 49, align: 'bottom center', font: 'arialnb.ttf:15', text: seat.vote});
				i++;
			}
		}
		if (#is_defined(model.checks)) {
			const left = #sizeof(model.rows) > 0 ? 260 : 32;
			let i = 0;
			for (field of model.checks) {
				const ordinal = i;
				const mark = this.body.button({class: 'game-menu-item', left: left, right: 12, top: 44 + i * 24, height: 22,
					textalign: 'left center', text: (field.checked ? '[X]   ' : '[  ]   ') + field.label});
				mark.on('click', () => { if (this.active && generation == this.generation) { model.toggle(ordinal); } return true; });
				i++;
			}
		}
		const top = #is_defined(model.checks) ? 44 : #max(55, 195 - #max(0, #sizeof(model.rows) - 7) * 22);
		let row_owner = this.body; let row_top = top;
		if (top + #sizeof(model.rows) * 22 > 369) {
			const list = this.body.scrollview({left: 20, right: 20, top: 55, bottom: 52, has_hscroll: false, vscroll_class: 'default-scroll-v'});
			row_owner = list.area({left: 0, top: 0, right: 0, height: #sizeof(model.rows) * 22});
			row_top = 0;
		}
		let index = 0;
		for (label of model.rows) {
			const ordinal = index;
			const row = row_owner.button({class: 'game-menu-item', left: 28, right: #is_defined(model.checks) ? 455 : 28, top: row_top + index * 22, height: 20, textalign: 'left center', text: label});
			row.on('click', () => { if (this.active && generation == this.generation) { this.select(ordinal); if (#is_defined(model.choose)) { model.choose(ordinal); } } return true; });
			this.rows :+ row; index++;
		}
		this.select(#is_defined(model.selected) ? model.selected : 0);
		const count = #sizeof(model.buttons); index = 0;
		for (action of model.buttons) {
			const item = action; const width = 620 / count;
			const button = this.body.button({class: 'game-popup-button', text: item.label, left: 32 + index * width, width: width - 3, top: 383});
			button.on('click', () => { if (this.active && generation == this.generation) { item.run(this.selected); } return true; });
			index++;
		}
	},
	on_show: () => { this.active = true; },
	on_hide: () => { this.active = false; this.generation = this.generation + 1; },
};
