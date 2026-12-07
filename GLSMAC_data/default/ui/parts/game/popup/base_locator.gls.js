return {
	init: (p) => {
		this.game = p.game;
		const data = p.create('Select Base to Find', 728, 62, (body, finish) => { this.body = body; this.finish = finish; });
		data.resize = () => {
			data.el.align = 'top center'; data.el.top = (p.ui.get_height() - 250) / 2; data.el.bottom = 0;
		};
		data.resize();
		this.alive = false;
		data.on_keydown = (e) => {
			if (!this.alive || e.modifiers != {}) { return false; }
			if (e.code == 'ENTER') { this.finish('ok'); return true; }
			return false;
		};
		return data;
	},
	set: (records) => {
		this.records = records;
		this.extra = #min(5,#max(0,#sizeof(records) - 1)) * 16;
		this.body.height = 62 + this.extra;
		this.selected = #sizeof(records) > 0 ? records[0].id : null;
		this.sort = 'name'; this.draw();
	},
	draw: () => {
		this.body.clear(); const seen = {};
		const list = this.body.scrollview({left: 3, right: 3, top: 4, bottom: 32, has_hscroll: false, vscroll_class: 'default-scroll-v'});
		for (let i = 0; i < #sizeof(this.records); i++) {
			let first = null;
			for (row of this.records) {
				const key = #to_string(row.id);
				if (!#is_defined(seen[key])) {
					if (first == null || (this.sort == 'size' && row.size > first.size) ||
						(this.sort == 'dist' && row.distance < first.distance) ||
						((this.sort == 'name' || (this.sort == 'size' && row.size == first.size) || (this.sort == 'dist' && row.distance == first.distance)) && row.rank < first.rank)) { first = row; }
				}
			}
			const id = first.id; const key = #to_string(id); seen[key] = true;
			let caption = first.name + '     Distance: ' + #to_string(first.distance);
			if (this.sort == 'size') { caption += ', Size: ' + #to_string(first.size); }
			const button = list.button({class: 'game-popup-button', text: caption, left: 0, right: 2, top: 16 * i, height: 16});
			button.active = this.selected == id;
			button.on('click', () => { if (this.alive) { this.selected = id; this.draw(); } return true; });
		}
		const footer = 35 + this.extra;
		const actions = [['Sort: Name','name'],['Sort: Size','size'],['Sort: Dist','dist'],['Zoom','zoom'],['OK','ok'],['Cancel','cancel']];
		for (let control = 0; control < 6; control++) {
			const action = actions[control][1];
			const button = this.body.button({class: 'game-popup-button', text: actions[control][0], align: 'top left', left: 3 + control * 121, top: footer, width: 115, height: 20});
			button.on('click', () => {
				if (this.alive) {
					if (action == 'cancel') { this.finish(false); }
					else if (action == 'zoom' || action == 'ok') { this.finish(action); }
					else { this.sort = action; this.draw(); }
				}
				return true;
			});
		}
	},
	on_show: () => { this.alive = true; },
	on_hide: () => { this.alive = false; },
};
