// Read-only ledger and city allocation report. Cost and acquisition are separate
// policies; this view does not infer either from owned technology counts.
return {
	init: (p) => {
		this.active = false; this.generation = 0; this.p = p; this.panes = null;
		const data = p.create(' ', 638, 342, (body, finish) => { this.body = body; this.finish = finish; });
		this.header = data.header_text;
		data.resize = () => {
			const compact = p.ui.get_height() <= 600;
			data.el.align = 'top center'; data.el.top = compact ? 18 : 6;
			data.el.height = compact ? 282 : p.ui.get_height() - 271; this.body.height = data.el.height - 30;
		};
		data.resize();
		data.on_keydown = (e) => {
			if (this.active && e.modifiers == {} && (e.code == 'ENTER' || e.code == 'ESCAPE')) { this.finish(true); return true; }
			return false;
		};
		data.el.on('remove', () => { this.active = false; this.generation = this.generation + 1; });
		return data;
	},
	set: (input) => {
		this.input = input; this.generation = this.generation + 1; const generation = this.generation;
		this.body.clear(); this.header.text = #uppercase(input.definition.caption);
		this.summary = this.body.text({class: 'game-popup-text', text: #uppercase(input.definition.summary), left: 15, top: 15});
		this.target = this.body.text({class: 'game-popup-text', text: input.target, left: 15, top: 50});
		this.accumulated = this.body.text({class: 'game-popup-text', text: input.definition.accumulated + ': ' + #to_string(input.accumulated) + (#is_defined(input.cost) && input.cost > 0 ? ' / ' + #to_string(input.cost) : ''), left: 15, top: 88});
		this.per_turn = this.body.text({class: 'game-popup-text', text: input.definition.per_turn + ': ' + #to_string(input.per_turn), left: 15, top: 120});
		if (#is_defined(input.rules) && #is_defined(input.rules[input.diagram])) {
			#include('laboratory_diagram')(this.body,this.p,input,() => { return this.active && generation == this.generation; });
		}
		if (#is_defined(input.cost) && input.cost > 0 && input.per_turn > 0) {
			const remaining = #max(0,(input.cost - input.accumulated + input.per_turn - 1) / input.per_turn);
			const frequency = (input.cost + input.per_turn - 1) / input.per_turn;
			this.summary.text = 'BREAKTHROUGHS EVERY ' + #to_string(frequency) + ' YEARS. NEXT BREAKTHROUGH ANTICIPATED IN ' + #to_string(remaining) + ' YEARS (M.Y. ' + #to_string(this.p.game.get_year() + remaining) + ').';
			this.summary.top = 0; this.summary.left = 6;
			const track = this.body.panel({class:'game-popup-block',left:0,right:0,top:16,height:21});
			track.surface({left:0,top:0,bottom:0,width:#min(638,638 * (input.accumulated + input.per_turn) / input.cost),background:'rgb(65,118,102)'});
		}
		this.content = null;
		const render = (tab, top) => {
			this.content.clear();
			const list = tab == 'bases' ? input.bases : input.technologies;
			if (!#is_defined(list)) { return; }
			const tab_top = this.p.ui.get_height() <= 600 ? 12 : 6;
			const button = (text, left, width, callback) => {
				const node = this.content.button({class: 'game-popup-button', text: text, top: tab_top, left: left, width: width, height: 20});
				node.on('click', () => { if (this.active && generation == this.generation) { callback(); } return true; });
				return node;
			};
			const technologies = button('Technology', 6, 110, () => { render('technology', 0); });
			const bases = button('Bases', 119, 110, () => { render('bases', 0); });
			technologies.active = tab == 'technology'; bases.active = tab == 'bases';
			if (top > 0) { button('▲', 160, 24, () => { render(tab, top - 1); }); }
			if (top + 5 < #sizeof(list)) { button('▼', 190, 24, () => { render(tab, top + 1); }); }
			for (let i = 0; i < 5 && top + i < #sizeof(list); i++) {
				this.content.text({class: 'game-popup-text', left: 8, top: 28 + i * 21, text: list[top + i]});
			}
		};
		this.render_tabs = render;
		this.score = this.body.button({class: 'game-popup-button', text: 'SCORE', align: 'bottom right', bottom: 10, right: 12, width: 145, height: 25});
		this.score.on('click', () => { if (this.active && generation == this.generation) { this.finish('score'); } return true; });
	},
	on_show: () => {
		this.active = true;
		const p = this.p; const input = this.input;
		const faction = p.game.get_player().get_faction();
		const caption = faction.identity[3] + ' ' + input.definition.caption + ', M.Y. ' + #to_string(p.game.get_year());
		const panes = #include('../report_panes')(p,caption); this.panes = panes; this.content = panes.left;
		this.render_tabs('technology',0);
		panes.text(panes.middle,input.definition.accumulated + ': ' + #to_string(input.accumulated),40);
		panes.text(panes.middle,input.definition.per_turn + ': ' + #to_string(input.per_turn),62);
		panes.text(panes.right,'TECH PROGRESS',10);
		if (#is_defined(input.progress)) {
			const categories = ['EXPLORE','DISCOVER','BUILD','CONQUER'];
			const colors = ['rgb(56,130,72)','rgb(74,108,159)','rgb(162,125,55)','rgb(155,65,58)'];
			for (let i = 0; i < 4; i++) {
				const y = 29 + i * 41;
				const track = panes.right.panel({class:'game-popup-block',left:6,right:6,top:y,height:15});
				if (input.progress[i] > 0) { track.surface({left:0,top:0,bottom:0,width:#max(1,(223 * input.progress[i] + 50) / 100),background:colors[i]}); }
				panes.right.text({class:'game-popup-text',font:'arialnb.ttf:14',left:9,top:y + 18,text:categories[i] + ' ' + #to_string(input.progress[i]) + '%'});
			}
		}

		const generation = this.generation;
		this.datalinks = panes.action('DATALINKS',0,() => { if (this.active && generation == this.generation) { this.finish('datalinks'); } });
		this.ok = panes.action(#uppercase(input.definition.ok),248,() => { if (this.active && generation == this.generation) { this.finish(true); } });
	},
	on_hide: () => { this.active = false; if (this.panes != null) { this.panes.close(); this.panes = null; } this.generation = this.generation + 1; },
};
