// Read-only ledger and city allocation report. Cost and acquisition are separate
// policies; this view does not infer either from owned technology counts.
return {
	init: (p) => {
		this.active = false; this.generation = 0;
		const data = p.create(' ', 660, 342, (body, finish) => { this.body = body; this.finish = finish; });
		this.header = data.header_text;
		data.on_keydown = (e) => {
			if (this.active && e.modifiers == {} && (e.code == 'ENTER' || e.code == 'ESCAPE')) { this.finish(true); return true; }
			return false;
		};
		data.el.on('remove', () => { this.active = false; this.generation = this.generation + 1; });
		return data;
	},
	set: (input) => {
		this.generation = this.generation + 1; const generation = this.generation;
		this.body.clear(); this.header.text = #uppercase(input.definition.caption);
		this.summary = this.body.text({class: 'game-popup-text', text: #uppercase(input.definition.summary), left: 15, top: 15});
		this.target = this.body.text({class: 'game-popup-text', text: input.target, left: 15, top: 50});
		this.accumulated = this.body.text({class: 'game-popup-text', text: input.definition.accumulated + ': ' + #to_string(input.accumulated) + (#is_defined(input.cost) && input.cost > 0 ? ' / ' + #to_string(input.cost) : ''), left: 15, top: 88});
		this.per_turn = this.body.text({class: 'game-popup-text', text: input.definition.per_turn + ': ' + #to_string(input.per_turn), left: 15, top: 120});
		if (#is_defined(input.rules) && #is_defined(input.rules[input.diagram])) {
			const graph = this.body.panel({class: 'game-popup-block', top: 33, right: 10, width: 395, height: 116});
			const draw_card = (id) => {
				input.diagram = id;
				const entry = input.rules[id]; graph.clear();
				graph.text({class: 'game-popup-text', align: 'top center', top: 2, text: entry.name});
				const links = (left) => {
					const column = graph.scrollview({left: left ? 2 : 199, width: 194, top: 24, bottom: 2, has_hscroll: false, vscroll_class: 'default-scroll-v'});
					let y = 0;
					for (other of input.rules) {
						const dest = other.id + 0;
						const adjacent = left ? entry.prerequisites : other.prerequisites;
						const match = left ? dest : id;
						if (adjacent[0] == match || adjacent[1] == match) {
							const link = column.button({class: 'game-popup-button', left: 1, right: 1, top: y, height: 24, text: other.name});
							link.on('click', () => { if (this.active && generation == this.generation) { draw_card(dest); } return true; }); y += 25;
						}
					}
				};
				links(true); links(false);
			};
			draw_card(input.diagram);
		}
		this.content = this.body.panel({class: 'game-popup-block', top: 155, left: 10, right: 10, height: 141});
		const render = (tab, top) => {
			this.content.clear();
			const list = tab == 'bases' ? input.bases : input.technologies;
			if (!#is_defined(list)) { return; }
			const button = (text, left, width, callback) => {
				const node = this.content.button({class: 'game-popup-button', text: text, top: 2, left: left, width: width, height: 20});
				node.on('click', () => { if (this.active && generation == this.generation) { callback(); } return true; });
				return node;
			};
			const technologies = button('Technology', 2, 110, () => { render('technology', 0); });
			const bases = button('Bases', 114, 111, () => { render('bases', 0); });
			technologies.active = tab == 'technology'; bases.active = tab == 'bases';
			if (top > 0) { button('▲', 572, 24, () => { render(tab, top - 1); }); }
			if (top + 5 < #sizeof(list)) { button('▼', 600, 24, () => { render(tab, top + 1); }); }
			for (let i = 0; i < 5 && top + i < #sizeof(list); i++) {
				this.content.text({class: 'game-popup-text', left: 8, top: 28 + i * 21, text: list[top + i]});
			}
		};
		render('technology', 0);
		this.datalinks = this.body.button({class: 'game-popup-button', text: 'DATALINKS', align: 'bottom left', bottom: 10, left: 12, width: 145, height: 25});
		this.datalinks.on('click', () => { if (this.active && generation == this.generation) { this.finish('datalinks'); } return true; });
		this.score = this.body.button({class: 'game-popup-button', text: 'SCORE', align: 'bottom right', bottom: 10, right: 12, width: 145, height: 25});
		this.score.on('click', () => { if (this.active && generation == this.generation) { this.finish('score'); } return true; });
		this.ok = this.body.button({class: 'game-popup-button', text: #uppercase(input.definition.ok), align: 'bottom center', bottom: 10, left: 180, right: 180, height: 25});
		this.ok.on('click', (e) => { if (this.active && generation == this.generation) { this.finish(true); } return true; });
	},
	on_show: () => { this.active = true; },
	on_hide: () => { this.active = false; this.generation = this.generation + 1; },
};
