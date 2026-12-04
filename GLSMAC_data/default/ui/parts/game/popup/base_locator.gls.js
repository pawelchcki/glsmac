return {
	init: (p) => {
		this.game = p.game;
		const data = p.create('Select Base to Find', 728, 152, (body, finish) => { this.body = body; this.finish = finish; });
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
		this.selected = #sizeof(records) > 0 ? records[0].id : null;
		this.sort = 'name'; this.draw();
	},
	draw: () => {
		this.body.clear(); const seen = {};
		const list = this.body.scrollview({left: 3, right: 3, top: 3, bottom: 35, has_hscroll: false, vscroll_class: 'default-scroll-v'});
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
			const button = list.button({class: 'game-popup-button', text: caption, left: 1, right: 1, top: 20 * i, height: 20});
			button.active = this.selected == id;
			button.on('click', () => { if (this.alive) { this.selected = id; this.draw(); } return true; });
		}
		const actions = [['Sort: Name','name'],['Sort: Size','size'],['Sort: Dist','dist'],['Zoom','zoom'],['OK','ok'],['Cancel','cancel']];
		for (let control = 0; control < 6; control++) {
			const action = actions[control][1];
			const button = this.body.button({class: 'game-popup-button', text: actions[control][0], align: 'bottom left', left: 3 + control * 121, bottom: 4, width: 115});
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
