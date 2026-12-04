const datalinks = #include('../../../../game/datalinks');
return {
	init: (p) => {
		this.active = false; this.generation = 0;
		this.update_registry = (event) => {
			if (#is_defined(p.modules) && #is_defined(p.modules.widget_registry)) { p.modules.widget_registry.update(event); }
		};
		const dimensions = () => {
			const height = p.ui.get_height();
			return {width: #is_defined(p.ui.get_width) ? p.ui.get_width() : (height <= 600 ? 800 : 1024), height: height};
		};
		this.size = dimensions(); this.slots = this.size.height <= 600 ? 20 : 26;
		const data = p.create('', this.size.width - 6, this.size.height, (body, finish) => {
			this.body = body; this.finish = finish;
		});
		data.resize = () => {
			this.size = dimensions(); this.slots = this.size.height <= 600 ? 20 : 26;
			data.el.width = this.size.width; data.el.top = 0; data.el.bottom = 0;
			this.body.top = 0; this.body.height = this.size.height;
			if (this.active) { this.view.resize(this.slots); this.paint(); }
		};
		data.resize();
		data.on_keydown = (e) => {
			if (!this.active || e.modifiers != {}) { return false; }
			if (e.code == 'ESCAPE') { this.finish(false); return true; }
			if (e.code == 'UP' || e.code == 'DOWN') {
				this.view.scroll(e.code == 'UP' ? (0 - 1) : 1); this.paint(); return true;
			}
			return false;
		};
		return data;
	},
	set: (input) => {
		this.library = input.library;
		this.view = datalinks.browse(this.library, this.slots, input.initial);
		this.paint();
	},
	paint: () => {
		this.body.clear(); this.generation = this.generation + 1;
		const generation = this.generation;
		const add = (title, left, top, width, height, action) => {
			const button = this.body.button({class: 'game-popup-button', text: title, left: left, top: top, width: width, height: height, font: 'arialnb.ttf:12'});
			button.on('click', () => {
				if (this.active && this.generation == generation) { action(); }
				return true;
			});
			return button;
		};
		const v = this.view; const list = this.library.lists[v.category];
		const categories = this.library.categories;
		const height = this.size.height; const width = this.size.width;
		const left = (width - 746) / 2; const top = this.slots == 20 ? 4 : 34;
		const pane_height = height - 274 - top; const line = this.slots == 20 ? 14 : 16;
		const article_x = left + 209;
		this.body.panel({class: 'game-popup-block', left: left, top: top, width: 206, height: pane_height});
		this.body.panel({class: 'game-popup-block', left: article_x, top: top, width: 537, height: pane_height});
		for (let i = 0; i < #sizeof(categories); i++) {
			const id = i + 0;
			const right = id >= 8; const row = right ? 15 - id : id;
			const x = right ? width - 241 : 8; const y = height - 198 + 24 * row + (right && this.slots == 20 ? 1 : 0);
			const button = add(#uppercase(categories[id]), x, y, 233, 22, () => {
				if (v.category_select(id)) { this.update_registry({action:'category',category:id}); this.paint(); }
			});
			button.active = v.category == id;
		}
		this.body.text({class: 'game-popup-text', text: #uppercase(categories[v.category]), left: left + 8, top: top + 5});
		for (let row = 0; row < this.slots && v.top + row < #sizeof(list); row++) {
			const index = row + v.top; const key = list[index] + 0; const address = #to_string(key);
			const offset = row + 0;
			const button = add(this.library.articles[address].title, left + 6, top + 28 + line * row, 174, line, () => {
				if (v.select(offset)) { this.paint(); }
			});
			button.active = v.article == key;
		}
		if (#sizeof(list) > this.slots) {
			add('▲', left + 182, top + 32, 16, 14, () => { v.scroll(0 - 1); this.paint(); });
			add('▼', left + 182, top + pane_height - 24, 16, 14, () => { v.scroll(1); this.paint(); });
			const track = pane_height - 100;
			const thumb_y = top + 50 + v.top * track / (#sizeof(list) - this.slots);
			this.body.panel({class: 'game-popup-block', left: left + 181, top: thumb_y, width: 18, height: 18});
		}
		const address = #to_string(v.article); const article = this.library.articles[address];
		this.update_registry({action:'article',category:v.category,technology:article.category == 14,
			left:#sizeof(article.prerequisites),right:#sizeof(article.dependents)});
		this.body.text({class: 'game-popup-text', text: #uppercase(article.title), left: article_x + 12, top: top + 8});
		if (article.summary != '') {
			this.body.text({class: 'game-popup-text', text: article.summary, left: article_x + 8, top: top + 38});
		}
		for (side of [0,1]) {
			const links = side == 0 ? article.prerequisites : article.dependents;
			const x = article_x + (side == 0 ? 11 : 376); let y = top + (side == 0 ? 127 : 155);
			for (link of links) {
				const key = link + 0; const other = #to_string(key);
				add(this.library.articles[other].title, x, y, 150, 40, () => { if (v.link(key)) { this.paint(); } });
				y += 56;
			}
		}
		const footer = height - 266;
		add('BACK', (width - 496) / 2, footer, 246, 20, () => { if (v.back()) { this.update_registry({action:'back'}); this.paint(); } else { this.finish(false); } });
		add('EXIT', (width + 4) / 2, footer, 246, 20, () => { this.finish(false); });
	},
	on_show: () => { this.active = true; },
	on_hide: () => { this.active = false; this.generation = this.generation + 1; },
};
